import { TeacherEmptyState as EmptyState } from "./TeacherEmptyState";
import { useState, type ChangeEvent, type FormEvent, type ReactNode, useRef } from "react";
import {
  type SvgCatalogAssetCreateRequestV1,
  type SvgCatalogAssetResponseV1,
} from "../../../shared/api/teacherSvgCatalogApi";
import { SvgThumbnail } from "../../../shared/components/SvgDrawing";
import { Button, DataTable, FormField, StatusBadge, type DataTableColumn } from "../../../shared/ui";
import { useTouchedFields } from "../../../shared/ui/useTouchedFields";
import { FormActionBar } from "./FormActionBar";
import { teacherStatusMeta } from "../services/teacherStatus";

import { AccessibleDialog } from "../../../shared/components/ui";
import { TeacherPanelHeading } from "./TeacherDirectory";

const MAX_SOURCE_CHARS = 1_000_000;
const TOPIC_KEY = /^[a-z0-9-]+$/;

const titleLinkStyle = {
  minHeight: 44,
  padding: 0,
  border: 0,
  background: "transparent",
  color: "inherit",
  font: "inherit",
  fontWeight: 700,
  textAlign: "left" as const,
  textDecoration: "underline",
  textUnderlineOffset: 3,
  cursor: "pointer",
};

export function validateSvgAssetInput(input: Omit<SvgCatalogAssetCreateRequestV1, "contract">): string | null {
  if (input.title_vi.trim().length < 1 || input.title_vi.trim().length > 300) return "Tên SVG cần có từ 1 đến 300 ký tự.";
  if (input.topic_key.trim().length < 1 || input.topic_key.trim().length > 120 || !TOPIC_KEY.test(input.topic_key.trim())) {
    return "Chủ đề dùng 1–120 ký tự thường, số hoặc dấu gạch ngang.";
  }
  if (input.alt_text_vi.trim().length < 1 || input.alt_text_vi.trim().length > 500) return "Mô tả thay thế cần có từ 1 đến 500 ký tự.";
  if (input.source_uri.trim().length < 1 || input.source_uri.length > 2048 || !isHttpsUrl(input.source_uri)) {
    return "Liên kết nguồn phải là URL HTTPS hợp lệ, tối đa 2.048 ký tự.";
  }
  if (input.license_id.trim().length < 1 || input.license_id.trim().length > 120) return "Mã giấy phép cần có từ 1 đến 120 ký tự.";
  if (!isHttpsUrl(input.license_uri)) return "Liên kết giấy phép phải là URL HTTPS hợp lệ.";
  if (input.source_svg.length < 1 || input.source_svg.length > MAX_SOURCE_CHARS) return "SVG nguồn cần có từ 1 đến 1.000.000 ký tự.";
  return null;
}

function isHttpsUrl(value: string): boolean {
  try {
    return new URL(value.trim()).protocol === "https:";
  } catch {
    return false;
  }
}

/** A drawing that only waits for approval is not a drawing that needs more work. */
export function svgReadinessMeta(asset: Pick<SvgCatalogAssetResponseV1, "readiness" | "review_state" | "readiness_reasons">) {
  const waiting = asset.readiness === "REQUIRES_MANUAL_AUTHORING"
    && asset.review_state !== "APPROVED"
    && asset.readiness_reasons.every((reason) => reason === "EDUCATOR_REVIEW_REQUIRED" || reason === "CURATOR_GROUPING_NOT_ENABLED");
  return waiting ? { label: "Sẵn sàng sau khi duyệt", tone: "neutral" as const } : teacherStatusMeta(asset.readiness);
}

interface AssetForm {
  title_vi: string;
  topic_key: string;
  alt_text_vi: string;
  source_uri: string;
  license_id: string;
  license_uri: string;
  source_svg: string;
}

const emptyForm: AssetForm = {
  title_vi: "",
  topic_key: "",
  alt_text_vi: "",
  source_uri: "",
  license_id: "",
  license_uri: "",
  source_svg: "",
};

export interface SvgAssetListProps {
  assets: SvgCatalogAssetResponseV1[];
  onSelect: (asset: SvgCatalogAssetResponseV1) => void;
  onCreate: (body: SvgCatalogAssetCreateRequestV1) => Promise<void>;
  /** Reads one item with its drawing; the list itself carries no drawing. */
  loadAsset: (catalogEntryId: string) => Promise<SvgCatalogAssetResponseV1>;
  creating?: boolean;
  loading?: boolean;
  /** A search or filter is active, so an empty list does not mean an empty catalog. */
  filtered?: boolean;
  pagination?: ReactNode;
  toolbar?: ReactNode;
  headingBadge?: ReactNode;
}

export function SvgAssetList({ assets, onSelect, onCreate, loadAsset, creating = false, loading = false, filtered = false, pagination, toolbar, headingBadge }: SvgAssetListProps) {
  const touchedFields = useTouchedFields();
  const [createOpen, setCreateOpen] = useState(false);
  const createButton = useRef<HTMLButtonElement>(null);
  const [form, setForm] = useState<AssetForm>(emptyForm);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function update(field: keyof AssetForm, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
    setError(null);
  }

  async function readSvgFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".svg") && file.type !== "image/svg+xml") {
      setError("Hãy chọn một tệp SVG.");
      event.currentTarget.value = "";
      return;
    }
    try {
      const contents = await file.text();
      if (contents.length > MAX_SOURCE_CHARS) {
        setError("SVG nguồn vượt quá giới hạn 1.000.000 ký tự.");
        return;
      }
      update("source_svg", contents);
    } catch {
      setError("Không thể đọc tệp SVG. Hãy chọn lại tệp.");
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalized = {
      ...form,
      title_vi: form.title_vi.trim(),
      topic_key: form.topic_key.trim(),
      alt_text_vi: form.alt_text_vi.trim(),
      source_uri: form.source_uri.trim(),
      license_id: form.license_id.trim(),
      license_uri: form.license_uri.trim(),
    };
    const validation = validateSvgAssetInput(normalized);
    if (validation) {
      setError(validation);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onCreate({ contract: "SvgCatalogAssetCreateRequestV1", ...normalized });
      setForm(emptyForm); touchedFields.reset(); setCreateOpen(false);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Không thể tạo SVG lúc này.");
    } finally {
      setBusy(false);
    }
  }

  const columns: DataTableColumn<SvgCatalogAssetResponseV1>[] = [
    {
      key: "thumbnail",
      header: "Hình",
      render: (asset) => <SvgThumbnail cacheKey={`${asset.catalog_entry_id}:${asset.source_sha256}`} title={asset.title_vi} load={() => loadAsset(asset.catalog_entry_id)} />,
    },
    {
      key: "title",
      header: "Tiêu đề",
      render: (asset) => <button type="button" style={titleLinkStyle} onClick={() => onSelect(asset)}>{asset.title_vi}</button>,
    },
    { key: "topic", header: "Chủ đề", render: (asset) => asset.topic_key },
    { key: "source", header: "Nguồn", render: (asset) => asset.source_label },
    {
      key: "readiness",
      header: "Khả năng hướng dẫn",
      render: (asset) => {
        const readiness = svgReadinessMeta(asset);
        return <StatusBadge tone={readiness.tone}>{readiness.label}</StatusBadge>;
      },
    },
    {
      key: "review",
      header: "Trạng thái duyệt",
      render: (asset) => {
        const review = teacherStatusMeta(asset.review_state);
        return <StatusBadge tone={review.tone}>{review.label}</StatusBadge>;
      },
    },
  ];

  return (
    <section className="teacher-directory" aria-labelledby="svg-assets-heading">
      <TeacherPanelHeading id="svg-assets-heading" title="SVG hiện có">
        {headingBadge}
        <Button ref={createButton} type="button" variant="primary" onClick={() => setCreateOpen(true)}>Thêm SVG cho tổ chức</Button>
      </TeacherPanelHeading>
      {toolbar}
        <DataTable
          className="teacher-svg-table teacher-table"
          density="dense"
          caption="Danh sách hình vẽ SVG"
          columns={columns}
          rows={assets}
          getRowKey={(asset) => asset.catalog_entry_id}
          loading={loading}
          emptyState={filtered
            ? <EmptyState title="Không có hình phù hợp" description="Thử từ khóa khác hoặc bỏ bớt bộ lọc." />
            : <EmptyState title="Chưa có hình vẽ SVG nào. Bấm “Thêm SVG cho tổ chức” để thêm." />}
        />
      {pagination && <div className="teacher-directory-footer">{pagination}</div>}
      <AccessibleDialog open={createOpen} onOpenChange={(open) => { if (!busy && !creating) setCreateOpen(open); }}
        title="Thêm SVG cho tổ chức" showTitle showClose={!busy && !creating} className="teacher-svg-create-dialog"
        onCloseAutoFocus={(event) => { event.preventDefault(); createButton.current?.focus(); }}>
        <form onSubmit={(event) => void submit(event)} className="cozy-form-stack" style={{ paddingTop: 16, marginTop: 12, borderTop: "1px solid var(--s2l-ui-rule)" }}>
          <section className="cozy-form-stack">
            <div className="tp-form-section-intro">
              <h3>1. Nội dung</h3>
            </div>
            <div className="cozy-form-grid">
              <div className="cozy-span-3">
                <FormField error={touchedFields.errorFor("title_vi", !form.title_vi.trim(), "Nhập tên tiếng Việt.")} label="Tên tiếng Việt" htmlFor="svg-asset-title" required>
                  <input onBlur={() => touchedFields.touch("title_vi")} id="svg-asset-title" className="cozy-input" required maxLength={300} value={form.title_vi} onChange={(event) => update("title_vi", event.currentTarget.value)} />
                </FormField>
              </div>
              <div className="cozy-span-3">
                <FormField error={touchedFields.errorFor("topic_key", !/^[a-z0-9-]+$/.test(form.topic_key.trim()), "Chủ đề dùng chữ thường, số hoặc dấu gạch ngang.")} label="Mã chủ đề" htmlFor="svg-asset-topic" required help="Chữ thường, số và dấu gạch ngang. Ví dụ: dong-vat">
                  <input onBlur={() => touchedFields.touch("topic_key")} id="svg-asset-topic" className="cozy-input" required maxLength={120} pattern="[a-z0-9\-]+" value={form.topic_key} onChange={(event) => update("topic_key", event.currentTarget.value)} />
                </FormField>
              </div>
              <div className="cozy-span-6">
                <FormField error={touchedFields.errorFor("alt_text_vi", !form.alt_text_vi.trim(), "Nhập mô tả thay thế.")} label="Mô tả thay thế" htmlFor="svg-asset-alt" required>
                  <textarea onBlur={() => touchedFields.touch("alt_text_vi")} id="svg-asset-alt" className="cozy-textarea" rows={3} required maxLength={500} value={form.alt_text_vi} onChange={(event) => update("alt_text_vi", event.currentTarget.value)} />
                </FormField>
              </div>
            </div>
          </section>

          <section className="cozy-form-stack">
            <div className="tp-form-section-intro">
              <h3>2. Nguồn và giấy phép</h3>
            </div>
            <div className="cozy-form-grid">
              <div className="cozy-span-6">
                <FormField error={touchedFields.errorFor("source_uri", !isHttpsUrl(form.source_uri), "Nhập liên kết HTTPS hợp lệ.")} label="Liên kết nguồn HTTPS" htmlFor="svg-asset-source-uri" required>
                  <input onBlur={() => touchedFields.touch("source_uri")} id="svg-asset-source-uri" className="cozy-input" required type="url" value={form.source_uri} onChange={(event) => update("source_uri", event.currentTarget.value)} />
                </FormField>
              </div>
              <div className="cozy-span-3">
                <FormField error={touchedFields.errorFor("license_id", !form.license_id.trim(), "Nhập mã giấy phép.")} label="Mã giấy phép" htmlFor="svg-asset-license-id" required>
                  <input onBlur={() => touchedFields.touch("license_id")} id="svg-asset-license-id" className="cozy-input" required maxLength={120} value={form.license_id} onChange={(event) => update("license_id", event.currentTarget.value)} />
                </FormField>
              </div>
              <div className="cozy-span-3">
                <FormField error={touchedFields.errorFor("license_uri", !isHttpsUrl(form.license_uri), "Nhập liên kết HTTPS hợp lệ.")} label="Liên kết giấy phép HTTPS" htmlFor="svg-asset-license-uri" required>
                  <input onBlur={() => touchedFields.touch("license_uri")} id="svg-asset-license-uri" className="cozy-input" required type="url" value={form.license_uri} onChange={(event) => update("license_uri", event.currentTarget.value)} />
                </FormField>
              </div>
            </div>
          </section>

          <section className="cozy-form-stack">
            <div className="tp-form-section-intro">
              <h3>3. Tệp</h3>
            </div>
            <div className="cozy-form-grid">
              <div className="teacher-file-field cozy-span-6">
                <span className="cozy-form-label">Chọn tệp SVG</span>
                <label className="teacher-file-picker">
                  <span className="teacher-file-picker-button">Chọn tệp SVG</span>
                  <span className="teacher-file-picker-name">{form.source_svg ? "Đã chọn tệp SVG" : "Chưa chọn tệp"}</span>
                  <input className="teacher-file-picker-input" type="file" accept=".svg,image/svg+xml" onChange={(event) => void readSvgFile(event)} />
                </label>
              </div>
              <div className="cozy-span-6">
                <FormField error={touchedFields.errorFor("source_svg", !form.source_svg.trim(), "Chọn tệp hoặc dán SVG nguồn.")} label="Hoặc dán SVG nguồn (tối đa 1.000.000 ký tự)" htmlFor="svg-asset-source-svg" required>
                  <textarea onBlur={() => touchedFields.touch("source_svg")}
                    id="svg-asset-source-svg"
                    className="cozy-textarea"
                    rows={4}
                    required
                    maxLength={MAX_SOURCE_CHARS}
                    value={form.source_svg}
                    onChange={(event) => update("source_svg", event.currentTarget.value)}
                    style={{ fontFamily: "ui-monospace, monospace", fontSize: 12 }}
                  />
                </FormField>
              </div>
            </div>
          </section>

          {error && <p role="alert" className="s2l-alert" style={{ margin: 0 }}>{error}</p>}
          <FormActionBar>
            <Button type="submit" variant="primary" disabled={busy || creating}>
              {busy || creating ? "Đang tạo…" : "Tạo SVG"}
            </Button>
          </FormActionBar>
        </form>
      </AccessibleDialog>
    </section>
  );
}
