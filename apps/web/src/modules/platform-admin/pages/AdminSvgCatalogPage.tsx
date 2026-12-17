import { useEffect, useRef, useState } from "react";
import { SvgThumbnail } from "../../../shared/components/SvgDrawing";
import { ConfirmDialog } from "../../../shared/ui";
import { GuideStudio } from "../../../shared/guides/GuideStudio";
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
  listPendingSvgCatalogAssets,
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
  const [tab] = useState<"shapes" | "guide">(() => (new URLSearchParams(window.location.search).get("tab") === "shapes" ? "shapes" : "guide"));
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
      <Heading title="Danh mục hình vẽ" description="Hình vẽ và hướng dẫn vẽ từng bước.">
        {view.name === "list" && tab === "shapes" && (
          <>
            <Button primary onClick={() => { setCreateOpened(true); setView({ name: "create" }); }}>Tạo hình mới</Button>
            <Button disabled={sampleImport.busy} onClick={() => setConfirmImport(true)}>{sampleImport.busy ? "Đang nạp…" : "Nạp hình mẫu"}</Button>
          </>
        )}
      </Heading>

      {/* The hand-made SVG drawings are replaced by the drawing guides; only a link with ?tab=shapes reaches the old list. */}

      {tab === "guide" && view.name === "list" ? <GuideStudio role="admin" /> : <>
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

      </>}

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
  const working = bulk.busy || bulk.collecting;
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
          disabled={item.review_state !== "PENDING_REVIEW" || working}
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
            <Button disabled={pending.length === 0 || working} onClick={() => select(pending.map((item) => item.catalog_entry_id))}>Chọn mục chờ duyệt trên trang</Button>
            <Button primary disabled={selected.length === 0 || working} onClick={() => bulk.ask(selected)}>{bulk.busy ? "Đang duyệt…" : `Duyệt ${selected.length} mục đã chọn`}</Button>
            <Button disabled={working} onClick={() => void bulk.askAll(filters.source)}>{bulk.collecting ? "Đang tìm mục chờ duyệt…" : "Duyệt tất cả mục chờ duyệt"}</Button>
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
        title={bulk.mode === "all" ? `Duyệt tất cả ${bulk.pending.length} mục chờ duyệt?` : `Duyệt ${bulk.pending.length} mục SVG?`}
        description={`${bulk.mode === "all" ? `Các mục được gửi lần lượt theo từng đợt ${SVG_BULK_APPROVAL_LIMIT} mục. ` : ""}Mỗi mục được duyệt cùng hướng dẫn mới nhất và quyền nhóm nét. Hình dùng toàn nền tảng sẽ hiển thị cho phụ huynh. Số hình của trường sẽ công khai cho mọi trường: ${publicCount}.`}
        confirmLabel={bulk.mode === "all" ? "Duyệt tất cả" : "Duyệt các mục này"}
        onConfirm={bulk.confirm}
      />
    </section>
  );
}

type BulkProgress = { done: number; total: number };

type BulkState = {
  busy: boolean;
  collecting: boolean;
  error: string;
  notice: string;
  progress: BulkProgress | null;
  receipt: SvgBulkApprovalReceiptV1 | null;
  titles: Record<string, string>;
};

type BulkMode = "selected" | "all";

const idleBulk: BulkState = { busy: false, collecting: false, error: "", notice: "", progress: null, receipt: null, titles: {} };

function bulkItem(item: SvgCatalogAssetResponseV1) {
  return { catalog_entry_id: item.catalog_entry_id, source_sha256: item.source_sha256, guide_sha256: item.latest_guide_sha256 ?? null };
}

function sumReceipts(receipts: SvgBulkApprovalReceiptV1[]): SvgBulkApprovalReceiptV1 {
  return {
    contract: "SvgBulkApprovalReceiptV1",
    approved: receipts.reduce((sum, receipt) => sum + receipt.approved, 0),
    failed: receipts.reduce((sum, receipt) => sum + receipt.failed, 0),
    results: receipts.flatMap((receipt) => receipt.results),
  };
}

/** Approves the chosen items in batches of the backend limit, one after another. */
function useBulkApproval(onFinished: () => void) {
  const [state, setState] = useState(idleBulk);
  const [pending, setPending] = useState<SvgCatalogAssetResponseV1[]>([]);
  const [mode, setMode] = useState<BulkMode>("selected");
  const chosen = useRef<SvgCatalogAssetResponseV1[]>([]);
  const locked = useRef(false);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  function ask(items: SvgCatalogAssetResponseV1[], nextMode: BulkMode = "selected") {
    if (locked.current) return;
    chosen.current = items;
    setMode(nextMode);
    setPending(items);
  }

  /** Collects every item that waits for review on all list pages, then asks once for the total. */
  async function askAll(source: SvgVisibilityScope | "") {
    if (locked.current) return;
    locked.current = true;
    setState({ ...idleBulk, collecting: true });
    try {
      const items = await listPendingSvgCatalogAssets({ source });
      if (!mounted.current) return;
      setState(items.length === 0 ? { ...idleBulk, notice: "Không có mục nào chờ duyệt." } : idleBulk);
      locked.current = false;
      if (items.length > 0) ask(items, "all");
    } catch (cause) {
      if (mounted.current) setState({ ...idleBulk, error: cause instanceof Error ? cause.message : adminError(cause) });
    } finally {
      locked.current = false;
    }
  }

  async function confirm() {
    const items = chosen.current;
    if (locked.current || items.length === 0) return;
    locked.current = true;
    setPending([]);
    const titles = Object.fromEntries(items.map((item) => [item.catalog_entry_id, item.title_vi]));
    const total = items.length;
    const receipts: SvgBulkApprovalReceiptV1[] = [];
    let done = 0;
    setState({ ...idleBulk, busy: true, progress: { done, total }, titles });
    try {
      for (let start = 0; start < total; start += SVG_BULK_APPROVAL_LIMIT) {
        const chunk = items.slice(start, start + SVG_BULK_APPROVAL_LIMIT);
        let receipt: SvgBulkApprovalReceiptV1;
        try {
          receipt = await bulkApproveSvgCatalogAssets(chunk.map(bulkItem));
        } catch (cause) {
          if (!mounted.current) return;
          const message = cause instanceof Error ? cause.message : adminError(cause);
          setState({
            ...idleBulk,
            progress: { done, total },
            receipt: receipts.length > 0 ? sumReceipts(receipts) : null,
            titles,
            error: `Đã dừng sau ${done}/${total} mục vì yêu cầu duyệt bị lỗi: ${message}`,
          });
          return;
        }
        if (!mounted.current) return;
        receipts.push(receipt);
        done += chunk.length;
        setState({ ...idleBulk, busy: done < total, progress: { done, total }, receipt: sumReceipts(receipts), titles });
      }
    } finally {
      locked.current = false;
      if (mounted.current) onFinished();
    }
  }

  return {
    ...state,
    pending,
    mode,
    ask,
    askAll,
    cancel: () => setPending([]),
    confirm,
  };
}

function BulkResult({ state }: { state: BulkState }) {
  const failed = state.receipt?.results.filter((result) => result.outcome === "FAILED") ?? [];
  if (!state.busy && !state.receipt && !state.error && !state.notice) return null;
  return (
    <div className="pa-svg-receipt" role="status">
      {state.busy && state.progress && <strong>Đang duyệt {state.progress.done}/{state.progress.total}</strong>}
      {state.progress && <progress aria-label="Tiến độ duyệt" value={state.progress.done} max={Math.max(1, state.progress.total)} />}
      {!state.busy && state.receipt && <strong>Đã duyệt {state.receipt.approved} mục, {state.receipt.failed} mục chưa duyệt được.</strong>}
      {state.notice && <span>{state.notice}</span>}
      <Feedback error={state.error} />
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
