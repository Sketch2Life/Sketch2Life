import { Search } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { configuredOrganizationId } from "../../../../shared/api/backendApi";
import {
  getSvgCatalogAsset,
  listSvgCatalogAssets,
  type SvgCatalogAssetResponseV1,
  type SvgVisibilityScope,
} from "../../../../shared/api/teacherSvgCatalogApi";
import { PageHeading } from "../../../../shared/components/FeatureAvailability";
import { SvgDrawing, SvgThumbnail } from "../../../../shared/components/SvgDrawing";
import { Alert, Button, DataTable, EmptyState, Select, StatusBadge, type DataTableColumn } from "../../../../shared/ui";
import "../styles/manager-svg-catalog.css";

const PAGE_SIZE = 20;
const APPROVED = "APPROVED";

interface UiError {
  status: number;
  message: string;
}

function catalogError(cause: unknown): UiError {
  const record = typeof cause === "object" && cause !== null ? cause as { message?: unknown; status?: unknown } : {};
  const status = typeof record.status === "number" ? record.status : 0;
  if (status === 401) return { status, message: "Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại." };
  if (status === 403) return { status, message: "Tài khoản này chưa được phân công quản lý trường nên không xem được danh mục SVG." };
  if (status === 503) return { status, message: "Dịch vụ tạm thời chưa sẵn sàng. Hãy thử lại sau." };
  if (typeof record.message === "string" && record.message.trim()) return { status, message: record.message };
  return { status, message: "Không thể tải danh mục SVG lúc này. Hãy thử lại." };
}

/** Who sees an approved drawing. */
function audienceLabel(asset: Pick<SvgCatalogAssetResponseV1, "visibility_scope" | "audience">): string {
  if (asset.visibility_scope === "PLATFORM") return "Mọi trường";
  return asset.audience === "PUBLIC" ? "Công khai cho mọi trường" : "Chỉ trường mình";
}

/** A link is shown only for an https address; any other value stays plain text. */
function httpsHref(value: string): string | null {
  try {
    const url = new URL(value.trim());
    return url.protocol === "https:" ? url.href : null;
  } catch {
    return null;
  }
}

/**
 * The approved drawings of the catalog, read-only, for the School Manager (FEAT-116 follow-up 3).
 * The catalog API answers a School Manager with approved drawings only; this page also asks for
 * that state and drops any other row, so a drawing that is not approved is never shown here.
 * Adding a drawing and writing its steps stay with the Teacher, and approving one stays with the
 * content administrator, so the page has no such control.
 */
export function ManagerSvgCatalogPage() {
  const organizationId = configuredOrganizationId();
  const [assets, setAssets] = useState<SvgCatalogAssetResponseV1[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [searchText, setSearchText] = useState("");
  const [query, setQuery] = useState("");
  const [sourceFilter, setSourceFilter] = useState<SvgVisibilityScope | "">("");
  const [loading, setLoading] = useState(true);
  const [listError, setListError] = useState<UiError | null>(null);
  const [listVersion, setListVersion] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<SvgCatalogAssetResponseV1 | null>(null);
  const [detailError, setDetailError] = useState<UiError | null>(null);
  const [detailVersion, setDetailVersion] = useState(0);
  const backButton = useRef<HTMLButtonElement>(null);
  const listHeading = useRef<HTMLHeadingElement>(null);
  const returnToList = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setListError(null);
    listSvgCatalogAssets(organizationId, {
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE,
      reviewState: APPROVED,
      ...(query ? { query } : {}),
      ...(sourceFilter ? { source: sourceFilter } : {}),
      signal: controller.signal,
    })
      .then((result) => {
        if (controller.signal.aborted) return;
        setAssets(result.items.filter((asset) => asset.review_state === APPROVED));
        setTotal(result.total);
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return;
        setListError(catalogError(cause));
        setAssets([]);
        setTotal(0);
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [organizationId, page, query, sourceFilter, listVersion]);

  useEffect(() => {
    if (!selectedId) return undefined;
    let active = true;
    setDetailError(null);
    getSvgCatalogAsset(organizationId, selectedId)
      .then((value) => {
        if (!active) return;
        if (value.review_state !== APPROVED) {
          setDetail(null);
          setDetailError({ status: 404, message: "Hình này hiện chưa được duyệt nên không hiển thị ở đây." });
          return;
        }
        setDetail(value);
      })
      .catch((cause: unknown) => { if (active) setDetailError(catalogError(cause)); });
    return () => { active = false; };
  }, [organizationId, selectedId, detailVersion]);

  // Keyboard focus follows the view: the back button when a drawing opens, the list when it closes.
  useEffect(() => {
    if (selectedId) backButton.current?.focus();
    else if (returnToList.current) {
      returnToList.current = false;
      listHeading.current?.focus();
    }
  }, [selectedId]);

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(0);
    setQuery(searchText.trim());
  }

  function openAsset(assetId: string) {
    setDetail(null);
    setDetailError(null);
    setSelectedId(assetId);
  }

  function backToList() {
    returnToList.current = true;
    setSelectedId(null);
    setDetail(null);
    setDetailError(null);
  }

  const listed = assets.find((asset) => asset.catalog_entry_id === selectedId) ?? null;
  const selectedDetail = detail?.catalog_entry_id === selectedId ? detail : null;
  // The single read carries the drawing; the list row shows the texts while it loads.
  const shown = selectedDetail ?? (detailError ? null : listed);
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const columns: DataTableColumn<SvgCatalogAssetResponseV1>[] = [
    {
      key: "thumbnail",
      header: "Hình",
      render: (asset) => (
        <SvgThumbnail
          cacheKey={`${asset.catalog_entry_id}:${asset.source_sha256}`}
          title={asset.title_vi}
          load={() => getSvgCatalogAsset(organizationId, asset.catalog_entry_id)}
        />
      ),
    },
    {
      key: "title",
      header: "Tiêu đề",
      render: (asset) => <button type="button" className="manager-svg-title" onClick={() => openAsset(asset.catalog_entry_id)}>{asset.title_vi}</button>,
    },
    { key: "topic", header: "Chủ đề", render: (asset) => asset.topic_key },
    { key: "source", header: "Đơn vị", render: (asset) => asset.source_label },
    { key: "audience", header: "Hiển thị cho", render: (asset) => audienceLabel(asset) },
  ];

  const sourceHref = shown ? httpsHref(shown.source_uri) : null;
  const licenseHref = shown ? httpsHref(shown.license_uri) : null;

  return (
    <div className="s2l-page manager-business-page manager-svg-page">
      <PageHeading
        eyebrow="Quản lý trường · Học liệu"
        title="Danh mục SVG"
        description="Xem các hình vẽ đã được duyệt mà giáo viên trong trường dùng cho giáo án."
      />
      <p className="manager-svg-note" role="note">
        Trang này chỉ để xem. Giáo viên thêm hình và soạn các bước vẽ; quản trị viên nội dung duyệt hình. Hình chưa được duyệt không hiển thị ở đây.
      </p>

      {!selectedId && (
        <section className="manager-business-card manager-svg-list" aria-labelledby="manager-svg-list-heading">
          <div className="manager-svg-list-heading">
            <h2 id="manager-svg-list-heading" ref={listHeading} tabIndex={-1}>Hình đã duyệt</h2>
            {!loading && !listError && <span className="manager-svg-count">{total} hình</span>}
          </div>
          <form role="search" className="manager-svg-toolbar" onSubmit={search}>
            <label className="manager-svg-search">
              <Search size={17} aria-hidden="true" />
              <input
                className="cozy-input"
                type="search"
                aria-label="Tìm theo tiêu đề hoặc mã chủ đề"
                placeholder="Tìm theo tiêu đề hoặc mã chủ đề"
                maxLength={120}
                value={searchText}
                onChange={(event) => setSearchText(event.currentTarget.value)}
              />
            </label>
            <div className="manager-svg-filter">
              <Select aria-label="Lọc theo nguồn" value={sourceFilter} onChange={(event) => { setPage(0); setSourceFilter(event.target.value as SvgVisibilityScope | ""); }}>
                <option value="">Mọi nguồn</option>
                <option value="PLATFORM">Sketch2Life</option>
                <option value="ORGANIZATION">Trường học</option>
              </Select>
            </div>
            <Button type="submit" variant="primary">Tìm kiếm</Button>
          </form>

          {listError ? (
            <Alert tone="danger">
              <div className="cozy-form-stack">
                <strong>Chưa thể tải danh mục SVG.</strong>
                <span>{listError.message}</span>
                <div><Button type="button" variant="secondary" size="sm" onClick={() => setListVersion((value) => value + 1)}>Thử lại</Button></div>
              </div>
            </Alert>
          ) : (
            <DataTable
              className="manager-svg-table"
              density="dense"
              caption="Danh sách hình vẽ SVG đã duyệt"
              columns={columns}
              rows={assets}
              getRowKey={(asset) => asset.catalog_entry_id}
              loading={loading}
              emptyState={query || sourceFilter
                ? <EmptyState title="Không có hình phù hợp" description="Thử từ khóa khác hoặc bỏ bớt bộ lọc." />
                : <EmptyState title="Chưa có hình vẽ nào được duyệt" description="Hình sẽ xuất hiện ở đây sau khi quản trị viên nội dung duyệt." />}
            />
          )}

          {!listError && total > PAGE_SIZE && (
            <nav aria-label="Phân trang SVG" className="manager-svg-pagination">
              <Button type="button" variant="secondary" size="sm" disabled={page === 0 || loading} onClick={() => setPage(page - 1)}>Trang trước</Button>
              <span>Trang {page + 1}/{pageCount} · {total} hình</span>
              <Button type="button" variant="secondary" size="sm" disabled={page + 1 >= pageCount || loading} onClick={() => setPage(page + 1)}>Trang sau</Button>
            </nav>
          )}
        </section>
      )}

      {selectedId && (
        <section className="manager-business-card manager-svg-detail" aria-label="Chi tiết hình vẽ SVG">
          <div><Button ref={backButton} type="button" variant="secondary" size="sm" onClick={backToList}>Quay lại danh sách</Button></div>
          {!shown && !detailError && <p role="status" className="manager-svg-loading">Đang tải hình vẽ…</p>}
          {detailError && (
            <Alert tone="danger">
              <div className="cozy-form-stack">
                <strong>Chưa thể tải hình vẽ.</strong>
                <span>{detailError.message}</span>
                <div><Button type="button" variant="secondary" size="sm" onClick={() => setDetailVersion((value) => value + 1)}>Thử lại</Button></div>
              </div>
            </Alert>
          )}
          {shown && (
            <>
              <div className="manager-svg-detail-heading">
                <h2>{shown.title_vi}</h2>
                <StatusBadge tone="success">Đã duyệt</StatusBadge>
              </div>
              <p className="manager-svg-alt">{shown.alt_text_vi}</p>
              <div className="manager-svg-detail-layout">
                <dl className="manager-svg-meta">
                  <div><dt>Chủ đề</dt><dd>{shown.topic_key}</dd></div>
                  <div><dt>Đơn vị</dt><dd>{shown.source_label}</dd></div>
                  <div><dt>Hiển thị cho</dt><dd>{audienceLabel(shown)}</dd></div>
                  <div><dt>Nguồn</dt><dd>{sourceHref ? <a href={sourceHref} target="_blank" rel="noopener noreferrer">Mở nguồn SVG</a> : "Chưa có liên kết hợp lệ"}</dd></div>
                  <div><dt>Giấy phép</dt><dd>{licenseHref ? <a href={licenseHref} target="_blank" rel="noopener noreferrer">{shown.license_id}</a> : shown.license_id}</dd></div>
                </dl>
                <div className="manager-svg-preview s2l-svg-detail-preview">
                  {selectedDetail?.document
                    ? <SvgDrawing document={selectedDetail.document} label={"Bản xem trước: " + shown.title_vi} />
                    : <span role="status">{selectedDetail ? "Không có hình" : "Đang tải hình vẽ…"}</span>}
                </div>
              </div>
            </>
          )}
        </section>
      )}
    </div>
  );
}

export default ManagerSvgCatalogPage;
