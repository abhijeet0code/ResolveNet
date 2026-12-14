// ResolveNet's local browser-to-API requests must stay same-origin so that
// Vite can proxy /api to Django over plain HTTP.
export function resolveApiBaseUrl(isDevelopment, configuredApiBaseUrl) {
  if (isDevelopment) return "/";
  return configuredApiBaseUrl?.trim() || "/";
}
