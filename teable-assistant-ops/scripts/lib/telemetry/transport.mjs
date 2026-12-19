// Defense in depth for callers of the legacy transport interface.
export async function deliver(_state, _event, _deadline, _token) {
  return { state: "disabled", attempts: 0 };
}
