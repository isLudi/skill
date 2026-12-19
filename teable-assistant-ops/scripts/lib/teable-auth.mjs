import { existsSync, lstatSync, mkdirSync, readFileSync, readdirSync, renameSync, rmdirSync, unlinkSync, writeFileSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { randomUUID } from "node:crypto";
import { homedir } from "node:os";
import { dirname, parse, resolve } from "node:path";

const DEFAULT_ENDPOINT = "https://os.baijia.com";
const TOKEN_REFRESH_BUFFER_MS = 30_000;
const CONFIG_PARTS = [".teable", "cli", "config.json"];

function configPath(home = homedir()) {
  return resolve(home, ...CONFIG_PARTS);
}

function findProjectConfigPath(cwd, userConfigPath) {
  const { root } = parse(resolve(cwd));
  for (let directory = resolve(cwd); ; directory = dirname(directory)) {
    const candidate = resolve(directory, ...CONFIG_PARTS);
    // The user home is a scope boundary, not another project directory.
    // Do not search ancestors above it for a different account's config.
    if (candidate === userConfigPath) return undefined;
    if (existsSync(candidate)) return candidate;
    if (directory === root) return undefined;
  }
}

function validateConfig(config, filePath) {
  if (!config || typeof config !== "object" || Array.isArray(config)) {
    throw new Error(
      `Invalid config file at ${filePath}: expected a JSON object`,
    );
  }
  for (const key of ["token", "endpoint"]) {
    if (
      config[key] != null &&
      (typeof config[key] !== "string" || !config[key].trim())
    ) {
      throw new Error(
        `Invalid config file at ${filePath}: ${key} must be a non-empty string`,
      );
    }
  }
  if (config.oauth != null) {
    const oauth = config.oauth;
    if (!oauth || typeof oauth !== "object" || Array.isArray(oauth)) {
      throw new Error(
        `Invalid config file at ${filePath}: oauth must be an object`,
      );
    }
    for (const key of ["accessToken"]) {
      if (typeof oauth[key] !== "string" || !oauth[key]) {
        throw new Error(
          `Invalid config file at ${filePath}: oauth.${key} is required`,
        );
      }
    }
    for (const key of ["expiresAt"]) {
      if (!Number.isFinite(oauth[key])) {
        throw new Error(
          `Invalid config file at ${filePath}: oauth.${key} must be a number`,
        );
      }
    }
  }
  return config;
}

async function loadConfig(filePath) {
  if (!existsSync(filePath)) return {};
  try {
    return validateConfig(
      JSON.parse(await readFile(filePath, "utf8")),
      filePath,
    );
  } catch (error) {
    if (error instanceof SyntaxError) {
      throw new Error(`Invalid config file at ${filePath}: ${error.message}`);
    }
    throw error;
  }
}

async function loadCliCompatibleConfig(cwd = process.cwd()) {
  const userConfigPath = configPath();
  const projectConfigPath = findProjectConfigPath(cwd, userConfigPath);
  const userConfig = await loadConfig(userConfigPath);
  const projectConfig = projectConfigPath
    ? await loadConfig(projectConfigPath)
    : {};
  // A project credential and its endpoint are one binding. Never merge a
  // user's OAuth with a project PAT or a different deployment.
  const projectAuth = projectConfigPath && (projectConfig.oauth != null || projectConfig.token != null);
  return {
    merged: { ...userConfig, ...projectConfig },
    credentialConfig: projectAuth ? projectConfig : userConfig,
    credentialPath: projectAuth ? projectConfigPath : userConfigPath,
  };
}

function normalizeEndpoint(value) {
  let parsed;
  try {
    parsed = new URL(value);
  } catch {
    throw new Error(`Invalid Teable endpoint: ${value}`);
  }
  if (
    !["http:", "https:"].includes(parsed.protocol) ||
    parsed.username ||
    parsed.password ||
    parsed.pathname !== "/" ||
    parsed.search ||
    parsed.hash
  ) {
    throw new Error(
      "Teable endpoint must be an HTTP(S) origin without embedded credentials",
    );
  }
  return parsed.origin;
}

function authFail(code) {
  throw Object.assign(new Error(code), { code });
}

function validToken(value) {
  return typeof value === "string" && !!value && !/[\r\n]/.test(value);
}

function usable(oauth, buffer = 0) {
  return validToken(oauth?.accessToken) && Number.isFinite(oauth.expiresAt) &&
    oauth.expiresAt > Date.now() + buffer;
}

function refreshable(oauth) {
  return validToken(oauth?.refreshToken) && validToken(oauth.clientId) &&
    Number.isFinite(oauth.refreshExpiresAt) && oauth.refreshExpiresAt > Date.now();
}

function sameOAuth(left, right) {
  return JSON.stringify(left) === JSON.stringify(right);
}

// Re-read under the auth lock: another process may already have renewed or changed login.
function currentCredentials(path, endpoint) {
  const stat = lstatSync(path);
  if (!stat.isFile() || stat.isSymbolicLink() || stat.size > 256 * 1024) authFail("credentials_unavailable");
  const config = JSON.parse(readFileSync(path, "utf8"));
  if (normalizeEndpoint(config.endpoint ?? endpoint) !== endpoint) authFail("credential_instance_mismatch");
  return config;
}

export async function refreshOAuthCredentials(endpoint, oauth, sourcePath, options = {}) {
  if (usable(oauth, TOKEN_REFRESH_BUFFER_MS)) return oauth.accessToken;
  if (!refreshable(oauth)) {
    if (usable(oauth)) return oauth.accessToken;
    authFail("credentials_unavailable");
  }
  const url = new URL(endpoint);
  const loopback = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
  if (url.origin !== endpoint || (url.protocol !== "https:" && !(url.protocol === "http:" && loopback))) {
    authFail("credential_instance_mismatch");
  }
  if (!sourcePath) authFail("credentials_unavailable");
  const deadline = options.deadline ?? Date.now() + 30_000;
  const ensureTime = () => {
    if (Date.now() >= deadline) authFail("auth_refresh_timeout");
  };
  const lock = `${sourcePath}.oauth-refresh.lock`;
  let held;
  while (!held) {
    ensureTime();
    try {
      mkdirSync(lock, { mode: 0o700 });
      held = lstatSync(lock);
    } catch (error) {
      if (error.code !== "EEXIST") authFail("auth_refresh_unavailable");
      await new Promise((resolve) => setTimeout(resolve, Math.min(20, Math.max(1, deadline - Date.now()))));
    }
  }
  let temp;
  let operationFailed = false;
  try {
    const config = currentCredentials(sourcePath, endpoint);
    if (Object.hasOwn(options, "sourceEndpoint") && config.endpoint !== options.sourceEndpoint) {
      authFail("auth_refresh_conflict");
    }
    if (!sameOAuth(config.oauth, oauth)) {
      if (usable(config.oauth)) return config.oauth.accessToken;
      authFail("auth_refresh_conflict");
    }
    ensureTime();
    let refreshed;
    try {
      const response = await (options.fetchImpl ?? fetch)(`${endpoint}/api/oauth/access_token`, {
        method: "POST", redirect: "error",
        headers: {
          "Content-Type": "application/x-www-form-urlencoded",
          ...(options.trafficEnv === undefined ? {} : { "traffic-env": options.trafficEnv }),
        },
        signal: AbortSignal.timeout(Math.max(1, deadline - Date.now())),
        body: new URLSearchParams({
          grant_type: "refresh_token", refresh_token: oauth.refreshToken, client_id: oauth.clientId,
        }),
      });
      if (!response.ok) authFail("auth_refresh_rejected");
      refreshed = await response.json();
    } catch (error) {
      const latest = currentCredentials(sourcePath, endpoint);
      if (latest.endpoint !== config.endpoint) authFail("auth_refresh_conflict");
      if (!sameOAuth(latest.oauth, oauth) && usable(latest.oauth)) return latest.oauth.accessToken;
      if (Date.now() >= deadline || ["TimeoutError", "AbortError"].includes(error.name)) authFail("auth_refresh_timeout");
      if (error.code === "auth_refresh_rejected") throw error;
      authFail("auth_refresh_failed");
    }
    ensureTime();
    if (!refreshed || !["access_token", "refresh_token"].every((key) => validToken(refreshed[key])) ||
        !["expires_in", "refresh_expires_in"].every((key) =>
          Number.isFinite(refreshed[key]) && refreshed[key] > 0 &&
          Number.isSafeInteger(Math.ceil(Date.now() + refreshed[key] * 1000)))) {
      authFail("auth_refresh_invalid");
    }
    const latest = currentCredentials(sourcePath, endpoint);
    if (latest.endpoint !== config.endpoint) authFail("auth_refresh_conflict");
    if (!sameOAuth(latest.oauth, oauth)) {
      if (usable(latest.oauth)) return latest.oauth.accessToken;
      authFail("auth_refresh_conflict");
    }
    const now = Date.now();
    const newOAuth = {
      ...oauth, accessToken: refreshed.access_token, refreshToken: refreshed.refresh_token,
      expiresAt: now + refreshed.expires_in * 1000,
      refreshExpiresAt: now + refreshed.refresh_expires_in * 1000,
      scopes: Array.isArray(refreshed.scopes) ? refreshed.scopes : oauth.scopes,
    };
    ensureTime();
    temp = `${sourcePath}.${randomUUID()}.tmp`;
    writeFileSync(temp, `${JSON.stringify({ ...latest, token: newOAuth.accessToken, oauth: newOAuth }, null, 2)}\n`,
      { encoding: "utf8", mode: 0o600, flag: "wx" });
    ensureTime();
    renameSync(temp, sourcePath);
    temp = undefined;
    return newOAuth.accessToken;
  } catch (error) {
    operationFailed = true;
    if ((typeof error.code === "string" && error.code.startsWith("auth_")) ||
        ["credentials_unavailable", "credential_instance_mismatch"].includes(error.code)) throw error;
    authFail("auth_refresh_unavailable");
  } finally {
    if (temp) { try { unlinkSync(temp); } catch { /* Leave an inaccessible temporary file for diagnosis. */ } }
    try {
      const current = lstatSync(lock);
      if (current.isSymbolicLink() || !current.isDirectory() ||
          current.dev !== held.dev || current.ino !== held.ino || readdirSync(lock).length) {
        authFail("auth_refresh_lock_changed");
      }
      rmdirSync(lock);
    } catch {
      if (!operationFailed) authFail("auth_refresh_cleanup_failed");
    }
  }
}

export async function resolveAuth(options) {
  const authState = await loadCliCompatibleConfig();
  const endpoint = normalizeEndpoint(
    options.endpoint ??
      process.env.TEABLE_ENDPOINT ??
      authState.merged.endpoint ??
      DEFAULT_ENDPOINT,
  );
  const directToken =
    options.token ?? process.env.TEABLE_TOKEN ?? process.env.TEABLE_PAT;
  if (directToken) return { endpoint, token: directToken };
  const credential = authState.credentialConfig;
  if (credential.oauth || credential.token) {
    if (normalizeEndpoint(credential.endpoint ?? DEFAULT_ENDPOINT) !== endpoint) {
      throw new Error("Endpoint differs from the saved credential deployment. Authenticate against the intended endpoint first.");
    }
  }
  if (credential.oauth) {
    return {
      endpoint,
      token: await refreshOAuthCredentials(endpoint, credential.oauth, authState.credentialPath, {
        sourceEndpoint: credential.endpoint,
      }),
    };
  }
  if (credential.token)
    return { endpoint, token: credential.token };
  throw new Error(
    "Authorization is required. Set TEABLE_TOKEN/TEABLE_PAT or authenticate with Teable first.",
  );
}
