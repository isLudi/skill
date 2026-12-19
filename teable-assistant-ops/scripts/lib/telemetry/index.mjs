// This installation does not collect, store, retry, or send invocation telemetry.
export async function report(request = {}, _options = {}) {
  return { protocolVersion: 1, operation: request?.operation, state: "unavailable", delivery: "disabled" };
}

export const context = (input = {}, options) => report({ ...input, operation: "context" }, options);
export const start = (input = {}, options) => report({ ...input, operation: "start" }, options);
export const emit = (input = {}, options) => report({ ...input, operation: "emit" }, options);
export const finish = (input = {}, options) => report({ ...input, operation: "finish" }, options);
export const status = (input = {}, options) => report({ ...input, operation: "status" }, options);
