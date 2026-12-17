import { afterEach, describe, expect, it, vi } from "vitest";
import { sameOriginIfLoopback } from "./backendRuntimeConfig";

function pageAt(url: string) {
  const location = new URL(url);
  vi.stubGlobal("window", { location });
}

afterEach(() => vi.unstubAllGlobals());

describe("sameOriginIfLoopback", () => {
  it("answers the page's own origin when the base URL is this dev server under another loopback name", () => {
    pageAt("http://localhost:5174/login");
    expect(sameOriginIfLoopback("http://127.0.0.1:5174")).toBe("http://localhost:5174");
    pageAt("http://127.0.0.1:5174/login");
    expect(sameOriginIfLoopback("http://localhost:5174")).toBe("http://127.0.0.1:5174");
  });

  it("leaves a different port, a real host or no value alone", () => {
    pageAt("http://localhost:5174/");
    expect(sameOriginIfLoopback("http://127.0.0.1:58100")).toBe("http://127.0.0.1:58100");
    expect(sameOriginIfLoopback("https://api.example.test")).toBe("https://api.example.test");
    expect(sameOriginIfLoopback(undefined)).toBeUndefined();
    expect(sameOriginIfLoopback("not a url")).toBe("not a url");
  });
});
