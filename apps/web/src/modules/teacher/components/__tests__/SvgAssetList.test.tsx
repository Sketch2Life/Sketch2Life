import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { SvgCatalogAssetResponseV1 } from "../../../../shared/api/teacherSvgCatalogApi";
import { SvgAssetList, validateSvgAssetInput } from "../SvgAssetList";

afterEach(cleanup);

const asset: SvgCatalogAssetResponseV1 = {
  contract: "SvgCatalogAssetResponseV1",
  catalog_entry_id: "asset-1",
  source_asset_ref: "source/asset-1",
  source_asset_version: 1,
  canonical_asset_ref: "canonical/asset-1",
  canonical_asset_version: 1,
  source_sha256: "a".repeat(64),
  canonical_sha256: "b".repeat(64),
  topic_key: "animals",
  title_vi: "Con mèo",
  alt_text_vi: "Một con mèo",
  source_uri: "https://example.test/cat.svg",
  license_id: "CC0",
  license_uri: "https://example.test/license",
  visibility_scope: "ORGANIZATION",
  organization_id: "org-1",
  source_label: "Trường Mầm Non A",
  created_by: "teacher-1",
  readiness: "FUTURE_READINESS",
  readiness_reasons: [],
  structural_facts: {},
  review_state: "FUTURE_REVIEW_STATE",
  document: {
    schema_version: "SvgDocumentV1",
    view_box: "0 0 100 100",
    paths: [{ path_id: "p1", d: "M 1 1 L 90 90", fill: "none", stroke: "#315f42", stroke_width: 2 }],
  },
};

describe("SvgAssetList", () => {
  it("lists source, review state and a thumbnail per item, and keeps unknown chips neutral", async () => {
    const loadAsset = vi.fn(async () => asset);
    const onSelect = vi.fn();
    const { container } = render(
      <SvgAssetList assets={[{ ...asset, document: null }]} onSelect={onSelect} onCreate={vi.fn(async () => undefined)} loadAsset={loadAsset} />,
    );
    expect(screen.getAllByRole("columnheader").map((header) => header.textContent)).toEqual(["Hình", "Tiêu đề", "Chủ đề", "Nguồn", "Khả năng hướng dẫn", "Trạng thái duyệt"]);
    // The unknown readiness and review codes each get one neutral chip.
    expect(screen.getAllByText("Đang xử lý")).toHaveLength(2);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("button", { name: "Thêm SVG cho tổ chức" })).toBeTruthy();
    expect(screen.getByRole("cell", { name: "Trường Mầm Non A" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Con mèo" }));
    expect(onSelect).toHaveBeenCalledWith(expect.objectContaining({ catalog_entry_id: "asset-1" }));
    const preview = await screen.findByRole("img", { name: "Hình thu nhỏ: Con mèo" });
    expect(loadAsset).toHaveBeenCalledWith("asset-1");
    expect(preview.getAttribute("viewBox")).toBe("0 0 100 100");
    expect(preview.querySelector("path")?.getAttribute("d")).toBe("M 1 1 L 90 90");
    expect(container.querySelector("[onload]")).toBeNull();
    expect(container.querySelector("[dangerouslySetInnerHTML]")).toBeNull();
  });

  it("validates https provenance, topic format, field lengths, and source size", () => {
    const valid = {
      title_vi: "Con mèo",
      topic_key: "animals",
      alt_text_vi: "Một con mèo",
      source_uri: "https://example.test/cat.svg",
      license_id: "CC0-1.0",
      license_uri: "https://example.test/license",
      source_svg: "<svg/>",
    };
    expect(validateSvgAssetInput(valid)).toBeNull();
    expect(validateSvgAssetInput({ ...valid, source_uri: "http://example.test/cat.svg" })).toContain("HTTPS");
    expect(validateSvgAssetInput({ ...valid, topic_key: "Animals" })).toContain("Chủ đề");
    expect(validateSvgAssetInput({ ...valid, source_svg: "x".repeat(1_000_001) })).toContain("1.000.000");
  });

  it("uses a valid topic pattern that accepts a hyphen", () => {
    render(<SvgAssetList assets={[]} onSelect={vi.fn()} onCreate={vi.fn(async () => undefined)} loadAsset={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Thêm SVG cho tổ chức" }));
    const topicInput = screen.getByLabelText("Mã chủ đề") as HTMLInputElement;
    expect(topicInput.pattern).toBe("[a-z0-9\\-]+");
    topicInput.value = "valid-topic";
    expect(topicInput.checkValidity()).toBe(true);
    topicInput.value = "invalid_topic";
    expect(topicInput.validity.patternMismatch).toBe(true);
  });

  it("trims text fields before validation and sending the asset", async () => {
    const onCreate = vi.fn(async () => undefined);
    render(<SvgAssetList assets={[]} onSelect={vi.fn()} onCreate={onCreate} loadAsset={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Thêm SVG cho tổ chức" }));
    fireEvent.change(screen.getByLabelText("Tên tiếng Việt"), { target: { value: "  Con mèo  " } });
    fireEvent.change(screen.getByLabelText("Mã chủ đề"), { target: { value: " animals " } });
    fireEvent.change(screen.getByLabelText("Mô tả thay thế"), { target: { value: "  Một con mèo  " } });
    fireEvent.change(screen.getByLabelText("Liên kết nguồn HTTPS"), { target: { value: " https://example.test/cat.svg " } });
    fireEvent.change(screen.getByLabelText("Mã giấy phép"), { target: { value: " CC0-1.0 " } });
    fireEvent.change(screen.getByLabelText("Liên kết giấy phép HTTPS"), { target: { value: " https://example.test/license " } });
    fireEvent.change(screen.getByLabelText("Hoặc dán SVG nguồn (tối đa 1.000.000 ký tự)"), { target: { value: "<svg/>" } });
    fireEvent.submit(screen.getByLabelText("Tên tiếng Việt").closest("form")!);

    await waitFor(() => expect(onCreate).toHaveBeenCalledOnce());
    expect(onCreate).toHaveBeenCalledWith({
      contract: "SvgCatalogAssetCreateRequestV1",
      title_vi: "Con mèo",
      topic_key: "animals",
      alt_text_vi: "Một con mèo",
      source_uri: "https://example.test/cat.svg",
      license_id: "CC0-1.0",
      license_uri: "https://example.test/license",
      source_svg: "<svg/>",
    });
  });
});
