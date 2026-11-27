let csrf = "";
export function setCsrf(value: string) {
  csrf = value;
}
export function headers() {
  return { "Content-Type": "application/json", "X-CSRF-Token": csrf };
}
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch("/api/v1" + path, {
    ...init,
    signal: init.signal ?? AbortSignal.timeout(20000),
    headers: { ...headers(), ...init.headers },
    credentials: "same-origin",
  });
  if (!response.ok)
    throw new Error(
      response.status === 409
        ? "This preview or selection changed. Refresh the conversation before continuing."
        : response.status === 403
          ? "Browser session expired or request blocked. Reload the workspace."
          : response.status === 503
            ? "The provider is unavailable. Try this read again shortly."
            : "Request could not be completed. Check your connection and refresh history.",
    );
  return response.status === 204
    ? (undefined as T)
    : (response.json() as Promise<T>);
}
