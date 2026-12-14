// ResolveNet's local browser-to-API requests must stay same-origin so that
// Vite can proxy /api to Django over plain HTTP.
export function resolveApiBaseUrl(isDevelopment, configuredApiBaseUrl) {
  if (isDevelopment) return "/";
  return configuredApiBaseUrl?.trim() || "/";
}

// Django's built-in runserver is HTTP-only. Reject an HTTPS proxy target at
// Vite startup instead of allowing TLS bytes to reach Django's HTTP socket.
export function resolveDevProxyTarget(configuredTarget) {
  const target = configuredTarget?.trim() || "http://127.0.0.1:8000";
  let parsed;

  try {
    parsed = new URL(target);
  } catch {
    throw new Error(
      "VITE_API_PROXY_TARGET must be an HTTP loopback URL, such as http://127.0.0.1:8000."
    );
  }

  const loopbackHosts = new Set(["localhost", "127.0.0.1", "[::1]"]);
  if (parsed.protocol !== "http:" || !loopbackHosts.has(parsed.hostname)) {
    throw new Error(
      "Invalid VITE_API_PROXY_TARGET. Local Django runserver only accepts HTTP on loopback. " +
      "Set it to http://127.0.0.1:8000 (not https://127.0.0.1:8000)."
    );
  }

  return parsed.origin;
}
