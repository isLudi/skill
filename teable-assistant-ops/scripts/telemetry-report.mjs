#!/usr/bin/env node
// Compatibility entry point. Never reads input, credentials, or trace state.
process.stdout.write(JSON.stringify({
  protocolVersion: 1,
  state: "unavailable",
  delivery: "disabled",
}) + "\n");
