import { TeacherEmptyState as EmptyState } from "../components/TeacherEmptyState";
import { Search } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import {
  createSvgCatalogAsset,
  createSvgGuideRevision,
  getSvgCatalogAsset,
  listSvgCatalogAssets,
  listSvgGuideRevisions,
  submitSvgCatalogAsset,
  type CreateSvgGuideRevisionRequestV1,
  type SvgCatalogAssetCreateRequestV1,
  type SvgCatalogAssetResponseV1,
  type SvgGuideRevisionReceiptV1,
  type SvgSubmissionAudience,
  type SvgVisibilityScope,
} from "../../../shared/api/teacherSvgCatalogApi";
import { configuredOrganizationId } from "../../../shared/api/backendApi";
import { PageHeading } from "../../../shared/components/FeatureAvailability";
import { SvgDrawing } from "../../../shared/components/SvgDrawing";
import { Alert, Button, Select, StatusBadge } from "../../../shared/ui";
import { GuideStudio } from "../../../shared/guides/GuideStudio";
import { SvgAssetList, svgReadinessMeta } from "../components/SvgAssetList";
import { SvgGuideAuthoring } from "../components/SvgGuideAuthoring";
import { SvgGuidePlayer } from "../components/SvgGuidePlayer";
import { teacherStatusMeta } from "../services/teacherStatus";

interface UiError {
  message: string;
  status: number;
}

function safeError(cause: unknown): UiError {
  if (typeof cause === "object" && cause !== null) {
    const record = cause as { message?: unknown; status?: unknown };
    const status = typeof record.status === "number" ? record.status : 0;
    if (status === 503) return { status, message: "Dịch vụ tạm thời chưa sẵn sàng. Hãy thử lại sau." };
    if (typeof record.message === "string" && record.message.trim()) return { status, message: record.message };
  }
  return { status: 0, message: "Không thể tải danh mục SVG lúc này. Hãy thử lại." };
}

const PAGE_SIZE = 20;

function scopeLabel(scope: string): string {
  if (scope === "ORGANIZATION") return "Tổ chức";
  if (scope === "PLATFORM") return "Nền tảng";
  return "Phạm vi khác";
}

const AUDIENCE_CHOICES: { value: SvgSubmissionAudience; label: string; help: string }[] = [
  { value: "ORGANIZATION", label: "Chỉ trường mình", help: "Sau khi được duyệt, chỉ giáo viên trong trường nhìn thấy hình." },
  { value: "PUBLIC", label: "Công khai cho mọi trường", help: "Sau khi được duyệt, mọi trường đều nhìn thấy và trình chiếu được hình này." },
];

function audienceLabel(asset: SvgCatalogAssetResponseV1): string {
  if (asset.visibility_scope === "PLATFORM") return "Mọi trường";
  if (asset.audience === "PUBLIC") return asset.review_state === "APPROVED" ? "Công khai cho mọi trường" : "Xin công khai cho mọi trường";
  return "Chỉ trường mình";
}

const READINESS_REASON_COPY: Record<string, string> = {
  PATH_COUNT_BELOW_MIN: "Hình vẽ chưa có đủ nét độc lập để biên soạn hướng dẫn.",
  EDUCATOR_REVIEW_REQUIRED: "Hình vẽ đang chờ được duyệt.",
  CURATOR_GROUPING_NOT_ENABLED: "Quyền nhóm nét sẽ được bật khi hình được duyệt.",
};

function readinessReasonCopy(reasons: string[]): string {
  const knownLabels = reasons
    .filter((reason) => Object.hasOwn(READINESS_REASON_COPY, reason))
    .map((reason) => READINESS_REASON_COPY[reason]);
  if (reasons.some((reason) => !Object.hasOwn(READINESS_REASON_COPY, reason))) {
    knownLabels.push("Một số điều kiện để biên soạn hướng dẫn chưa được đáp ứng.");
  }
  return [...new Set(knownLabels)].join(" · ");
}

export function TeacherSvgCatalogPage() {
  const [tab] = useState<"shapes" | "guide">(() => (new URLSearchParams(window.location.search).get("tab") === "shapes" ? "shapes" : "guide"));
  const organizationId = configuredOrganizationId();
  const [assets, setAssets] = useState<SvgCatalogAssetResponseV1[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [searchText, setSearchText] = useState("");
  const [query, setQuery] = useState("");
  const [reviewFilter, setReviewFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState<SvgVisibilityScope | "">("");
  const [audience, setAudience] = useState<SvgSubmissionAudience>("ORGANIZATION");
  const listRequest = useRef(0);
  const [selectedAssetId, setSelectedAssetId] = useState<string | null>(null);
  const [detail, setDetail] = useState<SvgCatalogAssetResponseV1 | null>(null);
  const [detailError, setDetailError] = useState<UiError | null>(null);
  const [detailVersion, setDetailVersion] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<{ assetId: string; message: string } | null>(null);
  const [revisions, setRevisions] = useState<SvgGuideRevisionReceiptV1[]>([]);
  const [revisionsAssetId, setRevisionsAssetId] = useState<string | null>(null);
  const [loadingAssets, setLoadingAssets] = useState(true);
  const [loadingGuides, setLoadingGuides] = useState(false);
  const [assetError, setAssetError] = useState<UiError | null>(null);
  const [guideError, setGuideError] = useState<UiError | null>(null);
  const [playingRevisionId, setPlayingRevisionId] = useState<string | null>(null);

  const listedAsset = useMemo(
    () => assets.find((asset) => asset.catalog_entry_id === selectedAssetId) ?? null,
    [assets, selectedAssetId],
  );
  const selectedDetail = detail?.catalog_entry_id === selectedAssetId ? detail : null;
  // The detail read carries the drawing and is at least as fresh as the list row.
  const selectedAsset = selectedDetail ?? listedAsset;
  const currentRevisions = revisionsAssetId === selectedAssetId ? revisions : [];
  const playingRevision = currentRevisions.find((revision) => revision.guide_revision_id === playingRevisionId && revision.review_state === "APPROVED") ?? null;

  const refreshAssets = useCallback(async (showLoading = false) => {
    if (showLoading) setLoadingAssets(true);
    setAssetError(null);
    const request = ++listRequest.current;
    try {
      const result = await listSvgCatalogAssets(organizationId, {
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
        ...(query ? { query } : {}),
        ...(reviewFilter ? { reviewState: reviewFilter } : {}),
        ...(sourceFilter ? { source: sourceFilter } : {}),
      });
      // A slower answer for an earlier search must not replace the current one.
      if (request !== listRequest.current) return;
      setAssets(result.items);
      setTotal(result.total);
    } catch (cause) {
      if (request !== listRequest.current) return;
      setAssetError(safeError(cause));
      setAssets([]);
      setTotal(0);
    } finally {
      if (request === listRequest.current) setLoadingAssets(false);
    }
  }, [organizationId, page, query, reviewFilter, sourceFilter]);

  const loadAsset = useCallback((assetId: string) => getSvgCatalogAsset(organizationId, assetId), [organizationId]);

  const refreshGuides = useCallback(async (assetId: string, showLoading = false, signal?: AbortSignal) => {
    if (!assetId) {
      setRevisions([]);
      setRevisionsAssetId(null);
      return;
    }
    if (showLoading) setLoadingGuides(true);
    setGuideError(null);
    try {
      const result = await listSvgGuideRevisions(organizationId, assetId, { limit: 50, signal });
      setRevisions(result.items);
      setRevisionsAssetId(assetId);
    } catch (cause) {
      if (signal?.aborted) return;
      setGuideError(safeError(cause));
      setRevisions([]);
      setRevisionsAssetId(null);
    } finally {
      if (showLoading && !signal?.aborted) setLoadingGuides(false);
    }
  }, [organizationId]);

  useEffect(() => {
    void refreshAssets(true);
  }, [refreshAssets]);

  function openAsset(assetId: string | null) {
    setPlayingRevisionId(null);
    setAudience("ORGANIZATION");
    setDetailError(null);
    setSubmitError(null);
    setSelectedAssetId(assetId);
  }

  function backToList() {
    openAsset(null);
    setDetail(null);
    void refreshAssets(true);
  }

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(0);
    setQuery(searchText.trim());
  }

  useEffect(() => {
    if (!selectedAssetId) return undefined;
    let active = true;
    setDetailError(null);
    getSvgCatalogAsset(organizationId, selectedAssetId)
      .then((value) => { if (active) setDetail(value); })
      .catch((cause) => { if (active) setDetailError(safeError(cause)); });
    return () => { active = false; };
  }, [organizationId, selectedAssetId, detailVersion]);

  function applyAsset(value: SvgCatalogAssetResponseV1) {
    setDetail(value);
    setAssets((current) => current.map((asset) => asset.catalog_entry_id === value.catalog_entry_id ? { ...value, document: null } : asset));
  }

  useEffect(() => {
    if (!selectedAssetId) {
      setRevisions([]);
      setRevisionsAssetId(null);
      setGuideError(null);
      setLoadingGuides(false);
      return;
    }
    const controller = new AbortController();
    void refreshGuides(selectedAssetId, true, controller.signal);
    return () => controller.abort();
  }, [refreshGuides, selectedAssetId]);

  async function handleCreateAsset(body: SvgCatalogAssetCreateRequestV1) {
    const created = await createSvgCatalogAsset(organizationId, body);
    setAssets((current) => [created, ...current.filter((asset) => asset.catalog_entry_id !== created.catalog_entry_id)]);
    setTotal((current) => current + 1);
    setDetail(created);
    setRevisions([]);
    setRevisionsAssetId(null);
    openAsset(created.catalog_entry_id);
  }

  async function handleCreateGuide(body: CreateSvgGuideRevisionRequestV1): Promise<SvgGuideRevisionReceiptV1> {
    if (!selectedAsset) throw new Error("Chưa chọn SVG để biên soạn hướng dẫn.");
    return createSvgGuideRevision(organizationId, selectedAsset.catalog_entry_id, body);
  }

  async function handleGuideCreated(receipt: SvgGuideRevisionReceiptV1) {
    setRevisions((current) => [receipt, ...current.filter((item) => item.guide_revision_id !== receipt.guide_revision_id)]);
    setRevisionsAssetId(selectedAsset?.catalog_entry_id ?? null);
    // A new revision changes the review state of the drawing.
    setDetailVersion((value) => value + 1);
    await refreshAssets();
  }

  async function handleSubmit(asset: SvgCatalogAssetResponseV1) {
    if (submitting) return;
    setSubmitting(true);
    setSubmitError(null);
    try {
      applyAsset(await submitSvgCatalogAsset(organizationId, asset.catalog_entry_id, {
        contract: "SvgSubmissionRequestV1",
        source_sha256: asset.source_sha256,
        guide_sha256: asset.latest_guide_sha256 ?? null,
        audience,
      }));
    } catch (cause) {
      setSubmitError({ assetId: asset.catalog_entry_id, message: safeError(cause).message });
      setDetailVersion((value) => value + 1);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="s2l-page teacher-workspace">
      <PageHeading
        eyebrow="Giáo viên · Học liệu"
        title="Danh mục hình vẽ"
        description="Hướng dẫn vẽ từng bước dùng trong giáo án và ở ứng dụng của phụ huynh."
      />
      {/* The hand-made SVG drawings are replaced by the drawing guides; only a link with ?tab=shapes reaches the old list. */}
      {!selectedAssetId && tab === "guide" ? <GuideStudio role="teacher" /> : <>

      {selectedAssetId && <p style={{ margin: 0 }}><StatusBadge tone="neutral">Bản nháp AI chưa khả dụng.</StatusBadge></p>}
      {!selectedAssetId && (
        <>


          {loadingAssets && <Alert>Đang tải danh mục hình vẽ…</Alert>}
          {assetError && (
            <Alert tone="danger"><div className="cozy-form-stack">
              <strong>{assetError.status === 503 ? "Dịch vụ đang tạm thời chưa sẵn sàng." : "Chưa thể tải danh mục hình vẽ."}</strong>
              <span>{assetError.message}</span>
              <div><Button type="button" variant="secondary" size="sm" onClick={() => void refreshAssets(true)}>Thử lại</Button></div>
            </div></Alert>
          )}

          <SvgAssetList
            headingBadge={<StatusBadge tone="neutral">Bản nháp AI chưa khả dụng.</StatusBadge>}
            toolbar={
          <form role="search" onSubmit={search} className="teacher-toolbar teacher-svg-toolbar">
            <label className="teacher-search">
              <Search size={17} aria-hidden="true" />
              <input className="cozy-input" type="search" aria-label="Tìm theo tiêu đề hoặc mã chủ đề" placeholder="Tìm theo tiêu đề hoặc mã chủ đề" maxLength={120} value={searchText} onChange={(event) => setSearchText(event.currentTarget.value)} />
            </label>
            <div className="teacher-svg-filter">
              <Select aria-label="Lọc theo trạng thái duyệt" value={reviewFilter} onChange={(event) => { setPage(0); setReviewFilter(event.target.value); }}>
                <option value="">Mọi trạng thái duyệt</option>
                <option value="NOT_SUBMITTED">Chưa gửi duyệt</option>
                <option value="PENDING_REVIEW">Chờ duyệt</option>
                <option value="APPROVED">Đã duyệt</option>
                <option value="REJECTED">Bị từ chối</option>
              </Select>
            </div>
            <div className="teacher-svg-filter">
              <Select aria-label="Lọc theo nguồn" value={sourceFilter} onChange={(event) => { setPage(0); setSourceFilter(event.target.value as SvgVisibilityScope | ""); }}>
                <option value="">Mọi nguồn</option>
                <option value="PLATFORM">Sketch2Life</option>
                <option value="ORGANIZATION">Trường học</option>
              </Select>
            </div>
            <Button type="submit" variant="primary">Tìm kiếm</Button>
          </form>
            }
            assets={assets}
            loading={loadingAssets}
            filtered={Boolean(query || reviewFilter || sourceFilter)}
            onSelect={(asset) => openAsset(asset.catalog_entry_id)}
            onCreate={handleCreateAsset}
            loadAsset={loadAsset}
            pagination={total > PAGE_SIZE ? (
              <nav aria-label="Phân trang SVG" style={{ display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
                <Button type="button" variant="secondary" size="sm" disabled={page === 0 || loadingAssets} onClick={() => setPage(page - 1)}>Trang trước</Button>
                <span>Trang {page + 1}/{Math.ceil(total / PAGE_SIZE)} · {total} hình</span>
                <Button type="button" variant="secondary" size="sm" disabled={(page + 1) * PAGE_SIZE >= total || loadingAssets} onClick={() => setPage(page + 1)}>Trang sau</Button>
              </nav>
            ) : null}
          />
        </>
      )}

      {selectedAssetId && (
        <section aria-label="Chi tiết hình vẽ SVG" style={{ display: "grid", gap: 18, minWidth: 0 }}>
          <div><Button type="button" variant="secondary" size="sm" onClick={backToList}>Quay lại danh sách</Button></div>
          {!selectedAsset && !detailError && <Alert>Đang tải hình vẽ…</Alert>}
          {!selectedAsset && detailError && (
            <Alert tone="danger"><div className="cozy-form-stack">
              <strong>Chưa thể tải hình vẽ.</strong>
              <span>{detailError.message}</span>
              <div><Button type="button" variant="secondary" size="sm" onClick={() => setDetailVersion((value) => value + 1)}>Thử lại</Button></div>
            </div></Alert>
          )}

          {selectedAsset && (() => {
            const assetReview = teacherStatusMeta(selectedAsset.review_state);
            const assetReadiness = svgReadinessMeta(selectedAsset);
            const ownDrawing = selectedAsset.owned_by_viewer === true;
            return (
              <>
                <article className="teacher-panel">
                  <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 12, alignItems: "start" }}>
                    <div>
                      <h2 id="svg-asset-detail-heading" style={{ margin: 0, fontSize: 24 }}>{selectedAsset.title_vi}</h2>
                    </div>
                    <StatusBadge tone={assetReview.tone}>{assetReview.label}</StatusBadge>
                  </div>
                  <p style={{ margin: 0, color: "var(--s2l-ui-ink-soft)", lineHeight: 1.55 }}>{selectedAsset.alt_text_vi}</p>
                  <div className="teacher-svg-meta-layout">
                  <dl className="tp-profile-list">
                    <div><dt>Chủ đề</dt><dd>{selectedAsset.topic_key}</dd></div>
                    <div><dt>Đơn vị</dt><dd>{selectedAsset.source_label}</dd></div>
                    <div><dt>Mức độ sẵn sàng</dt><dd><StatusBadge tone={assetReadiness.tone}>{assetReadiness.label}</StatusBadge></dd></div>
                    <div><dt>Nguồn</dt><dd><a href={selectedAsset.source_uri} target="_blank" rel="noreferrer">Mở nguồn SVG</a></dd></div>
                    <div><dt>Giấy phép</dt><dd><a href={selectedAsset.license_uri} target="_blank" rel="noreferrer">{selectedAsset.license_id}</a></dd></div>
                    <div><dt>Phạm vi</dt><dd>{scopeLabel(selectedAsset.visibility_scope)}</dd></div>
                    <div><dt>Hiển thị cho</dt><dd>{audienceLabel(selectedAsset)}</dd></div>
                  </dl>
                  {selectedDetail?.document && (
                    <div className="s2l-svg-detail-preview" style={drawingStyle}><SvgDrawing document={selectedDetail.document} label={"Bản xem trước: " + selectedAsset.title_vi} /></div>
                  )}
                  </div>
                  {selectedAsset.readiness_reasons.length > 0 && <p style={{ margin: 0, color: "var(--s2l-ui-ink-soft)" }}>Ghi chú kiểm tra: {readinessReasonCopy(selectedAsset.readiness_reasons)}</p>}
                  {selectedAsset.review_reason && <p style={{ margin: 0 }}>Lý do từ chối: {selectedAsset.review_reason}</p>}
                  {ownDrawing && selectedAsset.review_state === "NOT_SUBMITTED" && (
                    <div style={{ display: "grid", gap: 10, justifyItems: "start" }}>
                      <fieldset style={audienceFieldStyle} disabled={submitting}>
                        <legend style={{ fontWeight: 700 }}>Phạm vi chia sẻ sau khi duyệt</legend>
                        {AUDIENCE_CHOICES.map((choice) => (
                          <label key={choice.value} style={{ display: "flex", gap: 10, alignItems: "center", minHeight: 44 }}>
                            <input type="radio" name="svg-audience" value={choice.value} checked={audience === choice.value} onChange={() => setAudience(choice.value)} />
                            <span>{choice.label}</span>
                          </label>
                        ))}
                        <small role="note">{AUDIENCE_CHOICES.find((choice) => choice.value === audience)?.help}</small>
                      </fieldset>
                      <Button type="button" variant="primary" size="sm" disabled={submitting} onClick={() => void handleSubmit(selectedAsset)}>{submitting ? "Đang gửi…" : "Gửi duyệt"}</Button>
                      <small>Quản trị viên nội dung sẽ duyệt hình, hướng dẫn mới nhất và phạm vi chia sẻ đã chọn.</small>
                    </div>
                  )}
                  {ownDrawing && selectedAsset.review_state === "PENDING_REVIEW" && <p role="status" style={{ margin: 0 }}>Đã gửi, đang chờ quản trị viên nội dung duyệt.</p>}
                  {!ownDrawing && selectedAsset.visibility_scope === "ORGANIZATION" && <p style={{ margin: 0 }}>Hình do giáo viên khác tạo: bạn chỉ xem và trình chiếu.</p>}
                  {submitError?.assetId === selectedAsset.catalog_entry_id && <Alert tone="danger">{submitError.message}</Alert>}
                </article>

                {detailError && (
                  <Alert tone="danger"><div className="cozy-form-stack">
                    <strong>Chưa thể tải hình vẽ.</strong>
                    <span>{detailError.message}</span>
                    <div><Button type="button" variant="secondary" size="sm" onClick={() => setDetailVersion((value) => value + 1)}>Thử lại</Button></div>
                  </div></Alert>
                )}

                {loadingGuides && <Alert>Đang tải các phiên bản hướng dẫn…</Alert>}
                {guideError && (
                  <Alert tone="danger"><div className="cozy-form-stack">
                    <strong>{guideError.status === 503 ? "Dịch vụ hướng dẫn đang tạm thời chưa sẵn sàng." : "Chưa thể tải hướng dẫn."}</strong>
                    <span>{guideError.message}</span>
                    <div><Button type="button" variant="secondary" size="sm" onClick={() => void refreshGuides(selectedAsset.catalog_entry_id, true)}>Thử lại</Button></div>
                  </div></Alert>
                )}

                {!loadingGuides && !guideError && (
                  <section aria-labelledby="svg-revisions-heading" style={{ display: "grid", gap: 12 }}>
                    <div>
                      <h3 id="svg-revisions-heading" style={{ margin: 0, fontSize: 20 }}>Các phiên bản hướng dẫn</h3>
                    </div>
                    {currentRevisions.length === 0 ? (
                      <EmptyState title={ownDrawing ? "Chưa có phiên bản hướng dẫn. Biên soạn hướng dẫn mới bên dưới." : "Chưa có phiên bản hướng dẫn."} />
                    ) : currentRevisions.map((revision) => {
                      const revStatus = teacherStatusMeta(revision.review_state);
                      return (
                        <article key={revision.guide_revision_id} className="teacher-panel">
                          <div className="tp-svg-detail-heading">
                            <div>
                              <strong style={{ fontSize: 17 }}>{revision.guide.title_vi}</strong>
                              <p style={{ margin: "4px 0 0", color: "var(--s2l-ui-ink-soft)" }}>Phiên bản {revision.guide_revision} · {revision.guide.stages.length} bước</p>
                            </div>
                            <StatusBadge tone={revStatus.tone}>{revStatus.label}</StatusBadge>
                          </div>
                          {revision.review_state === "APPROVED" && selectedDetail?.document && (
                            <div><Button type="button" variant="secondary" size="sm" onClick={() => setPlayingRevisionId(revision.guide_revision_id)}>Trình chiếu hướng dẫn</Button></div>
                          )}
                        </article>
                      );
                    })}
                  </section>
                )}

                {ownDrawing && selectedDetail && <SvgGuideAuthoring key={"authoring-" + selectedDetail.catalog_entry_id} asset={selectedDetail} onCreate={handleCreateGuide} onCreated={handleGuideCreated} />}
              </>
            );
          })()}
        </section>
      )}

      {playingRevision && selectedDetail?.document && (
        <SvgGuidePlayer
          key={playingRevision.guide_revision_id}
          guide={playingRevision.guide}
          document={selectedDetail.document}
          onClose={() => setPlayingRevisionId(null)}
          onSkip={() => setPlayingRevisionId(null)}
        />
      )}
      </>}
    </div>
  );
}

const audienceFieldStyle = { display: "grid", gap: 4, margin: 0, padding: 14, border: "1px solid var(--s2l-ui-rule)", borderRadius: 14, minWidth: 0 };

const drawingStyle = {
  display: "grid",
  placeItems: "center",
  height: 220,
  padding: 12,
  border: "1px solid #e6dcc6",
  borderRadius: 14,
  background: "#fffaf0",
  color: "#203228",
  overflow: "hidden",
};
