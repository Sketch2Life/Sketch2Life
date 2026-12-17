export interface BackendRuntimeConfig {
  apiBaseUrl?: string;
  organizationId?: string;
}

const LOOPBACK_HOSTS = new Set(["127.0.0.1", "localhost", "[::1]"]);

/**
 * A base URL that points at this same dev server under another loopback name (page on localhost:5174, URL on
 * 127.0.0.1:5174) is answered with the page's own origin, so the call is never cross-origin.
 */
export function sameOriginIfLoopback(baseUrl: string | undefined): string | undefined {
  if (!baseUrl || typeof window === "undefined") return baseUrl;
  try {
    const target = new URL(baseUrl);
    const here = window.location;
    if (LOOPBACK_HOSTS.has(target.hostname) && LOOPBACK_HOSTS.has(here.hostname) && target.port === here.port && target.protocol === here.protocol) return here.origin;
  } catch { /* not a URL: leave it as it is */ }
  return baseUrl;
}

export function resolveBackendRuntimeConfig(
  env: Record<string, string | undefined>,
  injected: Partial<BackendRuntimeConfig> = {},
): BackendRuntimeConfig {
  return {
    apiBaseUrl: sameOriginIfLoopback(injected.apiBaseUrl || env.VITE_SKETCH2LIFE_API_BASE_URL || env.VITE_BE1_BASE_URL),
    organizationId: injected.organizationId || env.VITE_SKETCH2LIFE_ORGANIZATION_ID || env.VITE_BE1_ORGANIZATION_ID,
  };
}
