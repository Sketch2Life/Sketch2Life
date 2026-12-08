import { afterEach, describe, expect, it, vi } from "vitest";
import type { LessonContent } from "../../../../shared/api/backendApi";
import { lessonContentSignature, normalizeIllustration, withIllustration } from "../lessonIllustration";
import { findLessonSvg, foldVietnamese, lessonSvgQueries, scoreSvgAsset } from "../lessonSvgMatch";

const mocks = vi.hoisted(() => ({ listSvgCatalogAssets: vi.fn() }));
vi.mock("../../../../shared/api/teacherSvgCatalogApi", () => ({ listSvgCatalogAssets: mocks.listSvgCatalogAssets }));

afterEach(() => { vi.clearAllMocks(); });

const asset = (id: string, title: string, topic: string, readiness = "STATIC_ONLY") =>
  ({ catalog_entry_id: id, title_vi: title, topic_key: topic, readiness });

describe("lesson illustration choices", () => {
  it("treats empty choices as no illustration", () => {
    expect(normalizeIllustration(undefined)).toBeNull();
    expect(normalizeIllustration({ svg_catalog_entry_id: null, svg_hidden: false, image_asset_ref: null })).toBeNull();
    expect(normalizeIllustration({ svg_catalog_entry_id: "svg-1", svg_hidden: true, image_asset_ref: null }))
      .toEqual({ svg_catalog_entry_id: null, svg_hidden: true, image_asset_ref: null });
  });

  it("keeps the illustration key out of the content when nothing is chosen", () => {
    const content = { title: "A", illustration: { svg_catalog_entry_id: null, svg_hidden: false, image_asset_ref: null } } as unknown as LessonContent;
    expect("illustration" in withIllustration(content, content.illustration)).toBe(false);
    expect(withIllustration(content, { svg_catalog_entry_id: null, svg_hidden: false, image_asset_ref: "upl_a" }).illustration)
      .toEqual({ svg_catalog_entry_id: null, svg_hidden: false, image_asset_ref: "upl_a" });
  });

  it("compares a missing illustration as equal to an empty one", () => {
    const plain = { title: "A" } as unknown as LessonContent;
    const empty = { title: "A", illustration: null } as unknown as LessonContent;
    const picked = { title: "A", illustration: { svg_catalog_entry_id: "svg-1", svg_hidden: false, image_asset_ref: null } } as unknown as LessonContent;
    expect(lessonContentSignature(plain)).toBe(lessonContentSignature(empty));
    expect(lessonContentSignature(plain)).not.toBe(lessonContentSignature(picked));
  });
});

describe("catalog drawing match for a lesson", () => {
  it("folds Vietnamese marks for comparison", () => {
    expect(foldVietnamese("  Con Mèo-Đen ")).toBe("con meo den");
  });

  it("scores whole words only and prefers an exact name", () => {
    expect(scoreSvgAsset(asset("a", "Con cá", "con-ca"), "con cá")).toBeGreaterThan(scoreSvgAsset(asset("b", "Con cá vàng", "ca-vang"), "con cá"));
    expect(scoreSvgAsset(asset("c", "Cái cân", "cai-can"), "cá")).toBe(0);
    expect(scoreSvgAsset(asset("d", "Mèo", "meo"), "")).toBe(0);
    expect(scoreSvgAsset(asset("e", "Con cá", "con-ca", "STROKE_READY"), "con cá")).toBeGreaterThan(scoreSvgAsset(asset("a", "Con cá", "con-ca"), "con cá"));
  });

  it("asks for the drawing subject first, then the subject without its classifier, then the topic", () => {
    expect(lessonSvgQueries("Con cá vàng", "Động vật")).toEqual(["Con cá vàng", "cá vàng", "Động vật"]);
    expect(lessonSvgQueries("Mèo", "mèo")).toEqual(["Mèo"]);
    expect(lessonSvgQueries("", " ")).toEqual([]);
  });

  it("returns the best approved drawing and falls back to the topic", async () => {
    mocks.listSvgCatalogAssets
      .mockResolvedValueOnce({ items: [asset("x", "Cá mập con", "ca-map")], total: 1 })
      .mockResolvedValueOnce({ items: [asset("y", "Động vật", "dong-vat"), asset("z", "Động vật", "dong-vat", "STROKE_READY")], total: 2 });
    const found = await findLessonSvg("org-1", "Mèo", "Động vật");
    expect(found?.catalog_entry_id).toBe("z");
    expect(mocks.listSvgCatalogAssets).toHaveBeenNthCalledWith(1, "org-1", expect.objectContaining({ query: "Mèo", reviewState: "APPROVED" }));
    expect(mocks.listSvgCatalogAssets).toHaveBeenNthCalledWith(2, "org-1", expect.objectContaining({ query: "Động vật" }));
  });

  it("returns null when no drawing fits", async () => {
    mocks.listSvgCatalogAssets.mockResolvedValue({ items: [asset("x", "Cái cân", "cai-can")], total: 1 });
    expect(await findLessonSvg("org-1", "Cá", "")).toBeNull();
  });
});
