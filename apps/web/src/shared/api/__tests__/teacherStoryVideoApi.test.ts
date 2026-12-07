import { afterEach, describe, expect, it, vi } from "vitest";
import { teacherRunApi } from "../teacherRunApi";

afterEach(() => { vi.unstubAllGlobals(); window.sketch2lifeAuth = undefined; });
describe("story and video command contracts", () => {
  function mock() { window.sketch2lifeAuth = { getIdToken: async () => "bearer" }; const fetcher = vi.fn(async () => new Response("{}", { status: 200 })); vi.stubGlobal("fetch", fetcher); return fetcher; }
  it("sends rewrite and confirmation with their distinct story revisions", async () => { const f = mock(); await teacherRunApi.rewrite("run", 2, "hash", "hint", "key"); await teacherRunApi.confirmStory("run", 2, "hash", "key2"); const calls = f.mock.calls as unknown as [string, RequestInit][]; expect(JSON.parse(String(calls[0][1].body))).toEqual({ expected_story_revision: 2, expected_story_sha256: "hash", hint: "hint" }); expect(JSON.parse(String(calls[1][1].body))).toEqual({ expected_revision: 2, story_sha256: "hash" }); expect(new Headers(calls[0][1].headers).get("Idempotency-Key")).toBe("key"); });
  it("sends the three video decisions with keys and expected run revisions", async () => { const f = mock(); await teacherRunApi.generateVideo("run", 3, "hash", undefined, "a"); await teacherRunApi.generateVideo("run", 4, "hash", "OTHER", "b"); await teacherRunApi.unsuitable("run", 5, "gen", "OTHER", "c"); await teacherRunApi.complete("run", 6, "d"); const calls = f.mock.calls as unknown as [string, RequestInit][]; expect(calls.map(c => JSON.parse(String(c[1].body)))).toEqual([{ expected_revision: 3, story_sha256: "hash" }, { expected_revision: 4, story_sha256: "hash", quality_reason_code: "OTHER" }, { expected_revision: 5, generation_id: "gen", reason_code: "OTHER" }, { expected_revision: 6 }]); expect(calls.map(c => new Headers(c[1].headers).get("Idempotency-Key"))).toEqual(["a", "b", "c", "d"]); });
  it("re-confirms the same story revision and hash with a fresh key and no If-Match", async () => { const f = mock(); await teacherRunApi.confirmStory("run", 2, "same-hash", "confirm-1"); await teacherRunApi.confirmStory("run", 2, "same-hash", "confirm-2"); const calls = f.mock.calls as unknown as [string, RequestInit][]; expect(calls.map(c => JSON.parse(String(c[1].body)))).toEqual([{ expected_revision: 2, story_sha256: "same-hash" }, { expected_revision: 2, story_sha256: "same-hash" }]); expect(calls.map(c => new Headers(c[1].headers).get("Idempotency-Key"))).toEqual(["confirm-1", "confirm-2"]); expect(calls.every(c => !new Headers(c[1].headers).has("If-Match"))).toBe(true); });
  it("requests the owner token without a key or body", async () => { const f = mock(); await teacherRunApi.ownerToken("run"); const [url, init] = f.mock.calls[0] as unknown as [string, RequestInit]; expect(url.endsWith("/v1/story-runs/run/playback-token")).toBe(true); expect(new Headers(init.headers).has("Idempotency-Key")).toBe(false); expect(init.body).toBeUndefined(); });
});

describe("video reason contracts", () => {
  it.each(["SCARY", "WRONG_CONTENT", "DOES_NOT_MATCH_DRAWING", "LOW_QUALITY", "OTHER"] as const)("sends unsuitable reason %s", async reason => {
    window.sketch2lifeAuth = { getIdToken: async () => "bearer" };
    const fetcher = vi.fn(async () => new Response("{}", { status: 200 }));
    vi.stubGlobal("fetch", fetcher);
    await teacherRunApi.unsuitable("run", 5, "gen", reason, "key");
    const [, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ expected_revision: 5, generation_id: "gen", reason_code: reason });
  });
  it.each(["QUALITY_LOW", "NOT_MATCHING_STORY", "CONTENT_CONCERN", "OTHER"] as const)("sends regeneration reason %s", async reason => {
    window.sketch2lifeAuth = { getIdToken: async () => "bearer" };
    const fetcher = vi.fn(async () => new Response("{}", { status: 200 }));
    vi.stubGlobal("fetch", fetcher);
    await teacherRunApi.generateVideo("run", 5, "hash", reason, "key");
    const [, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ expected_revision: 5, story_sha256: "hash", quality_reason_code: reason });
  });
});
