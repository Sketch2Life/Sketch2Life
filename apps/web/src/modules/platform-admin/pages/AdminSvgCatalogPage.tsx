import { useEffect, useRef, useState } from "react";
import { SvgThumbnail } from "../../../shared/components/SvgDrawing";
import { ConfirmDialog } from "../../../shared/ui";
import { AdminSelect } from "../components/AdminSelect";
import { svgAudienceLabel, SvgCreatePanel, SvgItemWorkspace, SvgReadinessState, SvgState } from "../components/AdminSvgPanels";
import { Button, CursorPager, Feedback, Heading, LoadBoundary, SearchForm, Table } from "../components/AdminUI";
import { adminError, useAdminQuery } from "../components/adminHooks";
import { ImportRunner } from "../components/ImportRunner";
import { read, type AdminSession } from "../services/adminService";
import {
  bulkApproveSvgCatalogAssets,
  getSvgCatalogAsset,
  importSvgSampleAssets,
  listSvgCatalogAssets,
  SVG_BULK_APPROVAL_LIMIT,
  svgCatalogAdminErrorMessage,
  type SvgBulkApprovalReceiptV1,
  type SvgCatalogAssetResponseV1,
  type SvgReviewStateFilter,
  type SvgSampleImportFailureV1,
  type SvgVisibilityScope,
} from "../services/svgCatalogAdminService";
import "../styles/admin-svg-catalog.css";

/** Matches the page size that the shared cursor pager assumes. */
const PAGE_SIZE = 25;
const IMPORT_BATCH_SIZE = 10;

type Filters = { reviewState: SvgReviewStateFilter | ""; source: SvgVisibilityScope | "" };

type View = { name: "list" } | { name: "create" } | { name: "detail"; catalogEntryId: string };

export function AdminSvgCatalogPage() {
  const [view, setView] = useState<View>({ name: "list" });
  // The create form stays mounted once opened, so going back keeps the typed source and the submit lock.
  const [createOpened, setCreateOpened] = useState(false);
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(0);
  const [filters, setFilters] = useState<Filters>({ reviewState: "", source: "" });
  const session = useAdminQuery(() => read<AdminSession>("/session"), "svg-catalog-session");
  const canReview = session.data?.items.some((grant) => grant.permission === "content_admin" && grant.effective) ?? false;
  const [listVersion, setListVersion] = useState(0);
  const [confirmImport, setConfirmImport] = useState(false);
  const sampleImport = useSampleImport(() => setListVersion((value) => value + 1));

  const showList = () => setView({ name: "list" });
  const showDetail = (catalogEntryId: string) => setView({ name: "detail", catalogEntryId });

  return (
    <div className="pa-page pa-svg-catalog">
      <Heading title="Danh mục SVG" description="Xem hình SVG của Sketch2Life và hình do trường gửi duyệt, tạo mục mới, thêm hướng dẫn nét vẽ và duyệt.">
        {view.name === "list" && (
          <>
            <Button primary onClick={() => { setCreateOpened(true); setView({ name: "create" }); }}>Tạo SVG mới</Button>
            <Button disabled={sampleImport.busy} onClick={() => setConfirmImport(true)}>{sampleImport.busy ? "Đang nạp…" : "Nạp SVG mẫu"}</Button>
          </>
        )}
      </Heading>

      <aside className="pa-panel pa-padded pa-svg-catalog-note">
        <strong>Phạm vi quản trị</strong>
        <p>Quản trị viên có quyền duyệt nội dung duyệt một lần cho mỗi mục và không tự duyệt mục của mình. Hình của trường chỉ dùng trong trường đó, trừ khi trường xin công khai và được duyệt. Nạp SVG mẫu không tự duyệt nội dung.</p>
      </aside>

      <SampleImportStatus state={sampleImport} />

      {view.name === "list" && (
        <SvgCatalogList
          key={listVersion}
          query={query}
          page={page}
          filters={filters}
          canReview={canReview}
          onFilters={(value) => { setFilters(value); setPage(0); }}
          onSearch={(value) => { setQuery(value); setPage(0); setListVersion((version) => version + 1); }}
          onPage={setPage}
          onOpen={showDetail}
        />
      )}
      {createOpened && (
        <div hidden={view.name !== "create"}>
          <SvgCreatePanel onBack={showList} onOpen={showDetail} />
        </div>
      )}
      {view.name === "detail" && <SvgCatalogDetail key={view.catalogEntryId} catalogEntryId={view.catalogEntryId} canReview={canReview} onBack={showList} />}

      <ConfirmDialog
        open={confirmImport}
        onOpenChange={setConfirmImport}
        title="Nạp SVG mẫu?"
        description="Các bản vẽ mẫu của dự án chưa có trong danh mục sẽ được lưu vào cơ sở dữ liệu và kho tệp. Các mục mới vẫn cần được duyệt."
        confirmLabel="Bắt đầu nạp"
        onConfirm={sampleImport.start}
      />
    </div>
  );
}

function SvgCatalogList({ query, page, filters, canReview, onFilters, onSearch, onPage, onOpen }: {
  query: string;
  page: number;
  filters: Filters;
  canReview: boolean;
  onFilters: (value: Filters) => void;
  onSearch: (value: string) => void;
  onPage: (page: number) => void;
  onOpen: (catalogEntryId: string) => void;
}) {
  const identity = `svg-catalog:${page}:${filters.reviewState}:${filters.source}:${query}`;
  const list = useAdminQuery(
    () => listSvgCatalogAssets({ limit: PAGE_SIZE, offset: page * PAGE_SIZE, query, ...filters }),
    identity,
  );
  const items = list.data?.items ?? [];
  const total = list.data?.total ?? 0;
  const bulk = useBulkApproval(list.reload);
  const [selection, setSelection] = useState<{ identity: string; ids: string[] }>({ identity, ids: [] });
  const pending = items.filter((item) => item.review_state === "PENDING_REVIEW").slice(0, SVG_BULK_APPROVAL_LIMIT);
  // Only items that are still waiting on the visible page can stay selected.
  const selected = pending.filter((item) => selection.identity === identity && selection.ids.includes(item.catalog_entry_id));
  const select = (ids: string[]) => setSelection({ identity, ids });
  const toggle = (id: string, checked: boolean) => {
    const ids = selected.map((item) => item.catalog_entry_id).filter((value) => value !== id);
    select(checked ? [...ids, id] : ids);
  };

  const columns = [
    ...(canReview ? [{
      title: "Chọn",
      render: (item: SvgCatalogAssetResponseV1) => (
        <input
          type="checkbox"
          className="pa-svg-select"
          aria-label={`Chọn ${item.title_vi}`}
          disabled={item.review_state !== "PENDING_REVIEW" || bulk.busy}
          checked={selected.some((value) => value.catalog_entry_id === item.catalog_entry_id)}
          onChange={(event) => toggle(item.catalog_entry_id, event.target.checked)}
        />
      ),
    }] : []),
    { title: "Hình", render: (item: SvgCatalogAssetResponseV1) => <SvgThumbnail cacheKey={`${item.catalog_entry_id}:${item.source_sha256}`} title={item.title_vi} load={() => getSvgCatalogAsset(item.catalog_entry_id)} /> },
    { title: "Tiêu đề", render: (item: SvgCatalogAssetResponseV1) => <button type="button" className="pa-svg-link" onClick={() => onOpen(item.catalog_entry_id)}>{item.title_vi}</button> },
    { title: "Chủ đề", render: (item: SvgCatalogAssetResponseV1) => <code>{item.topic_key}</code> },
    { title: "Nguồn", render: (item: SvgCatalogAssetResponseV1) => item.source_label },
    { title: "Phạm vi chia sẻ", render: (item: SvgCatalogAssetResponseV1) => svgAudienceLabel(item) },
    { title: "Khả năng hướng dẫn", render: (item: SvgCatalogAssetResponseV1) => <SvgReadinessState asset={item} /> },
    { title: "Trạng thái duyệt", render: (item: SvgCatalogAssetResponseV1) => <SvgState value={item.review_state} /> },
  ];
  const filtered = Boolean(query || filters.reviewState || filters.source);
  const publicCount = bulk.pending.filter((item) => item.visibility_scope === "ORGANIZATION" && item.audience === "PUBLIC").length;

  return (
    <section className="pa-panel pa-padded pa-svg-list" aria-label="Danh sách mục SVG">
      <SearchForm placeholder="Tìm theo tiêu đề hoặc mã chủ đề" initialValue={query} onSearch={onSearch} />
      <div className="pa-svg-filters">
        <label>Trạng thái duyệt
          <AdminSelect aria-label="Lọc theo trạng thái duyệt" value={filters.reviewState} onChange={(event) => onFilters({ ...filters, reviewState: event.target.value as Filters["reviewState"] })}>
            <option value="">Tất cả trạng thái</option>
            <option value="PENDING_REVIEW">Chờ duyệt</option>
            <option value="APPROVED">Đã duyệt</option>
            <option value="REJECTED">Đã từ chối</option>
          </AdminSelect>
        </label>
        <label>Nguồn
          <AdminSelect aria-label="Lọc theo nguồn" value={filters.source} onChange={(event) => onFilters({ ...filters, source: event.target.value as Filters["source"] })}>
            <option value="">Tất cả nguồn</option>
            <option value="PLATFORM">Sketch2Life</option>
            <option value="ORGANIZATION">Trường học</option>
          </AdminSelect>
        </label>
      </div>
      <LoadBoundary loading={list.loading} error={list.error} reload={list.reload}>
        <p className="pa-muted m-0">Tổng số: {total} mục</p>
        {canReview && (
          <div className="pa-svg-actions">
            <Button disabled={pending.length === 0 || bulk.busy} onClick={() => select(pending.map((item) => item.catalog_entry_id))}>Chọn mục chờ duyệt trên trang</Button>
            <Button primary disabled={selected.length === 0 || bulk.busy} onClick={() => bulk.ask(selected)}>{bulk.busy ? "Đang duyệt…" : `Duyệt ${selected.length} mục đã chọn`}</Button>
          </div>
        )}
        <Table<SvgCatalogAssetResponseV1>
          caption="Danh mục SVG"
          items={items}
          rowKey={(item) => item.catalog_entry_id}
          emptyText={filtered ? "Không tìm thấy mục SVG phù hợp" : "Chưa có mục SVG"}
          emptyDetail={filtered ? "Thử từ khóa hoặc bộ lọc khác." : "Chọn \"Tạo SVG mới\" hoặc \"Nạp SVG mẫu\" để thêm mục."}
          columns={columns}
        />
        <CursorPager
          page={page}
          count={items.length}
          total={total}
          nextCursor={page * PAGE_SIZE + items.length < total ? String(page + 1) : null}
          onNext={() => onPage(page + 1)}
          onPrevious={() => onPage(Math.max(0, page - 1))}
        />
      </LoadBoundary>
      <BulkResult state={bulk} />
      <ConfirmDialog
        open={bulk.pending.length > 0}
        onOpenChange={(open) => { if (!open) bulk.cancel(); }}
        title={`Duyệt ${bulk.pending.length} mục SVG?`}
        description={`Mỗi mục được duyệt cùng hướng dẫn mới nhất và quyền nhóm nét. Hình dùng toàn nền tảng sẽ hiển thị cho phụ huynh. Số hình của trường sẽ công khai cho mọi trường: ${publicCount}.`}
        confirmLabel="Duyệt các mục này"
        onConfirm={bulk.confirm}
      />
    </section>
  );
}

type BulkState = {
  busy: boolean;
  error: string;
  receipt: SvgBulkApprovalReceiptV1 | null;
  titles: Record<string, string>;
};

const idleBulk: BulkState = { busy: false, error: "", receipt: null, titles: {} };

function useBulkApproval(onFinished: () => void) {
  const [state, setState] = useState(idleBulk);
  const [pending, setPending] = useState<SvgCatalogAssetResponseV1[]>([]);
  const chosen = useRef<SvgCatalogAssetResponseV1[]>([]);
  const locked = useRef(false);

  async function confirm() {
    const items = chosen.current;
    if (locked.current || items.length === 0) return;
    locked.current = true;
    setPending([]);
    const titles = Object.fromEntries(items.map((item) => [item.catalog_entry_id, item.title_vi]));
    setState({ ...idleBulk, busy: true });
    try {
      const receipt = await bulkApproveSvgCatalogAssets(items.map((item) => ({
        catalog_entry_id: item.catalog_entry_id,
        source_sha256: item.source_sha256,
        guide_sha256: item.latest_guide_sha256 ?? null,
      })));
      setState({ busy: false, error: "", receipt, titles });
    } catch (cause) {
      setState({ ...idleBulk, error: cause instanceof Error ? cause.message : adminError(cause) });
    } finally {
      locked.current = false;
      onFinished();
    }
  }

  return {
    ...state,
    pending,
    ask: (items: SvgCatalogAssetResponseV1[]) => { chosen.current = items; setPending(items); },
    cancel: () => setPending([]),
    confirm,
  };
}

function BulkResult({ state }: { state: BulkState }) {
  if (state.error) return <Feedback error={state.error} />;
  if (!state.receipt) return null;
  const failed = state.receipt.results.filter((result) => result.outcome === "FAILED");
  return (
    <div className="pa-svg-receipt" role="status">
      <strong>Đã duyệt {state.receipt.approved} mục, {state.receipt.failed} mục chưa duyệt được.</strong>
      {failed.length > 0 && (
        <ul className="pa-svg-failures">
          {failed.map((result) => <li key={result.catalog_entry_id}>{state.titles[result.catalog_entry_id] ?? result.catalog_entry_id}: {svgCatalogAdminErrorMessage({ code: result.code })}</li>)}
        </ul>
      )}
    </div>
  );
}

function SvgCatalogDetail({ catalogEntryId, canReview, onBack }: { catalogEntryId: string; canReview: boolean; onBack: () => void }) {
  const [asset, setAsset] = useState<SvgCatalogAssetResponseV1 | null>(null);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);
  useEffect(() => {
    let active = true;
    getSvgCatalogAsset(catalogEntryId)
      .then((value) => { if (active) { setAsset(value); setError(""); } })
      .catch((cause) => { if (active) setError(adminError(cause)); });
    return () => { active = false; };
  }, [catalogEntryId, version]);
  const reload = () => { setError(""); setVersion((value) => value + 1); };

  // A reload after a decision keeps the current item on screen, so its receipt stays visible.
  if (asset) {
    return (
      <>
        <Feedback error={error} />
        <SvgItemWorkspace asset={asset} canReview={canReview} onBack={onBack} onChanged={reload} />
      </>
    );
  }
  return (
    <>
      <div><Button onClick={onBack}>Quay lại danh sách</Button></div>
      <LoadBoundary loading={!error} error={error} reload={reload}>{null}</LoadBoundary>
    </>
  );
}

type SampleImportState = {
  busy: boolean;
  progress: { done: number; total: number } | null;
  failures: SvgSampleImportFailureV1[];
  error: string;
  notice: string;
};

const idleImport: SampleImportState = { busy: false, progress: null, failures: [], error: "", notice: "" };

/** Imports bounded batches until nothing is left or a batch adds nothing. */
function useSampleImport(onFinished: () => void) {
  const [state, setState] = useState(idleImport);
  const locked = useRef(false);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  async function start() {
    if (locked.current) return;
    locked.current = true;
    setState({ ...idleImport, busy: true });
    const failures = new Map<string, SvgSampleImportFailureV1>();
    try {
      let remaining = Number.POSITIVE_INFINITY;
      let finished = false;
      while (!finished && mounted.current) {
        const receipt = await importSvgSampleAssets(IMPORT_BATCH_SIZE);
        if (!mounted.current) return;
        receipt.failures.forEach((failure) => failures.set(failure.file_name, failure));
        finished = receipt.remaining === 0 || receipt.imported === 0 || receipt.remaining >= remaining;
        remaining = receipt.remaining;
        setState({
          busy: !finished,
          progress: { done: receipt.already_present + receipt.imported, total: receipt.total_recipes },
          failures: [...failures.values()],
          error: "",
          notice: !finished ? "" : remaining === 0 ? "Đã nạp đủ SVG mẫu." : `Đã dừng, còn ${remaining} bản vẽ mẫu chưa nạp được.`,
        });
      }
    } catch (cause) {
      if (mounted.current) {
        setState((current) => ({ ...current, busy: false, error: cause instanceof Error ? cause.message : adminError(cause) }));
      }
    } finally {
      locked.current = false;
      if (mounted.current) onFinished();
    }
  }

  return { ...state, start };
}

function SampleImportStatus({ state }: { state: SampleImportState }) {
  if (!state.busy && !state.progress && !state.error) return null;
  const headline = state.progress ? `Đã nạp ${state.progress.done}/${state.progress.total}` : state.busy ? "Đang nạp SVG mẫu…" : "Chưa nạp được SVG mẫu.";
  return (
    <section className="pa-panel pa-padded pa-svg-import" aria-label="Tiến độ nạp SVG mẫu">
      <div role="status">
        <strong>{headline}</strong>
        {state.busy && state.progress && <span> · đang nạp tiếp…</span>}
        {state.notice && <span> · {state.notice}</span>}
      </div>
      {state.busy && <ImportRunner done={state.progress?.done ?? 0} total={state.progress?.total ?? 1} />}
      {state.progress && <progress aria-label="Tiến độ nạp" value={state.progress.done} max={Math.max(1, state.progress.total)} />}
      <Feedback error={state.error} />
      {state.failures.length > 0 && (
        <details open>
          <summary>{state.failures.length} bản vẽ mẫu bị lỗi</summary>
          <ul className="pa-svg-failures">
            {state.failures.map((failure) => <li key={failure.file_name}><code>{failure.file_name}</code>: {failure.code}</li>)}
          </ul>
        </details>
      )}
    </section>
  );
}
