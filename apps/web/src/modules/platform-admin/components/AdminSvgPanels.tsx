import { useRef, useState, type FormEvent, type ReactNode } from "react";
import {
  createSvgCatalogAsset,
  createSvgGuideRevision,
  decideSvgCatalogAsset,
  svgCatalogAdminErrorMessage,
  validateSvgGuideRequest,
  type CreateSvgGuideRevisionRequestV1,
  type SvgCatalogAssetCreateRequestV1,
  type SvgCatalogAssetResponseV1,
  type SvgDocumentV1,
  type SvgGuideRevisionReceiptV1,
  type SvgReviewDecision,
  type SketchStrokeGuideV3,
} from "../services/svgCatalogAdminService";
import { SvgDrawing } from "../../../shared/components/SvgDrawing";
import { Button, Field } from "./AdminUI";

const emptyAsset: SvgCatalogAssetCreateRequestV1 = {
  contract: "SvgCatalogAssetCreateRequestV1",
  title_vi: "",
  topic_key: "",
  alt_text_vi: "",
  source_uri: "",
  license_id: "",
  license_uri: "",
  source_svg: "",
};

function errorMessage(error: unknown) {
  if (error instanceof Error && !("code" in error)) return error.message;
  return svgCatalogAdminErrorMessage(error);
}

function stateLabel(value: string) {
  const labels: Record<string, string> = {
    STROKE_READY: "Đủ nét để hướng dẫn",
    REQUIRES_MANUAL_AUTHORING: "Cần thêm hướng dẫn nét",
    STATIC_ONLY: "Chỉ dùng hình tĩnh",
    NOT_SUBMITTED: "Chưa gửi duyệt",
    PENDING_REVIEW: "Chờ duyệt",
    PENDING: "Chờ duyệt",
    APPROVED: "Đã duyệt",
    REJECTED: "Đã từ chối",
    ARCHIVED: "Đã lưu trữ",
  };
  return labels[value] ?? "Trạng thái khác";
}

/** A drawing that only waits for approval is not a drawing that needs more work. */
export function SvgReadinessState({ asset }: { asset: Pick<SvgCatalogAssetResponseV1, "readiness" | "review_state" | "readiness_reasons"> }) {
  const waiting = asset.readiness === "REQUIRES_MANUAL_AUTHORING"
    && asset.review_state !== "APPROVED"
    && asset.readiness_reasons.every((reason) => reason === "EDUCATOR_REVIEW_REQUIRED" || reason === "CURATOR_GROUPING_NOT_ENABLED");
  return <span className="pa-svg-chip">{waiting ? "Sẵn sàng sau khi duyệt" : stateLabel(asset.readiness)}</span>;
}

/** Who sees the drawing, or will see it once the school's request is approved. */
export function svgAudienceLabel(asset: Pick<SvgCatalogAssetResponseV1, "visibility_scope" | "audience" | "review_state">) {
  if (asset.visibility_scope === "PLATFORM") return "Toàn nền tảng";
  if (asset.audience !== "PUBLIC") return "Chỉ trong trường";
  return asset.review_state === "APPROVED" ? "Công khai cho mọi trường" : "Xin công khai cho mọi trường";
}

export function SvgState({ value }: { value: string }) {
  return <span className="pa-svg-chip">{stateLabel(value)}</span>;
}

function SvgPreview({ document }: { document: SvgDocumentV1 | null }) {
  if (!document) return <p className="pa-muted">Chưa có bản xem trước cho mục này.</p>;
  return (
    <div className="pa-svg-preview" aria-label="Bản xem trước SVG">
      <SvgDrawing document={document} label="Hình SVG đã chuẩn hóa" />
    </div>
  );
}

function Receipt({ title, value }: { title: string; value: ReactNode }) {
  return (
    <div className="pa-svg-receipt" role="status">
      <strong>{title}</strong>
      {value}
    </div>
  );
}

export function SvgCreatePanel({ onBack, onOpen }: { onBack: () => void; onOpen: (catalogEntryId: string) => void }) {
  const assetSubmitLock = useRef(false);
  const [assetForm, setAssetForm] = useState(emptyAsset);
  const [assetBusy, setAssetBusy] = useState(false);
  const [assetError, setAssetError] = useState("");
  const [assetReceipt, setAssetReceipt] = useState<SvgCatalogAssetResponseV1 | null>(null);

  async function submitAsset(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (assetSubmitLock.current) return;
    assetSubmitLock.current = true;
    setAssetBusy(true);
    setAssetError("");
    setAssetReceipt(null);
    try {
      const result = await createSvgCatalogAsset(assetForm);
      setAssetReceipt(result);
    } catch (error) {
      setAssetError(errorMessage(error));
    } finally {
      assetSubmitLock.current = false;
      setAssetBusy(false);
    }
  }

  return (
    <div className="pa-panel pa-padded pa-svg-workspace">
      <div><Button onClick={onBack}>Quay lại danh sách</Button></div>
      <section className="grid gap-4" aria-labelledby="pa-svg-create-title">
        <div>
          <h2 id="pa-svg-create-title" className="m-0">Tạo mục SVG</h2>
          <p className="pa-muted mt-1">Nhập nguồn và thông tin giấy phép. Nội dung được gửi dưới dạng dữ liệu SVG.</p>
        </div>
        <form className="pa-form grid gap-4" onSubmit={submitAsset}>
          <div className="pa-form-grid">
            <Field label="Tiêu đề tiếng Việt"><input required minLength={1} maxLength={300} value={assetForm.title_vi} onChange={(event) => setAssetForm({ ...assetForm, title_vi: event.target.value })} /></Field>
            <Field label="Mã chủ đề"><input required minLength={1} maxLength={120} pattern="[a-z0-9\-]+" value={assetForm.topic_key} onChange={(event) => setAssetForm({ ...assetForm, topic_key: event.target.value })} /></Field>
            <Field label="Văn bản thay thế"><input required minLength={1} maxLength={500} value={assetForm.alt_text_vi} onChange={(event) => setAssetForm({ ...assetForm, alt_text_vi: event.target.value })} /></Field>
            <Field label="Mã giấy phép"><input required minLength={1} maxLength={120} value={assetForm.license_id} onChange={(event) => setAssetForm({ ...assetForm, license_id: event.target.value })} /></Field>
            <Field label="Đường dẫn nguồn HTTPS"><input required type="url" maxLength={2048} value={assetForm.source_uri} onChange={(event) => setAssetForm({ ...assetForm, source_uri: event.target.value })} /></Field>
            <Field label="Đường dẫn giấy phép HTTPS"><input required type="url" maxLength={2048} value={assetForm.license_uri} onChange={(event) => setAssetForm({ ...assetForm, license_uri: event.target.value })} /></Field>
          </div>
          <Field label="Mã SVG nguồn" hint="Tối đa 1.000.000 ký tự.">
            <textarea required minLength={1} maxLength={1_000_000} rows={6} spellCheck={false} value={assetForm.source_svg} onChange={(event) => setAssetForm({ ...assetForm, source_svg: event.target.value })} />
          </Field>
          {assetError && <p className="pa-svg-error" role="alert">{assetError}</p>}
          <Button primary type="submit" disabled={assetBusy}>{assetBusy ? "Đang tạo…" : "Tạo mục SVG"}</Button>
        </form>
        {assetReceipt && (
          <>
            <AssetResult asset={assetReceipt} />
            <div><Button onClick={() => onOpen(assetReceipt.catalog_entry_id)}>Mở chi tiết mục vừa tạo</Button></div>
          </>
        )}
      </section>
    </div>
  );
}

export function SvgItemWorkspace({ asset, canReview, onBack, onChanged }: {
  asset: SvgCatalogAssetResponseV1;
  canReview: boolean;
  onBack: () => void;
  onChanged: () => void;
}) {
  // Guides are authored here only for platform drawings; a school's drawing keeps the school's guide.
  const tabs = asset.visibility_scope === "PLATFORM" ? ["Duyệt", "Phiên bản hướng dẫn"] : ["Duyệt"];
  const [activeTab, setActiveTab] = useState(0);

  const guideSubmitLock = useRef(false);
  const [guideJson, setGuideJson] = useState("");
  const [guideBusy, setGuideBusy] = useState(false);
  const [guideError, setGuideError] = useState("");
  const [guideReceipt, setGuideReceipt] = useState<SvgGuideRevisionReceiptV1 | null>(null);

  const decisionLock = useRef(false);
  const [reason, setReason] = useState("");
  const [deciding, setDeciding] = useState<SvgReviewDecision | null>(null);
  const [decisionError, setDecisionError] = useState("");
  const [decisionNotice, setDecisionNotice] = useState("");

  async function submitGuide(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (guideSubmitLock.current) return;
    guideSubmitLock.current = true;
    setGuideBusy(true);
    setGuideError("");
    setGuideReceipt(null);
    try {
      const guide = JSON.parse(guideJson) as SketchStrokeGuideV3;
      const body: CreateSvgGuideRevisionRequestV1 = { contract: "CreateSvgGuideRevisionRequestV1", guide };
      validateSvgGuideRequest(body);
      if (
        guide.source_asset_ref !== asset.source_asset_ref
        || guide.source_asset_version !== asset.source_asset_version
        || guide.source_sha256 !== asset.source_sha256
      ) {
        setGuideError(svgCatalogAdminErrorMessage({ code: "SVG_GUIDE_SOURCE_MISMATCH" }));
        return;
      }
      const result = await createSvgGuideRevision(asset.catalog_entry_id, body);
      setGuideReceipt(result);
      onChanged();
    } catch (error) {
      setGuideError(error instanceof SyntaxError ? "Nội dung hướng dẫn cần là JSON hợp lệ." : errorMessage(error));
    } finally {
      guideSubmitLock.current = false;
      setGuideBusy(false);
    }
  }

  async function decide(decision: SvgReviewDecision) {
    if (decisionLock.current) return;
    if (decision === "REJECT" && !reason.trim()) {
      setDecisionError("Cần nêu lý do khi từ chối.");
      return;
    }
    decisionLock.current = true;
    setDeciding(decision);
    setDecisionError("");
    setDecisionNotice("");
    try {
      await decideSvgCatalogAsset(asset.catalog_entry_id, {
        contract: "SvgReviewDecisionRequestV1",
        source_sha256: asset.source_sha256,
        guide_sha256: asset.latest_guide_sha256 ?? null,
        decision,
        ...(reason.trim() ? { reason: reason.trim() } : {}),
      });
      setDecisionNotice(decision === "APPROVE" ? "Đã duyệt mục SVG." : "Đã từ chối mục SVG.");
      setReason("");
      onChanged();
    } catch (error) {
      setDecisionError(errorMessage(error));
    } finally {
      decisionLock.current = false;
      setDeciding(null);
    }
  }

  const busy = guideBusy || deciding !== null;
  const reviewable = asset.review_state !== "ARCHIVED" && asset.review_state !== "NOT_SUBMITTED";

  return (
    <>
      <div><Button onClick={onBack} disabled={busy}>Quay lại danh sách</Button></div>
      <AssetResult asset={asset} />
      <div className="pa-panel pa-padded pa-svg-workspace">
        <div className="pa-svg-tabs" role="tablist" aria-label="SVG">
          {tabs.map((label, index) => (
            <button key={label} type="button" role="tab" id={`pa-svg-tab-${index}`} aria-controls={`pa-svg-panel-${index}`} aria-selected={activeTab === index} tabIndex={activeTab === index ? 0 : -1} onClick={() => setActiveTab(index)} onKeyDown={(event) => {
              if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
              event.preventDefault();
              const next = event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1 : (index + 1) % tabs.length;
              setActiveTab(next);
              document.getElementById(`pa-svg-tab-${next}`)?.focus();
            }}>{label}</button>
          ))}
        </div>
        <section className="pa-svg-tab-panel grid gap-4" role="tabpanel" id="pa-svg-panel-0" aria-labelledby="pa-svg-tab-0" hidden={activeTab !== 0}>
          <div>
            <h2 className="m-0">Duyệt mục SVG</h2>
            <p className="pa-muted mt-1">Một quyết định áp dụng cho hình nguồn, hướng dẫn mới nhất và quyền nhóm nét. Người tạo hoặc người gửi không tự duyệt.</p>
          </div>
          {asset.visibility_scope === "ORGANIZATION" && asset.review_state !== "APPROVED" && (
            <p className="m-0"><strong>{asset.audience === "PUBLIC"
              ? "Trường xin công khai: nếu duyệt, mọi trường sẽ nhìn thấy hình này."
              : "Trường xin dùng nội bộ: nếu duyệt, chỉ trường đó nhìn thấy hình này."}</strong></p>
          )}
          <GuideSummary guide={asset.latest_guide ?? null} />
          {!canReview && <p className="pa-muted m-0">Bạn có thể xem, nhưng tài khoản chưa có quyền duyệt nội dung.</p>}
          {canReview && reviewable && (
            <div className="pa-form grid gap-4">
              <Field label="Lý do từ chối" hint="Bắt buộc khi từ chối; tối đa 1000 ký tự.">
                <textarea maxLength={1000} rows={3} value={reason} onChange={(event) => setReason(event.target.value)} />
              </Field>
              <div className="pa-svg-actions">
                {asset.review_state !== "APPROVED" && <Button primary disabled={busy} onClick={() => void decide("APPROVE")}>{deciding === "APPROVE" ? "Đang duyệt…" : "Duyệt"}</Button>}
                {asset.review_state !== "REJECTED" && <Button disabled={busy} onClick={() => void decide("REJECT")}>{deciding === "REJECT" ? "Đang từ chối…" : "Từ chối"}</Button>}
              </div>
            </div>
          )}
          {decisionError && <p className="pa-svg-error" role="alert">{decisionError}</p>}
          {decisionNotice && <p className="m-0" role="status">{decisionNotice}</p>}
        </section>

        {asset.visibility_scope === "PLATFORM" && (
          <section className="pa-svg-tab-panel grid gap-4" role="tabpanel" id="pa-svg-panel-1" aria-labelledby="pa-svg-tab-1" hidden={activeTab !== 1}>
            <div>
              <h2 className="m-0">Tạo phiên bản hướng dẫn</h2>
              <p className="pa-muted mt-1">Mã nguồn, phiên bản và mã băm trong hướng dẫn phải khớp chính xác mục đang xem. Phiên bản mới cần được duyệt lại.</p>
            </div>
            <form className="pa-form grid gap-4" onSubmit={submitGuide}>
              <Field label="Nội dung hướng dẫn JSON" hint="Từ 1 đến 64 phần và từ 4 đến 8 bước.">
                <textarea required rows={6} spellCheck={false} value={guideJson} onChange={(event) => setGuideJson(event.target.value)} />
              </Field>
              {guideError && <p className="pa-svg-error" role="alert">{guideError}</p>}
              <Button primary type="submit" disabled={busy}>{guideBusy ? "Đang lưu…" : "Tạo phiên bản hướng dẫn"}</Button>
            </form>
            {guideReceipt && (
              <Receipt title="Đã tạo phiên bản hướng dẫn" value={<dl><dt>Mã hướng dẫn</dt><dd>{guideReceipt.guide_revision_id}</dd><dt>Phiên bản</dt><dd>{guideReceipt.guide_revision}</dd><dt>Trạng thái</dt><dd><SvgState value={guideReceipt.review_state} /></dd><dt>Mã băm hướng dẫn</dt><dd className="pa-svg-hash">{guideReceipt.guide_sha256}</dd></dl>} />
            )}
          </section>
        )}
      </div>
    </>
  );
}

function GuideSummary({ guide }: { guide: SvgGuideRevisionReceiptV1 | null }) {
  if (!guide) return <p className="pa-muted m-0">Mục này chưa có hướng dẫn nét vẽ. Quyết định chỉ áp dụng cho hình nguồn.</p>;
  const stages = Array.isArray(guide.guide?.stages) ? guide.guide.stages : [];
  return (
    <div className="pa-svg-receipt">
      <strong>Hướng dẫn mới nhất: phiên bản {guide.guide_revision} · <SvgState value={guide.review_state} /></strong>
      <ol className="pa-svg-stages">
        {stages.map((stage) => <li key={stage.step_index}>{stage.instruction_vi}</li>)}
      </ol>
    </div>
  );
}

function AssetResult({ asset }: { asset: SvgCatalogAssetResponseV1 }) {
  return (
    <article className="pa-svg-asset-result">
      <div className="pa-svg-result-heading">
        <div><h3>{asset.title_vi}</h3><code>{asset.catalog_entry_id}</code></div>
        <div className="pa-svg-chips"><SvgReadinessState asset={asset} /><SvgState value={asset.review_state} /></div>
      </div>
      <p>{asset.alt_text_vi}</p>
      <dl className="pa-svg-result-data">
        <dt>Nguồn</dt><dd>{asset.source_label}</dd>
        <dt>Mã nguồn</dt><dd>{asset.source_asset_ref} · phiên bản {asset.source_asset_version}</dd>
        <dt>Mã băm nguồn</dt><dd className="pa-svg-hash">{asset.source_sha256}</dd>
        <dt>Phạm vi hiển thị</dt><dd>{svgAudienceLabel(asset)}</dd>
        <dt>Số nét</dt><dd>{asset.document?.paths.length ?? 0}</dd>
        {asset.review_reason && <><dt>Lý do từ chối</dt><dd>{asset.review_reason}</dd></>}
      </dl>
      <SvgPreview document={asset.document} />
    </article>
  );
}
