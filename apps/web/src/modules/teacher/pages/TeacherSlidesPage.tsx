import "../canvas/editor-chrome.css";
import { Suspense, lazy, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Image as ImageIcon, Pencil, RefreshCw, Sparkles, Upload, X } from "lucide-react";
import { OccurrencePicker } from "../components/OccurrencePicker";
import { PageHeading } from "../../../shared/components/FeatureAvailability";
import { Alert, Button, FormField, Select, StatusBadge, formatDateDdMmYyyy } from "../../../shared/ui";
import { FormActionBar } from "../components/FormActionBar";
import { SlidePresenter } from "../components/SlidePresenter";
import { TeacherBackLink } from "../components/TeacherBackLink";
import { teacherStatusMeta } from "../services/teacherStatus";
import { dismissSvgDraftRequest, expireSvgDraftCooldown, startSvgDraftRequest, useSvgDraftCooldownUntil, useSvgDraftRequest } from "../services/svgDraftRequests";
import { clearAiTaskStatusIfCurrent, scheduleAiTaskStatusSeen, svgTaskStatusKey, useAiTaskMark, type AiTaskKey } from "../services/aiTaskStatus";
import { SlideBlocksView } from "../../../shared/slides/SlideBlocksView";
import { MAX_SLIDES, duplicateSlideContent } from "../canvas/slideDeckModel";
import { isEmptyFree, useGuideDrawing } from "../canvas/useGuideDrawing";
import { useAutoDismiss } from "../canvas/useAutoDismiss";
import { findGuideSets, guideCandidates, placeGuide, setKey, setToReplace, type BuiltSets, type BuiltSlide } from "../canvas/guideSet";
import type { ImageIntake } from "../canvas/useImageIntake";
import { shortcutId } from "../canvas/shortcutMap";
import { AddPanel } from "../canvas/AddPanel";
import { useStageDropTarget } from "../canvas/useStageDropTarget";
import { PANEL_TAB_KEY, readPanelTab, type LibraryItem, type PanelTabId, type SlideCard } from "../canvas/panel/panelItems";
import { blocksToCanvas, canConvert } from "../canvas/blocksToCanvas";
import { EditorShell, StatusPortal } from "../canvas/EditorShell";
import { Filmstrip } from "../canvas/Filmstrip";
import { LESSON_DECKS } from "../canvas/canvasDecks";
import { deckSlideName, freshCanvas } from "../canvas/deckInsert";
import { hasClipboard } from "../canvas/canvasEditorMemory";
import { clearCanvasImageCache } from "../canvas/useCanvasImage";
import { fontsOf } from "../canvas/canvasFonts";
import { MAX_ELEMENTS, PASTE_NEEDS_FREE_NOTICE, canvasOf, isCanvasBlock, normalizeBlocks, normalizeSlide, type CanvasBlock, type CanvasImage, type CanvasVideo, coloursOf } from "../canvas/canvasTypes";
import type { DeckPick } from "../canvas/DeckDialog";
import type { LessonPick } from "../canvas/LessonLibrary";
import { CLIPBOARD_MESSAGES, copySlides, readSlides } from "../canvas/slideClipboard";
import { SlideCanvasEditor, type SlideCanvasPatch } from "../components/SlideCanvasEditor";
import { useSlideHistory } from "../components/useSlideHistory";
import { cleanBlocks, isSlideLayout, type SlideBlock, type SlideLayout } from "../../../shared/slides/slideBlocks";
import type { TemplateChoice } from "../canvas/templateChoice";
import { DECK_TOO_LARGE, deckTooLarge as isDeckTooLarge, isDeckTooLargeError, isDraftSlide } from "./slideDraft";
import { BackendApiError, configuredOrganizationId, createIdempotencyKey } from "../../../shared/api/backendApi";
import { teacherOccurrenceApi, type Occurrence, type PlanRevision } from "../../../shared/api/teacherOccurrenceApi";
import { teacherSvgCatalogApi, type SvgDocumentV1 } from "../../../shared/api/teacherSvgCatalogApi";
import {
  teacherPresentationApi,
  type LessonPresentation,
  type PresentationMedia,
  type PresentationOperation,
  type PresentationRevision,
  type PresentationSvgDraft,
  type GuideSlideSubject,
} from "../../../shared/api/teacherPresentationApi";

// Free-form slides (FEAT-120) draw with konva: these load only when a free slide or the template gallery is shown.
const CanvasSlideEditor = lazy(() => import("../canvas/CanvasSlideEditor").then((module) => ({ default: module.CanvasSlideEditor })));
const CanvasSlideView = lazy(() => import("../canvas/CanvasSlideEditor").then((module) => ({ default: module.CanvasSlideView })));
const DeckDialog = lazy(() => import("../canvas/DeckDialog").then((module) => ({ default: module.DeckDialog })));
const canvasLoading = <p className="tw-sub" role="status">Đang tải trình soạn slide…</p>;

type SlideMediaPayload = Extract<PresentationOperation, { op: "SET_MEDIA" }>["media"];
type SlideMediaInput = { media: SlideMediaPayload; placement: "FULL" | "LEFT" | "RIGHT" };
type PlacementChoice = {
  slideId: string;
  value: SlideMediaInput["placement"];
  sourcePlacement: SlideMediaInput["placement"];
  sourcePresentation: LessonPresentation | null;
};
type PreviewMode = "head" | "ready";
const OPS_LIMIT = "Một lần lưu tối đa 50 thao tác. Hãy lưu thay đổi theo từng phần.";
const DECK_FULL = "Bài đã có đủ 100 slide. Hãy xóa bớt trước khi thêm.";
const REPLACE_TOO_BIG = "Bài có quá nhiều slide đã lưu để thay thế một lần. Hãy xóa bớt slide cũ và lưu, hoặc chọn “Cuối bài”.";
const NEUTRAL_NOT_FOUND = "Không tìm thấy dữ liệu hoặc bạn không có quyền truy cập.";
const subjectPattern = /^[\p{L}\p{N} -]{1,80}$/u;
const occurrenceStateLabel: Record<Occurrence["state"], string> = {
  DRAFT: "Bản nháp", DOCUMENT_REVIEW: "Đang rà tài liệu", PLAN_REVIEW: "Đang rà kế hoạch", APPROVED: "Đã duyệt",
  SAMPLE_AVAILABLE: "Có video mẫu", SAMPLE_USED: "Đã dùng video mẫu", ARCHIVED: "Đã lưu trữ",
};
const staleReasonLabel = (reason: string) => reason === "PLAN_REVISION_CHANGED" ? "Kế hoạch đã đổi" : "Hình ảnh nguồn đã đổi";

function safePresentationError(cause: unknown): string {
  if (cause instanceof BackendApiError) {
    if (cause.code === "SVG_CATALOG_NOT_APPROVED") return "SVG trong danh mục chưa được duyệt để lưu hoặc trình chiếu.";
    if (cause.code === "SVG_CATALOG_REJECTED") return "SVG trong danh mục đã bị từ chối duyệt.";
    if (cause.code === "SVG_CATALOG_NOT_AVAILABLE") return "SVG không tồn tại hoặc không hiển thị trong tổ chức này.";
    if (cause.code === "SVG_CATALOG_HASH_MISMATCH") return "Phiên bản SVG trong danh mục đã thay đổi. Hãy gỡ rồi chọn lại hình.";
    if (cause.status === 404 || cause.status === 403) return NEUTRAL_NOT_FOUND;
    if (cause.code === "STALE_REVISION") return "Bản trình bày đã thay đổi. Đang tải lại phiên bản mới nhất.";
    if (cause.code === "STALE_SOURCE_VERSION") return "Kế hoạch hoặc hình ảnh nguồn đã thay đổi. Hãy ghim lại kế hoạch hiện tại trong bản nháp mới.";
    if (cause.code === "LESSON_PLAN_NOT_APPROVED") return "Buổi dạy cần có kế hoạch đã duyệt trước khi tạo trình bày.";
    if (cause.code === "PROVIDER_UNAVAILABLE") return "Tạo SVG hiện chưa khả dụng.";
    if (cause.code === "STORAGE_UNAVAILABLE") return "Lưu trữ ảnh hiện chưa sẵn sàng. Hãy thử lại sau.";
    if (cause.code === "RATE_LIMITED" || cause.status === 429) return "Đã đạt giới hạn tạo SVG. Hãy thử lại sau thời gian chờ.";
    if (cause.code === "INVALID_STATE_TRANSITION") return "Buổi dạy hoặc lớp hiện chỉ cho phép đọc.";
    if (cause.code === "RESOURCE_CONFLICT") return "Trình bày đã được tạo ở một yêu cầu khác. Hãy tải lại.";
    if (cause.code === "INVALID_REQUEST") return "Thông tin chưa hợp lệ. Hãy kiểm tra rồi thử lại.";
    if (cause.status === 409) return "Thao tác hiện chưa thể hoàn tất. Hãy tải lại rồi thử lại.";
    if (cause.status === 413) return "Ảnh vượt quá giới hạn cho phép.";
    if (cause.status === 415) return "Định dạng ảnh chưa được hỗ trợ.";
    if (cause.status === 422) return "Ảnh tải lên chưa qua kiểm tra. Hãy chọn ảnh khác.";
    if (cause.status === 503 || cause.status === 0) return "Dịch vụ tạm thời chưa sẵn sàng. Hãy thử lại sau.";
  }
  return "Chưa thể hoàn tất yêu cầu. Hãy thử lại sau.";
}

type SlideContent = { layout: SlideLayout; blocks: SlideBlock[]; notes: string };
function contentOf(slide: PresentationRevision["slides"][number]): SlideContent {
  return { layout: slide.layout && isSlideLayout(slide.layout) ? slide.layout : "TEXT", blocks: normalizeBlocks(cleanBlocks(slide.blocks ?? [])), notes: (slide.notes ?? "").trim() };
}
const hasContent = (content: SlideContent) => content.layout !== "TEXT" || content.blocks.length > 0 || content.notes !== "";
const addOperation = (afterSlideId: string | null, slide: PresentationRevision["slides"][number]): PresentationOperation => {
  const content = contentOf(slide);
  return { op: "ADD_SLIDE", after_slide_id: afterSlideId, title: slide.title, body_text: slide.body_text, ...(hasContent(content) ? content : {}) };
};

function buildOperations(original: PresentationRevision["slides"], edited: PresentationRevision["slides"], mediaEdits: Record<string, SlideMediaInput | null>): PresentationOperation[] {
  const originalIds = new Set(original.map((slide) => slide.slide_id));
  const editedIds = new Set(edited.map((slide) => slide.slide_id));
  const operations: PresentationOperation[] = [];
  const sequence = original.map((slide) => slide.slide_id);
  const survivingExisting = edited.filter((slide) => originalIds.has(slide.slide_id));
  if (original.length > 0 && edited.length > 0 && survivingExisting.length === 0) {
    const keepCount = Math.min(original.length, Math.max(1, 100 - edited.length));
    const keptIds = new Set(original.slice(0, keepCount).map((slide) => slide.slide_id));
    for (const slide of original) {
      if (!keptIds.has(slide.slide_id)) operations.push({ op: "DELETE_SLIDE", slide_id: slide.slide_id });
    }
    for (let index = edited.length - 1; index >= 0; index -= 1) {
      const slide = edited[index];
      operations.push(addOperation(null, slide));
    }
    for (const slide of original) {
      if (keptIds.has(slide.slide_id)) operations.push({ op: "DELETE_SLIDE", slide_id: slide.slide_id });
    }
    return operations;
  }
  for (const slide of original) {
    if (!editedIds.has(slide.slide_id)) {
      operations.push({ op: "DELETE_SLIDE", slide_id: slide.slide_id });
      sequence.splice(sequence.indexOf(slide.slide_id), 1);
    }
  }
  const orderedExisting = edited.map((slide) => slide.slide_id).filter((slideId) => originalIds.has(slideId));
  for (let index = 0; index < orderedExisting.length; index += 1) {
    const slideId = orderedExisting[index];
    const currentIndex = sequence.indexOf(slideId);
    if (currentIndex !== index) {
      operations.push({ op: "MOVE_SLIDE", slide_id: slideId, to_position: index + 1 });
      sequence.splice(currentIndex, 1);
      sequence.splice(index, 0, slideId);
    }
  }
  for (let index = 0; index < edited.length;) {
    if (originalIds.has(edited[index].slide_id)) { index += 1; continue; }
    let end = index;
    while (end + 1 < edited.length && !originalIds.has(edited[end + 1].slide_id)) end += 1;
    let anchor: string | null = null;
    for (let previous = index - 1; previous >= 0; previous -= 1) {
      if (originalIds.has(edited[previous].slide_id) && editedIds.has(edited[previous].slide_id)) { anchor = edited[previous].slide_id; break; }
    }
    for (let insert = end; insert >= index; insert -= 1) {
      const slide = edited[insert];
      operations.push(addOperation(anchor, slide));
      const position = anchor === null ? 0 : sequence.indexOf(anchor) + 1;
      sequence.splice(position, 0, slide.slide_id);
    }
    index = end + 1;
  }
  const originalById = new Map(original.map((slide) => [slide.slide_id, slide]));
  for (const slide of edited) {
    const before = originalById.get(slide.slide_id);
    if (before && (before.title !== slide.title || before.body_text !== slide.body_text)) {
      operations.push({ op: "UPDATE_SLIDE", slide_id: slide.slide_id, ...(before.title !== slide.title ? { title: slide.title } : {}), ...(before.body_text !== slide.body_text ? { body_text: slide.body_text } : {}) });
    }
  }
  for (const slide of edited) {
    const before = originalById.get(slide.slide_id);
    if (!before) continue;
    const next = contentOf(slide);
    if (JSON.stringify(contentOf(before)) !== JSON.stringify(next)) operations.push({ op: "SET_SLIDE_CONTENT", slide_id: slide.slide_id, ...next });
  }
  for (const slide of edited) {
    const before = originalById.get(slide.slide_id);
    if (before?.media && !slide.media && isFreeSlide(slide) && before.layout !== "FREE" && !(slide.slide_id in mediaEdits)) operations.push({ op: "CLEAR_MEDIA", slide_id: slide.slide_id });
  }
  for (const [slideId, media] of Object.entries(mediaEdits)) {
    if (!originalIds.has(slideId) || !editedIds.has(slideId)) continue;
    operations.push(media === null ? { op: "CLEAR_MEDIA", slide_id: slideId } : { op: "SET_MEDIA", slide_id: slideId, placement: media.placement, media: media.media });
  }
  return operations;
}

type DeckSlide = PresentationRevision["slides"][number];
const isFreeSlide = (slide: Pick<DeckSlide, "layout"> | null | undefined) => slide?.layout === "FREE";

/** Every FREE slide with this canvas background, and how many changed (0: the same array, so no history step). */
function withFreeBackground(slides: DeckSlide[], color: string): { slides: DeckSlide[]; changed: number } {
  let changed = 0;
  const next = slides.map((slide) => {
    if (!isFreeSlide(slide)) return slide;
    const blocks = slide.blocks ?? [];
    const has = blocks.some(isCanvasBlock);
    if (has && blocks.every((block) => !isCanvasBlock(block) || block.background === color)) return slide;
    changed += 1;
    return { ...slide, blocks: has ? blocks.map((block) => (isCanvasBlock(block) ? { ...block, background: color } : block)) : [{ type: "CANVAS", background: color, elements: [] } as CanvasBlock] };
  });
  return { slides: changed ? next : slides, changed };
}

/** What tells an old guide from the current one: its drawing steps and how many questions carry an answer. */
function guideFingerprint(list: readonly Pick<DeckSlide, "blocks">[]): string {
  return list.flatMap((slide) => (slide.blocks ?? []).flatMap((entry) => (entry.type === "CANVAS" ? entry.elements.flatMap((el) => (el.type === "WIDGET" ? [el.block] : [])) : [entry])).flatMap((block) => {
    if (block.type === "DRAW_STEPS") return [`D${block.steps.length}.${block.steps.reduce((sum, step) => sum + step.strokes.length, 0)}`];
    if (block.type === "QUESTIONS") return [`Q${block.items.filter((item) => item.answer).length}/${block.items.length}`];
    return [];
  })).join("|");
}

/** One slide of a built guide as a free slide of the lesson. */
const guideSlide = (slide: Pick<DeckSlide, "title" | "body_text" | "layout" | "blocks" | "notes">): DeckSlide => ({
  slide_id: `local-${createIdempotencyKey()}`, position: 0, title: slide.title, body_text: "",
  media: null, media_state: null, layout: "FREE", blocks: [blocksToCanvas(slide)], notes: slide.notes,
});

type ToolTab = "content" | "media" | "svg";
const TOOL_TABS: { id: ToolTab; label: string }[] = [
  { id: "content", label: "Ghi chú và bản dạy" }, { id: "media", label: "Hình ảnh" }, { id: "svg", label: "Tạo hình bằng AI" },
];
/**
 * What the editor offers. Pictures are added from the left panel, so the media and AI drawing tools are switched off;
 * VITE_SLIDE_MEDIA_TOOLS=1 brings them back.
 */
const menuTabs = () => import.meta.env.VITE_SLIDE_MEDIA_TOOLS === "1" ? TOOL_TABS : TOOL_TABS.filter((tab) => tab.id === "content");
const isToolTab = (id: string): id is ToolTab => TOOL_TABS.some((tab) => tab.id === id);
function mediaInput(media: PresentationMedia): SlideMediaPayload {
  if (media.kind === "IMAGE") return { kind: "IMAGE", asset_ref: media.asset_ref, alt_text: media.alt_text };
  if (media.kind === "SVG_CATALOG") return { kind: "SVG_CATALOG", catalog_entry_id: media.catalog_entry_id, alt_text: media.alt_text };
  if (media.kind === "SVG_AI") return { kind: "SVG_AI", svg_draft_id: media.svg_draft_id, alt_text: media.alt_text };
  return { kind: "VIDEO_EMBED", url: media.embed_url };
}

function stagedMediaStatus(slide: PresentationRevision["slides"][number] | null, edit: SlideMediaInput | null | undefined): string | null {
  if (edit === undefined) return null;
  if (edit === null) return "Chưa lưu: đã đánh dấu gỡ hình ảnh.";
  if (slide?.media && JSON.stringify(mediaInput(slide.media)) === JSON.stringify(edit.media) && slide.media.placement !== edit.placement) {
    return "Chưa lưu: vị trí mới.";
  }
  const placement = edit.placement === "LEFT" ? ", vị trí bên trái" : edit.placement === "RIGHT" ? ", vị trí bên phải" : "";
  return edit.media.kind === "IMAGE" ? `Chưa lưu: hình ảnh mới${placement}.` : `Chưa lưu: nội dung mới${placement}.`;
}

function ProtectedSlideImage({ occurrenceId, assetRef, alt, isPresentation }: { occurrenceId: string; assetRef: string; alt: string; isPresentation: boolean }) {
  const [src, setSrc] = useState<string | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    let objectUrl: string | null = null;
    teacherPresentationApi.image(occurrenceId, assetRef, controller.signal)
      .then((blob) => { if (!controller.signal.aborted) { objectUrl = URL.createObjectURL(blob); setSrc(objectUrl); } })
      .catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => { controller.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [occurrenceId, assetRef]);
  if (error) return <p role="status">Ảnh chưa thể hiển thị.</p>;
  if (!src) return <p role="status">Đang tải ảnh…</p>;
  return <img src={src} alt={alt} style={{ maxWidth: "100%", maxHeight: isPresentation ? "56vh" : "20rem", objectFit: "contain" }} />;
}

function youtubePreviewUrl(embedUrl: string): string {
  const url = new URL(embedUrl);
  url.searchParams.set("rel", "0");
  return url.toString();
}

function escapeSvgAttribute(value: string): string {
  return value.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/'/g, "&apos;");
}

function svgDocumentDataUrl(document: SvgDocumentV1): string {
  const paths = document.paths.map((path) => {
    const attributes = [`d="${escapeSvgAttribute(path.d)}"`];
    if (path.fill !== null) attributes.push(`fill="${escapeSvgAttribute(path.fill)}"`);
    if (path.stroke !== null) attributes.push(`stroke="${escapeSvgAttribute(path.stroke)}"`);
    if (path.stroke_width !== null && Number.isFinite(path.stroke_width)) attributes.push(`stroke-width="${path.stroke_width}"`);
    return `<path ${attributes.join(" ")} />`;
  }).join("");
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${escapeSvgAttribute(document.view_box)}">${paths}</svg>`;
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

const CATALOG_PAGE_SIZE = 100;
const CATALOG_MAX_PAGES = 5;

/** The picker needs every approved drawing; the list is read page by page up to a fixed bound. */
async function listCatalogPages(organizationId: string) {
  const first = await teacherSvgCatalogApi.listAssets(organizationId, { limit: CATALOG_PAGE_SIZE });
  const items = [...first.items];
  for (let index = 1; index < CATALOG_MAX_PAGES && index * CATALOG_PAGE_SIZE < (first.total ?? 0); index += 1) {
    const next = await teacherSvgCatalogApi.listAssets(organizationId, { limit: CATALOG_PAGE_SIZE, offset: index * CATALOG_PAGE_SIZE });
    items.push(...next.items);
  }
  return { items };
}

type CatalogPreviewEntry = { id: string; title: string; alt: string; document: SvgDocumentV1 | null };

function CatalogSvgPreview({ media, entries, loading, unavailable, isPresentation }: {
  media: Extract<PresentationMedia, { kind: "SVG_CATALOG" }>;
  entries: CatalogPreviewEntry[];
  loading: boolean;
  unavailable: boolean;
  isPresentation: boolean;
}) {
  const entry = entries.find((item) => item.id === media.catalog_entry_id);
  if (entry?.document) {
    return <img alt={media.alt_text} src={svgDocumentDataUrl(entry.document)} style={{ maxWidth: "100%", maxHeight: isPresentation ? "56vh" : "20rem", objectFit: "contain" }} />;
  }
  const note = loading ? "Đang tải hình minh họa SVG…" : unavailable ? "Chưa thể tải hình minh họa SVG." : "Chưa tìm thấy bản vẽ trong danh mục.";
  return <p role="status">{media.alt_text || "SVG minh họa"} · {note}</p>;
}

function MediaPreview({ occurrenceId, media, draft, catalogEntries, catalogLoading, catalogUnavailable, isPresentation }: {
  occurrenceId: string;
  media: PresentationMedia | null;
  draft: PresentationSvgDraft | null;
  catalogEntries: CatalogPreviewEntry[];
  catalogLoading: boolean;
  catalogUnavailable: boolean;
  isPresentation: boolean;
}) {
  if (!media) return null;
  const isVideo = media.kind === "VIDEO_EMBED";
  const className = `tp-slide-media-preview tp-slide-media-preview--${media.placement.toLowerCase()}${isVideo ? " tp-slide-video-preview" : ""}`;
  return <div className={className}>
    <div className="tp-slide-media-preview-inner">
      {media.kind === "IMAGE" && <ProtectedSlideImage occurrenceId={occurrenceId} assetRef={media.asset_ref} alt={media.alt_text} isPresentation={isPresentation} />}
      {media.kind === "VIDEO_EMBED" && <iframe title="Video nhúng" className="tp-slide-video-frame" src={media.provider === "YOUTUBE" ? youtubePreviewUrl(media.embed_url) : media.embed_url} allow="fullscreen; picture-in-picture" referrerPolicy="strict-origin-when-cross-origin" />}
      {media.kind === "SVG_AI" && draft?.svg_draft_id === media.svg_draft_id && <img alt={media.alt_text} src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(draft.preview_svg)}`} style={{ maxWidth: "100%", maxHeight: isPresentation ? "56vh" : "20rem", objectFit: "contain" }} />}
      {media.kind === "SVG_CATALOG" && <CatalogSvgPreview media={media} entries={catalogEntries} loading={catalogLoading} unavailable={catalogUnavailable} isPresentation={isPresentation} />}
      {media.kind === "SVG_AI" && draft?.svg_draft_id !== media.svg_draft_id && <p>{media.alt_text || "SVG minh họa"}</p>}
    </div>
  </div>;
}

export function TeacherSlidesPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const occurrenceId = searchParams.get("occurrence") ?? "";
  // The canvas picture cache (editor, snapshots, views) lives as long as this page.
  useEffect(() => () => clearCanvasImageCache(), []);
  const [occurrence, setOccurrence] = useState<Occurrence | null>(null);
  const [plan, setPlan] = useState<PlanRevision | null>(null);
  const [presentation, setPresentation] = useState<LessonPresentation | null>(null);
  const [readyRevision, setReadyRevision] = useState<PresentationRevision | null>(null);
  const history = useSlideHistory<PresentationRevision["slides"]>([]);
  const { value: slides, set: setSlides, reset: resetSlides } = history;
  const latestSlides = useRef(slides);
  latestSlides.current = slides;
  const imageImports = useRef(new Map<string, symbol>());
  const [imageImportCount, setImageImportCount] = useState(0);
  useEffect(() => () => imageImports.current.clear(), []);
  const [mediaEdits, setMediaEdits] = useState<Record<string, SlideMediaInput | null>>({});
  const [previewMode, setPreviewMode] = useState<PreviewMode>("head");
  const [previewIndex, setPreviewIndex] = useState(0);
  const [draft, setDraft] = useState<PresentationSvgDraft | null>(null);
  const [loading, setLoading] = useState(Boolean(occurrenceId));
  const [saving, setBusy] = useState(false);
  const busy = saving || loading;
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  /** A refused action (e.g. a paste into a block slide): a warning, never a success notice. */
  const [warning, setWarning] = useState<string | null>(null);
  const [displayedSvgTaskRunId, setDisplayedSvgTaskRunId] = useState<number | null>(null);
  const [reload, setReload] = useState(0);
  const [repin, setRepin] = useState(false);
  const [selectedSlideId, setSelectedSlideId] = useState("");
  const [mediaKind, setMediaKind] = useState<"IMAGE" | "SVG_CATALOG" | "SVG_AI" | "VIDEO_EMBED">("IMAGE");
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [assetRef, setAssetRef] = useState("");
  const [catalogId, setCatalogId] = useState("");
  const [catalogEntries, setCatalogEntries] = useState<CatalogPreviewEntry[]>([]);
  const [catalogDetailEntries, setCatalogDetailEntries] = useState<CatalogPreviewEntry[]>([]);
  const [catalogDetailsResolved, setCatalogDetailsResolved] = useState<Set<string>>(() => new Set());
  const [catalogLoaded, setCatalogLoaded] = useState(false);
  const [catalogReadUnavailable, setCatalogReadUnavailable] = useState(false);
  const [altText, setAltText] = useState("");
  const [videoUrl, setVideoUrl] = useState("");
  const [placementChoice, setPlacementChoice] = useState<PlacementChoice | null>(null);
  const [subjectText, setSubjectText] = useState("");
  const [planActivityId, setPlanActivityId] = useState("");
  const [svgCooldown, setSvgCooldown] = useState(0);
  const [guideSubjects, setGuideSubjects] = useState<GuideSlideSubject[]>([]);
  const [guideBusy, setGuideBusy] = useState(false);
  const [guideStale, setGuideStale] = useState<{ subjectId: string; age: "3_4" | "5_6" } | null>(null);
  const [tool, setTool] = useState<ToolTab | null>(null);
  const [panelTab, setPanelTab] = useState<PanelTabId>(readPanelTab);
  const [imageIntake, setImageIntake] = useState<ImageIntake>();
  const panelAddRef = useRef<((item: LibraryItem) => boolean) | null>(null);
  const [catalogOpen, setCatalogOpen] = useState(() => !(window.matchMedia?.("(max-width: 759px)")?.matches ?? false));
  const [blockToolbar, setBlockToolbar] = useState<HTMLDivElement | null>(null);
  /** "Thêm khối" closes once a block is picked (the buttons are portalled in, so this listens on the DOM node). */
  useEffect(() => {
    const close = (event: Event) => { if ((event.target as Element).closest("button")) blockToolbar?.closest("details")?.removeAttribute("open"); };
    blockToolbar?.addEventListener("click", close);
    return () => blockToolbar?.removeEventListener("click", close);
  }, [blockToolbar]);
  const showPanel = (tab: PanelTabId) => {
    setPanelTab(tab);
    setCatalogOpen(true);
    try { sessionStorage.setItem(PANEL_TAB_KEY, tab); } catch { /* Storage may be disabled. */ }
  };
  const collapseCompactLibrary = () => {
    if (window.matchMedia?.("(max-width: 759px)")?.matches) setCatalogOpen(false);
  };
  const blockedSvgError = useRef<string | null>(null);
  const catalogDetailPending = useRef(new Set<string>());
  const actionKeys = useRef(new Map<string, string>());
  const uploadKeys = useRef<{ signature: string; create: string; complete: string } | null>(null);
  const displayedSvgTask = useRef<{ key: AiTaskKey; runId: number } | null>(null);
  const seenSvgTask = useRef<{ key: AiTaskKey; runId: number; cancel: () => void } | null>(null);
  const organizationId = configuredOrganizationId();

  const isStale = presentation?.source_state === "STALE" || presentation?.head.source_state === "STALE";
  const operations = useMemo(() => presentation ? buildOperations(presentation.head.slides, slides, mediaEdits) : [], [presentation, slides, mediaEdits]);
  const hasUnsavedEdits = operations.length > 0;
  const deckTooLarge = useMemo(() => hasUnsavedEdits && isDeckTooLarge(slides), [hasUnsavedEdits, slides]);
  /** For the font menu: the faces this lesson already uses. */
  const usedFonts = useMemo(() => fontsOf(slides.flatMap((slide) => canvasOf(slide)?.elements ?? [])), [slides]);
  const usedColours = useMemo(() => coloursOf(slides.flatMap((slide) => canvasOf(slide) ?? [])), [slides]);
  /** The lesson-deck dialog, open with the deck card picked before it opened (if any). */
  const [deckDialog, setDeckDialog] = useState<{ initialDeckId?: string } | null>(null);
  /** Where the gallery's new slide goes: after this slide, or at the end (null). */
  const [addAfterId, setAddAfterId] = useState<string | null>(null);
  /** Elements selected on the slide being edited (the slide strip asks before it deletes). */
  const selectedCount = useRef(0);
  const canEditOnSlide = slides.length > 0;
  const { undo, redo } = history;
  // Which slide each one was picked from, noted the first time: when an undo takes the current slide away, the
  // teacher is back on the slide they were on before it was added.
  const cameFrom = useRef(new Map<string, string>());
  const previousSelection = useRef("");
  useEffect(() => {
    const before = previousSelection.current;
    previousSelection.current = selectedSlideId;
    if (before && selectedSlideId && before !== selectedSlideId && !cameFrom.current.has(selectedSlideId)) cameFrom.current.set(selectedSlideId, before);
  }, [selectedSlideId]);
  const selectedSlide = slides.find((slide) => slide.slide_id === selectedSlideId)
    ?? slides.find((slide) => slide.slide_id === cameFrom.current.get(selectedSlideId)) ?? slides[0] ?? null;
  const guideDrawing = useGuideDrawing({
    occurrenceId, slides, selectedId: selectedSlide?.slide_id ?? "", busy, setSlides: (next) => setSlides(next), selectSlide: setSelectedSlideId,
    onError: setError, onAdded: (name, what = "khung vẽ") => setNotice(`Đã thêm ${what} ${name}.`), deckFull: DECK_FULL,
  });
  const blockWorkRef = useRef<HTMLDivElement>(null);
  useStageDropTarget({
    workRef: blockWorkRef,
    current: () => ({ w: 1280, pan: { x: 0, y: 0 } }),
    elements: [],
    slideKind: "BLOCKS",
    onDropItem: () => {},
    onRefuse: (message) => setWarning(message),
  });
  // A text slide has no canvas: Ctrl + wheel and the bar's buttons scale its page (50%..200%).
  const [blockZoom, setBlockZoom] = useState(1);
  const zoomBlock = (next: number) => setBlockZoom(Math.min(2, Math.max(0.5, Math.round(next * 10) / 10)));
  const blockZoomRef = useRef(blockZoom);
  blockZoomRef.current = blockZoom;
  const blockSlideActive = Boolean(selectedSlide) && !isFreeSlide(selectedSlide);
  useEffect(() => {
    const node = blockWorkRef.current;
    if (!node || !blockSlideActive) return undefined;
    const onWheel = (event: WheelEvent) => {
      if (!event.ctrlKey && !event.metaKey) return;
      event.preventDefault();
      zoomBlock(blockZoomRef.current + (event.deltaY < 0 ? 0.1 : -0.1));
    };
    node.addEventListener("wheel", onWheel, { passive: false });
    return () => node.removeEventListener("wheel", onWheel);
  }, [blockSlideActive, selectedSlide?.slide_id]);
  const selectedIsFree = isFreeSlide(selectedSlide);
  const shellOpen = Boolean(presentation);
  // A success notice in the full-screen editor goes away on its own; warnings and errors stay.
  const noticeHold = useAutoDismiss(shellOpen ? notice : null, () => setNotice(null));
  const inspectorRef = useRef<HTMLElement>(null);
  useEffect(() => {
    if (tool) inspectorRef.current?.focus({ preventScroll: true });
  }, [tool]);
  const selectedSlideKey = selectedSlide?.slide_id ?? "";
  useEffect(() => { setWarning(null); }, [selectedSlideKey]);
  const selectedMediaEdit = selectedSlide ? mediaEdits[selectedSlide.slide_id] : undefined;
  const selectedMediaPlacement = selectedMediaEdit?.placement ?? selectedSlide?.media?.placement ?? "FULL";
  const placement = placementChoice
    && placementChoice.slideId === selectedSlide?.slide_id
    && placementChoice.sourcePresentation === presentation
    && placementChoice.sourcePlacement === selectedMediaPlacement
    ? placementChoice.value
    : selectedMediaPlacement;
  const selectedMediaStatus = stagedMediaStatus(selectedSlide, selectedMediaEdit);
  const mediaSaveBlockers = [
    Boolean(isStale) && !repin ? "Hãy chọn “Ghim phiên bản kế hoạch hiện tại khi tạo bản nháp mới” để lưu." : null,
    operations.length > 50 ? "Đã vượt giới hạn 50 thay đổi cho mỗi bản nháp." : null,
    deckTooLarge ? DECK_TOO_LARGE : null,
  ].filter((reason): reason is string => reason !== null);
  const selectedMediaActionStatus = selectedMediaStatus
    ? [selectedMediaStatus, ...mediaSaveBlockers].join(" ")
    : null;
  const saveDisabled = busy || imageImportCount > 0 || operations.length === 0 || operations.length > 50 || deckTooLarge || (Boolean(isStale) && !repin);
  // The draft preview shows the slides as edited right now; the ready preview shows the saved ready version.
  const selectedIndex = Math.max(0, slides.findIndex((slide) => slide.slide_id === selectedSlide?.slide_id));
  const previewSlides = previewMode === "ready" && readyRevision ? readyRevision.slides : slides;
  const shownIndex = previewMode === "ready" && readyRevision
    ? Math.min(previewIndex, Math.max(0, previewSlides.length - 1))
    : selectedIndex;
  const previewSlide = previewSlides[shownIndex] ?? null;
  // The drawing slide shows the real animal beside the strokes: the photo of the deck's "Quan sát" slide.
  const referencePhotoId = useMemo(() => {
    for (const slide of previewSlides) {
      if (slide.layout !== "OBSERVE") continue;
      const photo = (slide.blocks ?? []).find((block) => block.type === "PHOTO");
      if (photo && photo.type === "PHOTO") return photo.photo_id;
    }
    return undefined;
  }, [previewSlides]);
  // The preview, the slide list and the editor follow the same slide: pick one and all three show it.
  const chooseSlide = (slideId: string) => {
    setPlacementChoice(null);
    setSelectedSlideId(slideId);
    if (previewMode === "ready") setPreviewMode("head");
  };
  const showPreviewSlide = (index: number) => {
    const next = Math.max(0, Math.min(previewSlides.length - 1, index));
    setPreviewIndex(next);
    const slideId = previewSlides[next]?.slide_id;
    if (slideId && slides.some((slide) => slide.slide_id === slideId)) {
      setPlacementChoice(null);
      setSelectedSlideId(slideId);
    }
  };
  const imageNextStep = selectedSlide?.slide_id.startsWith("local-")
    ? "Slide mới thêm: hãy lưu bản nháp trước rồi mới gắn ảnh."
    : !altText.trim()
      ? "Nhập “Mô tả hình ảnh” để bật nút đính kèm."
      : "Bấm “Đính kèm vào bản nháp”, rồi “Lưu” để ảnh vào slide.";
  const previewHasCatalogSvg = previewSlides.some((slide) => slide.media?.kind === "SVG_CATALOG");
  const previewCatalogIds = useMemo(
    () => [...new Set(previewSlides.flatMap((slide) => slide.media?.kind === "SVG_CATALOG" ? [slide.media.catalog_entry_id] : []))],
    [previewSlides],
  );
  const previewCatalogKey = previewCatalogIds.join("\u0000");
  const previewCatalogEntries = useMemo(() => {
    const entries = new Map<string, CatalogPreviewEntry>();
    for (const entry of [...catalogEntries, ...catalogDetailEntries]) entries.set(entry.id, entry);
    return [...entries.values()];
  }, [catalogEntries, catalogDetailEntries]);
  const previewCatalogEntryIds = useMemo(
    // A list row carries no drawing; only an entry with one counts as ready to preview.
    () => new Set(previewCatalogEntries.filter((entry) => entry.document).map((entry) => entry.id)),
    [previewCatalogEntries],
  );
  const catalogNeeded = mediaKind === "SVG_CATALOG" || previewHasCatalogSvg;
  const catalogLoading = catalogNeeded && Boolean(organizationId) && (
    !catalogLoaded || previewCatalogIds.some((id) => !previewCatalogEntryIds.has(id) && !catalogDetailsResolved.has(id))
  );
  const catalogUnavailable = catalogReadUnavailable || (catalogNeeded && !organizationId);
  const cooldownActive = svgCooldown > 0;
  const svgRequest = useSvgDraftRequest(occurrenceId);
  const svgTaskKey = svgTaskStatusKey(occurrenceId);
  const svgTaskMark = useAiTaskMark(svgTaskKey);
  const svgCooldownUntil = useSvgDraftCooldownUntil(occurrenceId);
  const svgPending = svgRequest?.status === "pending";
  const [now, setNow] = useState(() => Date.now());
  const svgBlocked = svgRequest?.status === "failed" && svgRequest.blockedUntil !== null && now < svgRequest.blockedUntil;
  const svgMinutes = svgRequest ? Math.max(0, Math.floor((now - svgRequest.startedAt) / 60_000)) : 0;
  const selectedPlanActivities = (plan?.activities ?? []).filter((activity) => activity.plan_activity_id && activity.title);

  useEffect(() => {
    let active = true;
    if (!occurrenceId || !presentation) return () => { active = false; };
    Promise.resolve().then(() => teacherPresentationApi.guideSlideSubjects(occurrenceId))
      .then((items) => { if (active) setGuideSubjects(items); })
      .catch(() => { if (active) setGuideSubjects([]); });
    return () => { active = false; };
  }, [occurrenceId, presentation?.presentation_id]);

  // The built guides of every set the lesson seems to hold: a slide is only ever replaced after comparing with these.
  const [builtSets, setBuiltSets] = useState<BuiltSets>({});
  const askedSets = useRef(new Set<string>());
  useEffect(() => { askedSets.current.clear(); setBuiltSets({}); }, [occurrenceId]);
  useEffect(() => {
    if (!occurrenceId) return;
    for (const { subjectId, age, key } of guideCandidates([...slides, ...(presentation?.head.slides ?? [])], guideSubjects)) {
      if (askedSets.current.has(key)) continue;
      askedSets.current.add(key);
      Promise.resolve().then(() => teacherPresentationApi.guideSlides(occurrenceId, subjectId, age))
        .then((built) => built.slides, () => null)
        .then((found) => { if (askedSets.current.has(key)) setBuiltSets((known) => ({ ...known, [key]: found ?? null })); });
    }
  }, [occurrenceId, slides, presentation?.head.slides, guideSubjects]);
  const guideRuns = useMemo(() => findGuideSets(slides, guideSubjects, builtSets), [slides, guideSubjects, builtSets]);
  const checkingSets = guideCandidates(slides, guideSubjects).some(({ key }) => !(key in builtSets));

  // A guide saved earlier can be older than the guide the system builds now: say so, and offer the update.
  useEffect(() => {
    setGuideStale(null);
    if (!presentation) return;
    const saved = presentation.head.slides;
    const run = findGuideSets(saved, guideSubjects, builtSets)[0];
    const built = run && builtSets[setKey(run.subjectId, run.age)];
    if (built && guideFingerprint(built) !== guideFingerprint(saved.slice(run.from, run.to))) setGuideStale({ subjectId: run.subjectId, age: run.age });
  }, [presentation?.presentation_id, presentation?.head_revision_no, guideSubjects, builtSets]);

  useEffect(() => {
    if (!hasUnsavedEdits) return;
    const warnBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warnBeforeUnload);
    return () => window.removeEventListener("beforeunload", warnBeforeUnload);
  }, [hasUnsavedEdits]);

  // Ctrl+Z / Ctrl+Shift+Z / Ctrl+Y undo and redo slide edits, from the slide itself or from nowhere in particular.
  useEffect(() => {
    if (!canEditOnSlide) return undefined;
    const onKey = (event: KeyboardEvent) => {
      if (event.defaultPrevented || event.isComposing || !(event.ctrlKey || event.metaKey) || event.altKey) return;
      const target = event.target as HTMLElement | null;
      // A free slide's canvas takes Ctrl+Z too; its text fields (the text overlay, the slide name) keep the browser's own undo.
      const inField = Boolean(target && (/^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName) || target.isContentEditable));
      const onCanvas = Boolean(target?.closest?.(".ed-canvas-shell")) && !inField;
      // Anywhere in the full-screen editor (filmstrip, top bar) except its text fields.
      const inShell = Boolean(target?.closest?.(".ed-shell")) && !inField;
      if (target && target !== document.body && !target.closest?.(".sce") && !onCanvas && !inShell) return;
      const action = shortcutId(event);
      if (action === "undo") { event.preventDefault(); undo(); }
      else if (action === "redo") { event.preventDefault(); redo(); }
      // Canvas elements on the clipboard never go into a block slide (that would make a CANVAS block there).
      else if (action === "paste" && !inField && !onCanvas && !selectedIsFree && hasClipboard()) { event.preventDefault(); setWarning(PASTE_NEEDS_FREE_NOTICE); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [canEditOnSlide, undo, redo, selectedIsFree]);

  // Unsaved slide edits are kept in this browser, so a closed tab or a reload does not lose them.
  // They are not saved to the server on their own: every server save is a new version, and a lesson keeps at most 50.
  const draftKey = occurrenceId && presentation ? `s2l.slides-draft.${occurrenceId}` : "";
  const [restorable, setRestorable] = useState<{ slides: PresentationRevision["slides"]; savedAt: number; raw: string; olderVersion: boolean } | null>(null);
  const ownDraft = useRef<{ key: string; raw: string } | null>(null);
  const restoreLocalDraft = () => {
    if (!restorable) return;
    ownDraft.current = { key: draftKey, raw: restorable.raw };
    setSlides(restorable.slides.map(normalizeSlide));
    setRestorable(null);
  };
  const storeLocalDraft = () => {
    if (!draftKey || !presentation) return;
    try {
      const raw = JSON.stringify({ baseRevision: presentation.revision, headRevisionNo: presentation.head_revision_no, savedAt: Date.now(), slides });
      window.localStorage.setItem(draftKey, raw);
      ownDraft.current = { key: draftKey, raw };
    } catch { /* storage full or unavailable */ }
  };
  const clearLocalDraft = () => { if (draftKey) { try { window.localStorage.removeItem(draftKey); } catch { /* storage unavailable */ } } };
  const reloadStaleRevision = (signature: string) => {
    actionKeys.current.delete(signature);
    if (hasUnsavedEdits) {
      storeLocalDraft();
      ownDraft.current = null;
    }
    setReload((value) => value + 1);
  };
  useEffect(() => {
    setRestorable(null);
    if (!draftKey || !presentation) return;
    try {
      const raw = window.localStorage.getItem(draftKey);
      if (!raw) return;
      const saved = JSON.parse(raw) as { baseRevision?: number; headRevisionNo?: number; savedAt?: number; slides?: unknown[] };
      if (!Array.isArray(saved.slides) || !saved.slides.every(isDraftSlide)) {
        window.localStorage.removeItem(draftKey);
        setNotice("Bản chỉnh sửa chưa lưu trong trình duyệt bị lỗi nên đã được bỏ.");
        return;
      }
      const olderVersion = saved.baseRevision !== presentation.revision || saved.headRevisionNo !== presentation.head_revision_no;
      if (buildOperations(presentation.head.slides, saved.slides as DeckSlide[], {}).length > 0) {
        setRestorable({ slides: saved.slides as DeckSlide[], savedAt: saved.savedAt ?? Date.now(), raw, olderVersion });
      }
    } catch { /* unreadable draft: ignore */ }
  }, [draftKey, presentation?.revision, presentation?.head_revision_no]);
  useEffect(() => {
    if (!draftKey || !presentation || restorable) return undefined;
    if (!hasUnsavedEdits) {
      const prior = ownDraft.current;
      if (prior?.key === draftKey) {
        // Undo back to the saved state clears this tab's draft, leaving another tab's newer draft intact.
        try {
          if (window.localStorage.getItem(draftKey) === prior.raw) window.localStorage.removeItem(draftKey);
        } catch { /* storage unavailable */ }
        ownDraft.current = null;
      }
      return undefined;
    }
    const timer = window.setTimeout(storeLocalDraft, 1500);
    return () => window.clearTimeout(timer);
  }, [draftKey, presentation, slides, hasUnsavedEdits, restorable]);
  useEffect(() => { if (hasUnsavedEdits) setRestorable(null); }, [hasUnsavedEdits]);

  const keyFor = (signature: string) => {
    const key = actionKeys.current.get(signature) ?? createIdempotencyKey();
    actionKeys.current.set(signature, key);
    return key;
  };

  const loadedOccurrence = useRef("");
  useEffect(() => {
    let active = true;
    const sameOccurrence = loadedOccurrence.current === occurrenceId;
    loadedOccurrence.current = occurrenceId;
    if (!sameOccurrence) {
      setPresentation(null);
      setOccurrence(null);
      setPlan(null);
      setReadyRevision(null);
      setMediaEdits({});
      imageImports.current.clear();
      setImageImportCount(0);
    }
    if (!occurrenceId) { setLoading(false); return () => { active = false; }; }
    setLoading(true);
    setError(null);
    teacherOccurrenceApi.get(occurrenceId)
      .then(async (result) => {
        if (!result.data) throw new BackendApiError("Không tìm thấy dữ liệu hoặc bạn không có quyền truy cập.", "RESOURCE_NOT_FOUND", 404);
        if (!active) return;
        setOccurrence(result.data);
        if (result.data.approved_plan) {
          const pinnedPlan = await teacherOccurrenceApi.getPlan(occurrenceId, result.data.approved_plan.revision_no);
          if (active && pinnedPlan.data) setPlan(pinnedPlan.data);
        } else setPlan(null);
        try {
          const current = await teacherPresentationApi.get(occurrenceId);
          if (!active) return;
          setPresentation(current);
          resetSlides(current.head.slides);
          setPlacementChoice(null);
          setSelectedSlideId((id) => sameOccurrence && current.head.slides.some((slide) => slide.slide_id === id) ? id : current.head.slides[0]?.slide_id ?? "");
          if (current.ready_revision_no !== null) {
            const ready = current.ready_revision_no === current.head_revision_no ? current.head : await teacherPresentationApi.getRevision(occurrenceId, current.ready_revision_no);
            if (active) { setReadyRevision(ready); setPreviewMode("ready"); }
          } else { setReadyRevision(null); setPreviewMode("head"); }
        } catch (cause) {
          if (cause instanceof BackendApiError && cause.status === 404) {
            if (active) { setPresentation(null); resetSlides([]); setReadyRevision(null); }
          } else throw cause;
        }
      })
      .catch((cause: unknown) => { if (active) setError(safePresentationError(cause)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [occurrenceId, reload]);

  useEffect(() => {
    if (svgRequest?.status === "done") {
      setDraft(svgRequest.draft);
      setNotice("Bản SVG nháp đã sẵn sàng để xem và quyết định.");
      if (svgTaskMark) {
        displayedSvgTask.current = { key: svgTaskKey, runId: svgTaskMark.runId };
        setDisplayedSvgTaskRunId(svgTaskMark.runId);
      }
    } else if (svgRequest?.status === "failed") {
      const stillBlocked = svgRequest.blockedUntil !== null && now < svgRequest.blockedUntil;
      if (svgRequest.blockedUntil !== null && !stillBlocked) {
        dismissSvgDraftRequest(occurrenceId);
        if (blockedSvgError.current) {
          const oldMessage = blockedSvgError.current;
          blockedSvgError.current = null;
          setError((current) => current === oldMessage ? null : current);
        }
        return;
      }
      const { cause } = svgRequest;
      const lost = svgRequest.blockedUntil !== null ? " Hệ thống có thể vẫn đang tạo; hãy chờ rồi bấm lại để lấy kết quả." : "";
      const message = safePresentationError(cause) + lost;
      setError(message);
      if (svgTaskMark) {
        displayedSvgTask.current = { key: svgTaskKey, runId: svgTaskMark.runId };
        setDisplayedSvgTaskRunId(svgTaskMark.runId);
      }
      if (stillBlocked) blockedSvgError.current = message;
      dismissSvgDraftRequest(occurrenceId);
    } else if (!svgRequest && blockedSvgError.current) {
      const oldMessage = blockedSvgError.current;
      blockedSvgError.current = null;
      setError((current) => current === oldMessage ? null : current);
    }
  }, [svgRequest, loading, occurrenceId, now, svgTaskKey, svgTaskMark]);

  useEffect(() => {
    const scheduled = seenSvgTask.current;
    if (scheduled && (!svgTaskMark || scheduled.key !== svgTaskKey || scheduled.runId !== svgTaskMark.runId)) {
      scheduled.cancel();
      seenSvgTask.current = null;
    }
    if (!svgTaskMark || svgTaskMark.status === "pending") return;
    const contentIsVisible = displayedSvgTask.current?.key === svgTaskKey
      && displayedSvgTaskRunId === svgTaskMark.runId
      && (svgTaskMark.status === "done" ? draft !== null : error !== null);
    if (!contentIsVisible || (seenSvgTask.current?.key === svgTaskKey && seenSvgTask.current.runId === svgTaskMark.runId)) return;
    const cancel = scheduleAiTaskStatusSeen(svgTaskKey, svgTaskMark.runId);
    seenSvgTask.current = { key: svgTaskKey, runId: svgTaskMark.runId, cancel };
  }, [svgTaskKey, svgTaskMark, displayedSvgTaskRunId, draft, error]);

  useEffect(() => () => {
    const scheduled = seenSvgTask.current;
    const displayed = displayedSvgTask.current;
    if (scheduled?.key === svgTaskKey) scheduled.cancel();
    if (scheduled?.key === svgTaskKey) clearAiTaskStatusIfCurrent(scheduled.key, scheduled.runId);
    else if (displayed?.key === svgTaskKey) clearAiTaskStatusIfCurrent(displayed.key, displayed.runId);
    if (scheduled?.key === svgTaskKey) seenSvgTask.current = null;
  }, [svgTaskKey]);

  // Keeps the "still working" minutes and the wait after a lost connection current.
  useEffect(() => {
    if (!svgPending && !svgBlocked) return;
    const timer = window.setInterval(() => setNow(Date.now()), 15_000);
    return () => window.clearInterval(timer);
  }, [svgPending, svgBlocked]);

  useEffect(() => {
    if (svgCooldownUntil === null) { setSvgCooldown(0); return; }
    const update = () => {
      const seconds = Math.max(0, Math.ceil((svgCooldownUntil - Date.now()) / 1000));
      setSvgCooldown(seconds);
      if (seconds === 0) expireSvgDraftCooldown(occurrenceId, svgCooldownUntil);
      return seconds;
    };
    if (update() === 0) return;
    const timer = window.setInterval(update, 1000);
    return () => window.clearInterval(timer);
  }, [svgCooldownUntil, occurrenceId]);

  useEffect(() => {
    let active = true;
    if (!catalogNeeded || !organizationId || catalogLoaded) return () => { active = false; };
    listCatalogPages(organizationId)
      .then((page) => {
        if (!active) return;
        setCatalogEntries(page.items.filter((item) => item.review_state === "APPROVED" && typeof item.catalog_entry_id === "string")
          .map((item) => ({ id: item.catalog_entry_id, title: item.title_vi, alt: item.alt_text_vi, document: item.document })));
        setCatalogReadUnavailable(false);
        setCatalogLoaded(true);
      })
      .catch(() => { if (active) { setCatalogEntries([]); setCatalogReadUnavailable(true); setCatalogLoaded(true); } });
    return () => { active = false; };
  }, [catalogNeeded, organizationId, catalogLoaded]);

  useEffect(() => {
    if (!catalogNeeded || !organizationId || !catalogLoaded) return;
    const missingIds = previewCatalogIds.filter((id) =>
      !previewCatalogEntryIds.has(id)
      && !catalogDetailsResolved.has(id)
      && !catalogDetailPending.current.has(id),
    );
    if (missingIds.length === 0) return;
    missingIds.forEach((id) => catalogDetailPending.current.add(id));
    void Promise.all(missingIds.map(async (id) => {
      try {
        return { id, asset: await teacherSvgCatalogApi.getAsset(organizationId, id), error: null as unknown };
      } catch (error) {
        return { id, asset: null, error };
      }
    })).then((results) => {
      const fetched = results.flatMap(({ asset }) => asset ? [{
        id: asset.catalog_entry_id,
        title: asset.title_vi,
        alt: asset.alt_text_vi,
        document: asset.document,
      }] : []);
      if (fetched.length > 0) setCatalogDetailEntries((current) => {
        const entries = new Map(current.map((entry) => [entry.id, entry]));
        for (const entry of fetched) entries.set(entry.id, entry);
        return [...entries.values()];
      });
      setCatalogDetailsResolved((current) => new Set([...current, ...missingIds]));
      if (results.some(({ error }) => error !== null && !(error instanceof BackendApiError && error.status === 404))) {
        setCatalogReadUnavailable(true);
      }
    }).finally(() => missingIds.forEach((id) => catalogDetailPending.current.delete(id)));
  }, [catalogNeeded, organizationId, catalogLoaded, previewCatalogKey, previewCatalogEntryIds, catalogDetailsResolved]);

  const createPresentation = async (seed: "PLAN_ACTIVITIES" | "BLANK") => {
    if (!occurrence || !occurrence.approved_plan || busy) return;
    const signature = JSON.stringify(["create", occurrenceId, seed]);
    setBusy(true); setError(null); setNotice(null);
    try {
      const created = await teacherPresentationApi.create(occurrenceId, seed, keyFor(signature));
      actionKeys.current.delete(signature);
      setPresentation(created); resetSlides(created.head.slides); setMediaEdits({});
      setSelectedSlideId(created.head.slides[0]?.slide_id ?? ""); setReadyRevision(null); setPreviewMode("head");
      setNotice("Đã tạo bản nháp trình bày.");
    } catch (cause) {
      setError(safePresentationError(cause));
      if (cause instanceof BackendApiError && (cause.status === 409 || cause.code === "RESOURCE_CONFLICT")) setReload((value) => value + 1);
      if (cause instanceof BackendApiError && cause.status < 500 && cause.status !== 0) actionKeys.current.delete(signature);
    } finally { setBusy(false); }
  };

  /** Saves the given changes as a new draft; with `markReady` the new draft is also marked ready. */
  const commitOperations = async (ops: PresentationOperation[], markReady = false) => {
    if (!presentation || ops.length === 0 || ops.length > 50 || busy || imageImports.current.size > 0) return false;
    const input = { repin_to_current_plan: Boolean(isStale && repin), operations: ops };
    const signature = JSON.stringify(["revision", occurrenceId, presentation.revision, input]);
    setBusy(true); setError(null); setNotice(null);
    try {
      let next = await teacherPresentationApi.createRevision(occurrenceId, presentation.revision, input, keyFor(signature));
      actionKeys.current.delete(signature);
      if (markReady && next.head.state === "DRAFT" && !next.stale_reasons.length) {
        next = await teacherPresentationApi.ready(occurrenceId, next.head_revision_no, next.revision, keyFor(JSON.stringify(["ready", occurrenceId, next.revision, next.head_revision_no])));
      }
      // The teacher stays on the slide they were editing (same id, or the same place when a new slide got its saved id).
      const savedSlides = next.head.slides;
      const stay = savedSlides.find((slide) => slide.slide_id === selectedSlideId) ?? savedSlides[Math.min(selectedIndex, savedSlides.length - 1)] ?? savedSlides[0];
      setPresentation(next); resetSlides(savedSlides); setMediaEdits({}); setSelectedSlideId(stay?.slide_id ?? "");
      if (next.ready_revision_no !== null) {
        const ready = next.ready_revision_no === next.head_revision_no ? next.head : await teacherPresentationApi.getRevision(occurrenceId, next.ready_revision_no);
        setReadyRevision(ready);
      }
      setPreviewMode("head"); setRepin(false); clearLocalDraft();
      setNotice(next.ready_revision_no !== null
        ? "Đã tạo bản nháp mới. Bản đã sẵn sàng trước đó vẫn được giữ nguyên."
        : "Đã tạo bản nháp mới.");
      return true;
    } catch (cause) {
      setError(isDeckTooLargeError(cause) ? DECK_TOO_LARGE : safePresentationError(cause));
      if (cause instanceof BackendApiError && cause.code === "STALE_REVISION") reloadStaleRevision(signature);
      else if (cause instanceof BackendApiError && cause.status < 500 && cause.status !== 0) actionKeys.current.delete(signature);
      return false;
    } finally { setBusy(false); }
  };
  const saveRevision = () => commitOperations(operations);
  const saveFromKeyboard = (event: React.KeyboardEvent) => {
    const target = event.target;
    if (event.defaultPrevented || event.nativeEvent.isComposing || busy) return;
    if (target instanceof HTMLElement && (target.matches("input, textarea, select") || target.isContentEditable)) return;
    const action = shortcutId(event);
    if (action === "search") {
      event.preventDefault();
      setCatalogOpen(true);
      requestAnimationFrame(() => document.querySelector<HTMLElement>('[data-testid="editor-panel-search"]')?.focus());
    }
    if (action === "save") {
      event.preventDefault();
      if (!saveDisabled) void saveRevision();
    }
  };

  const readyHead = async () => {
    if (!presentation || presentation.head.state !== "DRAFT" || busy || imageImports.current.size > 0) return;
    const signature = JSON.stringify(["ready", occurrenceId, presentation.revision, presentation.head_revision_no]);
    setBusy(true); setError(null); setNotice(null);
    try {
      const next = await teacherPresentationApi.ready(occurrenceId, presentation.head_revision_no, presentation.revision, keyFor(signature));
      actionKeys.current.delete(signature);
      setPresentation(next); resetSlides(next.head.slides); setMediaEdits({}); setReadyRevision(next.head); setPreviewMode("ready"); setRepin(false);
      setNotice("Bản trình bày đã sẵn sàng.");
    } catch (cause) {
      setError(safePresentationError(cause));
      if (cause instanceof BackendApiError && cause.code === "STALE_REVISION") reloadStaleRevision(signature);
      else if (cause instanceof BackendApiError && cause.status < 500 && cause.status !== 0) actionKeys.current.delete(signature);
    } finally { setBusy(false); }
  };

  const uploadImage = async () => {
    if (!imageFile || !occurrenceId || uploading) return;
    const signature = JSON.stringify([occurrenceId, imageFile.name, imageFile.size, imageFile.lastModified]);
    if (!uploadKeys.current || uploadKeys.current.signature !== signature) uploadKeys.current = { signature, create: createIdempotencyKey(), complete: createIdempotencyKey() };
    setUploading(true); setError(null); setUploadProgress(0);
    try {
      const ref = await teacherPresentationApi.uploadImage(imageFile, occurrenceId, uploadKeys.current, (done, total) => setUploadProgress(Math.floor((done / total) * 100)));
      setAssetRef(ref);
      uploadKeys.current = null; setNotice("Ảnh đã tải lên và sẵn sàng để đính kèm.");
    } catch (cause) { setError(safePresentationError(cause)); }
    finally { setUploading(false); setUploadProgress(null); }
  };

  const attachMedia = () => {
    if (!selectedSlide || selectedSlide.slide_id.startsWith("local-") || (mediaKind !== "VIDEO_EMBED" && !altText.trim())) return;
    let media: SlideMediaPayload | null = null;
    if (mediaKind === "IMAGE" && assetRef) media = { kind: "IMAGE", asset_ref: assetRef, alt_text: altText.trim() };
    if (mediaKind === "SVG_CATALOG" && catalogId.trim()) media = { kind: "SVG_CATALOG", catalog_entry_id: catalogId.trim(), alt_text: altText.trim() };
    if (mediaKind === "SVG_AI" && draft?.state === "ACCEPTED") media = { kind: "SVG_AI", svg_draft_id: draft.svg_draft_id, alt_text: altText.trim() };
    if (mediaKind === "VIDEO_EMBED" && videoUrl.trim()) media = { kind: "VIDEO_EMBED", url: videoUrl.trim() };
    if (!media) return;
    setMediaEdits((current) => ({ ...current, [selectedSlide.slide_id]: { media, placement } }));
    setNotice("Nội dung đã chọn. Bấm “Lưu” để áp dụng thay đổi.");
  };

  const repositionCurrentMedia = () => {
    if (!selectedSlide || selectedSlide.slide_id.startsWith("local-") || selectedMediaEdit === null) return;
    const mediaToReposition = selectedMediaEdit ?? (selectedSlide.media
      ? { media: mediaInput(selectedSlide.media), placement: selectedSlide.media.placement }
      : null);
    if (!mediaToReposition) return;
    setMediaEdits((current) => ({ ...current, [selectedSlide.slide_id]: { media: mediaToReposition.media, placement } }));
    setNotice("Vị trí hình ảnh đã chọn. Bấm “Lưu” để áp dụng thay đổi.");
  };

  const removeSelectedMedia = () => {
    if (!selectedSlide || selectedSlide.slide_id.startsWith("local-") || selectedMediaEdit === null) return;
    if (!selectedSlide.media && selectedMediaEdit) {
      setMediaEdits((current) => {
        const next = { ...current };
        delete next[selectedSlide.slide_id];
        return next;
      });
      return;
    }
    setMediaEdits((current) => ({ ...current, [selectedSlide.slide_id]: null }));
  };

  const requestSvgDraft = () => {
    if (!occurrenceId || !planActivityId || !subjectPattern.test(subjectText) || busy || cooldownActive || svgPending || svgBlocked) return;
    const signature = JSON.stringify(["svg-draft", occurrenceId, planActivityId, subjectText]);
    const input = { plan_activity_id: planActivityId, subject_text: subjectText };
    setError(null); setNotice(null); setNow(Date.now());
    startSvgDraftRequest(occurrenceId, signature, (key) => teacherPresentationApi.createSvgDraft(occurrenceId, input, key));
  };

  const decideSvgDraft = async (decision: "ACCEPT" | "DISCARD") => {
    if (!draft || draft.state !== "PENDING_REVIEW" || busy) return;
    const signature = JSON.stringify(["svg-decision", occurrenceId, draft.svg_draft_id, draft.revision, decision]);
    setBusy(true); setError(null);
    try {
      const next = await teacherPresentationApi.decideSvgDraft(occurrenceId, draft.svg_draft_id, draft.revision, decision, keyFor(signature));
      actionKeys.current.delete(signature); dismissSvgDraftRequest(occurrenceId); setDraft(next); setNotice(decision === "ACCEPT" ? "Đã chấp nhận bản SVG." : "Đã bỏ bản SVG nháp.");
    } catch (cause) {
      setError(safePresentationError(cause));
      if (cause instanceof BackendApiError && cause.code === "STALE_REVISION") reloadStaleRevision(signature);
      else if (cause instanceof BackendApiError && cause.status < 500 && cause.status !== 0) actionKeys.current.delete(signature);
    } finally { setBusy(false); }
  };

  const updateContent = (slideId: string, patch: Partial<{ layout: SlideLayout; blocks: SlideBlock[]; notes: string }>, mergeKey?: string) => {
    setSlides((current) => current.map((slide) => slide.slide_id === slideId ? { ...slide, ...patch } : slide), mergeKey ? { merge: mergeKey } : undefined);
  };

  /** One edit made on the slide itself: text merges into the undo step of the same field. */
  const editOnSlide = (slideId: string, patch: SlideCanvasPatch, mergeKey?: string) => {
    setSlides((current) => current.map((slide) => slide.slide_id === slideId ? { ...slide, ...patch } : slide), mergeKey ? { merge: mergeKey } : undefined);
  };

  /** A block slide becomes a free slide (one undo step), so its words and pictures can be dragged and edited. */
  const freeUp = (slide: DeckSlide) => {
    if (busy || !canConvert(slide)) return;
    setSlides((current) => current.map((item) => item.slide_id === slide.slide_id
      ? { ...item, layout: "FREE", body_text: "", media: null, media_state: null, blocks: [blocksToCanvas(item)] } : item));
    setNotice("Giờ bạn kéo thả và sửa được mọi thứ trên slide. Bấm Hoàn tác nếu muốn trở lại.");
  };

  const beginImageImport = (key: string) => {
    if (busy || imageImports.current.has(key)) return null;
    const request = Symbol();
    imageImports.current.set(key, request);
    setImageImportCount(imageImports.current.size);
    return () => {
      if (imageImports.current.get(key) !== request) return;
      imageImports.current.delete(key);
      setImageImportCount(imageImports.current.size);
    };
  };

  const appendCanvasImages = (slideId: string, images: (CanvasImage | CanvasVideo)[]) => {
    if (!imageImports.current.has(`${occurrenceId}:${slideId}`)) return 0;
    const target = latestSlides.current.find((slide) => slide.slide_id === slideId);
    if (!target || !isFreeSlide(target)) return 0;
    const canvas = canvasOf(target);
    const count = Math.min(images.length, MAX_ELEMENTS - (canvas?.elements.length ?? 0));
    if (count > 0) {
      setSlides((current) => current.map((slide) => {
        if (slide.slide_id !== slideId || !isFreeSlide(slide)) return slide;
        const existing = canvasOf(slide);
        if (!existing) return { ...slide, blocks: [{ type: "CANVAS", background: "#FFFFFF", elements: images.slice(0, count) }] };
        const accepted = images.slice(0, Math.min(count, MAX_ELEMENTS - existing.elements.length));
        if (!accepted.length) return slide;
        return { ...slide, blocks: slide.blocks?.map((block) => block === existing ? { ...existing, elements: [...existing.elements, ...accepted] } : block) };
      }));
    }
    return count;
  };

  /** "Áp dụng màu này cho mọi slide" (Task 21): one background on every FREE slide, ONE history step; block slides stay. */
  const setFreeBackgrounds = (color: string): number => {
    const { slides: next, changed } = withFreeBackground(slides, color);
    if (changed > 0) setSlides(next);
    return changed;
  };

  const duplicateSlide = (slideId: string) => {
    if (slides.length >= 100) return;
    const from = slides.findIndex((slide) => slide.slide_id === slideId);
    if (from < 0) return;
    const localId = `local-${createIdempotencyKey()}`;
    const copy = duplicateSlideContent(slides[from], localId);
    setSlides((current) => [...current.slice(0, from + 1), copy, ...current.slice(from + 1)]);
    setSelectedSlideId(localId);
  };

  /** Puts the drawing guide of a subject into the deck. One guide per lesson: an earlier set is replaced, never stacked. */
  // What the lesson holds when the guide arrives, not when it was asked for.
  const latestDeck = useRef({ slides, busy, occurrenceId, selectedId: "", builtSets });
  latestDeck.current = { slides, busy, occurrenceId, selectedId: selectedSlide?.slide_id ?? "", builtSets };
  const guideLock = useRef(false);
  const addGuideSlides = async (subjectId: string, age: "3_4" | "5_6", saveNow = false) => {
    if (!subjectId || !presentation || busy || guideBusy || guideLock.current) return;
    guideLock.current = true;
    setGuideBusy(true); setError(null); setNotice(null);
    try {
      const built = await teacherPresentationApi.guideSlides(occurrenceId, subjectId, age);
      const now = latestDeck.current;
      if (now.occurrenceId !== occurrenceId) return;
      if (now.busy) { setError("Bài đang được lưu nên chưa thêm bộ slide. Hãy thử lại."); return; }
      // What was already looked up wins, so the click does what the text before it said.
      const known: BuiltSets = { [setKey(subjectId, age)]: built.slides, ...now.builtSets };
      const target = setToReplace(findGuideSets(now.slides, guideSubjects, known), subjectId);
      if (saveNow && target?.subjectId !== subjectId) { setGuideStale(null); setError("Bộ vẽ trong bài đã được sửa nên không tự cập nhật. Cần bản mới thì thêm ở tab Mẫu."); return; }
      const added = built.slides.map(guideSlide);
      const next = placeGuide(now.slides, added, target, now.selectedId);
      const replaced = target !== null;
      if (next.length > MAX_SLIDES) { setError("Bộ slide làm vượt giới hạn 100 slide. Hãy xóa bớt slide trước."); return; }
      if (isDeckTooLarge(next)) { setError(DECK_TOO_LARGE); return; }
      if (buildOperations(presentation.head.slides, next, mediaEdits).length > 50) { setError(OPS_LIMIT); return; }
      const verb = replaced ? "Đã thay bộ hướng dẫn cũ bằng" : "Đã thêm";
      const ops = saveNow && !hasUnsavedEdits && !isStale ? buildOperations(presentation.head.slides, next, {}) : [];
      setSlides(next);
      setSelectedSlideId(added[0]?.slide_id ?? "");
      setGuideStale(null);
      setNotice(`${verb} ${built.slides.length} slide về ${built.name_vi}. Xem lại, chỉnh sửa rồi bấm “Lưu”.`);
      if (ops.length > 0 && ops.length <= 50) {
        const wasReady = presentation.ready_revision_no !== null && presentation.ready_revision_no === presentation.head_revision_no;
        setGuideBusy(false);
        if (await commitOperations(ops, wasReady)) setNotice(`${verb} ${built.slides.length} slide về ${built.name_vi} và đã lưu${wasReady ? ", bản sẵn sàng cũng đã được cập nhật" : ""}.`);
      }
    } catch (cause) {
      setError(safePresentationError(cause));
    } finally { guideLock.current = false; setGuideBusy(false); }
  };

  const moveSlideTo = (slideId: string, toIndex: number) => {
    setSlides((current) => {
      const from = current.findIndex((slide) => slide.slide_id === slideId);
      if (from < 0 || toIndex < 0 || toIndex >= current.length || toIndex === from) return current;
      const next = [...current];
      const [moved] = next.splice(from, 1);
      next.splice(toIndex, 0, moved);
      return next;
    });
  };

  /**
   * Puts a whole lesson deck in as ONE undo step: appended after the last slide, or in place of every slide.
   * Refused, with nothing changed, when it would pass 100 slides, 50 operations in the next save, or 1 MiB: the
   * reason is returned so the dialog shows it inline and stays open with the teacher's topic and theme.
   */
  const insertDeck = (pick: Pick<DeckPick, "slides" | "mode"> & { notes?: string[] }, afterId: string | null = null, titles: string[] = [], insertIndex?: number): string | null => {
    if (!presentation || pick.slides.length === 0) return null;
    const replace = pick.mode === "replace" && slides.length > 0;
    const base = replace ? [] : slides;
    if (base.length + pick.slides.length > MAX_SLIDES) return DECK_FULL;
    const added: DeckSlide[] = pick.slides.map((canvas, index) => ({
      slide_id: `local-${createIdempotencyKey()}`, position: base.length + index + 1, title: titles[index] || deckSlideName(canvas), body_text: "",
      media: null, media_state: null, layout: "FREE", blocks: [freshCanvas(canvas)], notes: pick.notes?.[index],
    }));
    const afterIndex = afterId === null ? -1 : base.findIndex((slide) => slide.slide_id === afterId);
    const at = insertIndex ?? (afterIndex < 0 ? base.length : afterIndex + 1);
    const next = [...base.slice(0, at), ...added, ...base.slice(at)];
    if (buildOperations(presentation.head.slides, next, mediaEdits).length > 50) return replace ? REPLACE_TOO_BIG : OPS_LIMIT;
    if (isDeckTooLarge(next)) return DECK_TOO_LARGE;
    setDeckDialog(null);
    setSlides(next);
    setPlacementChoice(null);
    setSelectedSlideId(added[0].slide_id);
    if (previewMode === "ready") setPreviewMode("head");
    setError(null);
    setNotice(replace ? `Đã thay thế bài bằng ${added.length} slide. Bấm “Hoàn tác” để lấy lại các slide cũ.` : `Đã thêm ${added.length} slide`);
    return null;
  };

  const showSlideClipboardError = (message: string) => {
    setNotice(null);
    setError(message);
  };

  const copySlide = (id: string) => {
    const slide = slides.find(({ slide_id }) => slide_id === id);
    const canvas = slide?.layout === "FREE" ? canvasOf(slide) : null;
    if (!canvas || !slide) {
      showSlideClipboardError("Chỉ có thể sao chép slide tự do bằng bộ nhớ tạm.");
      return;
    }
    const result = copySlides([canvas], [slide.title], occurrenceId);
    if (!result.ok) showSlideClipboardError(CLIPBOARD_MESSAGES[result.reason]);
    else { setError(null); setNotice("Đã sao chép slide. Chọn một slide ở bài đích rồi bấm Ctrl+V."); }
  };

  const pasteSlide = (afterId: string) => {
    const result = readSlides();
    if (!result.ok) { showSlideClipboardError(CLIPBOARD_MESSAGES[result.reason]); return; }
    if (result.occurrenceId !== occurrenceId && result.slides.some(({ elements }) =>
      elements.some((element) => element.type === "IMAGE" && element.asset_ref))) {
      showSlideClipboardError("Ảnh tải lên chỉ dùng được trong buổi dạy gốc. Hãy chọn ảnh thư viện để sao chép slide sang buổi khác.");
      return;
    }
    const refusal = insertDeck({ slides: result.slides, mode: "append" }, afterId, result.titles);
    if (refusal) showSlideClipboardError(refusal);
  };

  /** Chosen slides of one guide, after the current slide, as one undo step. */
  const addGuideSlidePicks = (built: BuiltSlide[]) => {
    const added = built.map(guideSlide);
    const refusal = insertDeck({ slides: added.map((slide) => canvasOf(slide)!), mode: "append", notes: added.map((slide) => slide.notes ?? "") },
      selectedSlide?.slide_id ?? null, added.map((slide) => slide.title));
    if (!refusal) collapseCompactLibrary();
    return refusal;
  };

  const applyLesson = (pick: LessonPick) => {
    const refusal = insertDeck({ slides: pick.slides, mode: "append", notes: pick.notes }, pick.afterId);
    if (!refusal) collapseCompactLibrary();
    return refusal;
  };

  const addSlide = (choice: TemplateChoice = { kind: "BLOCKS" }, after: string | null = addAfterId, insertIndex?: number) => {
    if (choice.kind === "DECK") {
      const refusal = insertDeck(choice.pick);
      if (refusal) { setNotice(null); setError(refusal); }
      return;
    }
    if (slides.length >= 100) return;
    const localId = `local-${createIdempotencyKey()}`;
    const slide: DeckSlide = choice.kind === "FREE"
      ? { slide_id: localId, position: slides.length + 1, title: "", body_text: "", media: null, media_state: null, layout: "FREE", blocks: [choice.canvas] }
      : { slide_id: localId, position: slides.length + 1, title: "", body_text: "", media: null, media_state: null };
    setAddAfterId(null);
    setSlides((current) => {
      if (insertIndex !== undefined) return [...current.slice(0, insertIndex), slide, ...current.slice(insertIndex)];
      const at = after === null ? -1 : current.findIndex((item) => item.slide_id === after);
      return at < 0 ? [...current, slide] : [...current.slice(0, at + 1), slide, ...current.slice(at + 1)];
    });
    setSelectedSlideId(localId);
    if (previewMode === "ready") setPreviewMode("head");
  };

  /** "+" in the filmstrip: an empty slide to drag things onto, no list to scroll through first. */
  const addBlankSlide = (afterId: string | null) => addSlide({ kind: "FREE", canvas: { type: "CANVAS", background: "#FFFFFF", elements: [] } }, afterId);

  const dropSlideCard = (card: SlideCard, index: number) => {
    if (card.kind === "LESSON") {
      const refusal = insertDeck({ slides: card.pick.slides, mode: "append", notes: card.pick.notes }, null, [], index);
      if (refusal) showSlideClipboardError(refusal);
    } else {
      if (slides.length >= MAX_SLIDES) { showSlideClipboardError(DECK_FULL); return; }
      addSlide(card.choice, null, index);
    }
  };

  const removeSlide = (slideId: string) => {
    if (slides.length <= 1) return;
    setSlides((current) => current.filter((slide) => slide.slide_id !== slideId));
    setMediaEdits((current) => { const next = { ...current }; delete next[slideId]; return next; });
    // The slide that takes its place (the next one, or the previous one at the end) becomes the current slide.
    const at = slides.findIndex((slide) => slide.slide_id === slideId);
    if (selectedSlide?.slide_id === slideId) setSelectedSlideId((slides[at + 1] ?? slides[at - 1])?.slide_id ?? "");
  };

  /** The editor of one slide: the canvas editor for a FREE slide, the block editor otherwise (page card or full screen). */
  const renderEditor = (slide: DeckSlide) => isFreeSlide(slide) ? (
    <Suspense fallback={canvasLoading}>
      <CanvasSlideEditor
        key={slide.slide_id}
        slide={slide}
        occurrenceId={occurrenceId}
        referencePhotoId={referencePhotoId}
        disabled={busy}
        onChange={(patch, mergeKey) => editOnSlide(slide.slide_id, patch, mergeKey)}
        onBackgroundAll={setFreeBackgrounds}
        usedFonts={usedFonts}
        usedColours={usedColours}
        panelAddRef={panelAddRef}
        pendingDrawing={guideDrawing.pending?.slideId === slide.slide_id ? guideDrawing.pending.box : undefined}
        onIntakeChange={setImageIntake}
        onSelectionCount={(count) => { selectedCount.current = count; }}
        showTitle={false}
        onOpenUploads={() => showPanel("uploads")}
        beginImageImport={() => beginImageImport(`${occurrenceId}:${slide.slide_id}`)}
        onImportImages={(images) => appendCanvasImages(slide.slide_id, images)}
        layout="fill"
      />
    </Suspense>
  ) : (
    <SlideCanvasEditor
      key={slide.slide_id}
      slide={slide}
      slideKey={slide.slide_id}
      referencePhotoId={referencePhotoId}
      disabled={busy}
      hasMedia={Boolean(slide.media) || Boolean(mediaEdits[slide.slide_id])}
      onChange={(patch, mergeKey) => editOnSlide(slide.slide_id, patch, mergeKey)}
      toolbarHost={blockToolbar}
      onChangeMedia={import.meta.env.VITE_SLIDE_MEDIA_TOOLS === "1" ? () => setTool("media") : undefined}
    />
  );
  // The page's messages, shown in the full-screen editor while it covers the page.
  const dismiss = (clear: () => void) => <button type="button" className="ed-shell-msg__close" aria-label="Đóng thông báo" title="Đóng thông báo" onClick={clear}><X size={16} aria-hidden="true" /></button>;
  const shellMessages = shellOpen && (loading || guideStale || error || warning || notice || restorable || operations.length >= 40 || deckTooLarge || (isStale && !repin)) ? <>
    {loading && <p className="ed-shell-msg ed-shell-msg--info" role="status">Đang tải bản trình bày…</p>}
    {guideStale && <div data-tone="warning" className="ed-shell-msg ed-shell-msg--warning" role="status">
      <span>Bộ hướng dẫn có phiên bản mới. Cập nhật sẽ thay bộ cũ, chỗ đã sửa trong đó sẽ mất.</span>
      <Button type="button" disabled={busy || guideBusy} onClick={() => void addGuideSlides(guideStale.subjectId, guideStale.age, true)}>Cập nhật bản mới và lưu</Button>
    </div>}
    {error && <div className="ed-shell-msg ed-shell-msg--danger" role="alert"><span className="ed-shell-msg__text">{error}</span>{dismiss(() => setError(null))}</div>}
    {warning && <div data-tone="warning" className="ed-shell-msg ed-shell-msg--warning" role="status"><span className="ed-shell-msg__text">{warning}</span>{dismiss(() => setWarning(null))}</div>}
    {notice && <div {...noticeHold} data-tone="success" className="ed-shell-msg ed-shell-msg--success" role="status"><span className="ed-shell-msg__text">{notice}</span>{dismiss(() => setNotice(null))}</div>}
    {restorable && <div className="ed-shell-msg ed-shell-msg--info" role="status">
      <span><strong>Có chỉnh sửa chưa lưu từ {new Date(restorable.savedAt).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })}.</strong>{" "}
        {restorable.olderVersion ? "Máy chủ đã có phiên bản mới. Khôi phục sẽ thay nội dung trong trình soạn thảo bằng bản cục bộ. Hãy kiểm tra trước khi lưu." : "Lần trước bạn rời trang trước khi lưu."}
      </span>
      <button type="button" className="ed-shell-btn ed-shell-btn--primary" onClick={restoreLocalDraft}>Khôi phục</button>
      <button type="button" className="ed-shell-btn" onClick={() => { clearLocalDraft(); setRestorable(null); }}>Bỏ</button>
    </div>}
    {operations.length >= 40 && <p data-tone="warning" className="ed-shell-msg ed-shell-msg--warning" role="status">
      {operations.length <= 50 ? `${operations.length} / 50 thao tác` : OPS_LIMIT}
    </p>}
    {deckTooLarge && <p data-tone="warning" className="ed-shell-msg ed-shell-msg--warning" role="status">{DECK_TOO_LARGE}</p>}
    {isStale && !repin && <p data-tone="warning" className="ed-shell-msg ed-shell-msg--warning" role="status">Nguồn đã thay đổi. Mở Phiên bản và ghi chú để ghim kế hoạch hiện tại.</p>}
  </> : null;

  const decisionDraft = draft?.state === "PENDING_REVIEW";
  const draftMediaId = draft?.state === "ACCEPTED" ? draft.svg_draft_id : "";
  const closeInspector = () => {
    setTool(null);
    document.querySelector<HTMLElement>('[data-testid="editor-tools-toggle"]')?.focus({ preventScroll: true });
  };
  const openInspector = (id: ToolTab) => {
    setTool(id);
  };
  const renderInspector = (open: (button?: HTMLElement | null) => void) => tool === null ? null : (
        <aside data-testid="editor-inspector" className="ed-shell-inspector" aria-label="Công cụ soạn slide" tabIndex={-1} ref={inspectorRef} onKeyDown={(event) => {
          if (event.key === "Escape" && !event.defaultPrevented && !event.nativeEvent.isComposing) {
            event.preventDefault();
            event.stopPropagation();
            closeInspector();
          }
        }}>
          <div className="ed-shell-inspector-head">
            <strong>Công cụ soạn slide</strong>
            <button type="button" className="ed-shell-iconbtn" aria-label="Đóng bảng công cụ" onClick={closeInspector}><X size={18} aria-hidden="true" /></button>
          </div>
          <div className="tsl-tabs" role="tablist" aria-label="Các tab công cụ soạn slide">
            {menuTabs().map((item) => <button key={item.id} type="button" role="tab" id={`tsl-tab-${item.id}`} aria-controls={`tsl-pane-${item.id}`} aria-selected={tool === item.id} onClick={() => openInspector(item.id)}>
              {item.id === "content" ? <Pencil size={15} aria-hidden="true" /> : item.id === "media" ? <ImageIcon size={15} aria-hidden="true" /> : <Sparkles size={15} aria-hidden="true" />}{item.label}
            </button>)}
          </div>
        <div className="tsl-pane" role="tabpanel" id="tsl-pane-content" aria-labelledby="tsl-tab-content" data-active={tool === "content" || undefined}>
        <section className="tsl-pane-body teacher-slide-editor" aria-label="Chỉnh sửa slide">
          <div className="tp-form-column">
            <p className="ed-notes-help">Ghi chú chỉ giáo viên thấy. Khi bài đã xong, bấm “Đánh dấu sẵn sàng” để dùng khi dạy.</p>
            <div className="s2l-section-heading"><h2>Chỉnh sửa bản nháp</h2>{operations.length >= 40 && <span className="tp-value-chip">{operations.length} / 50 thao tác</span>}</div>
            {isStale && <label className="cozy-form-checkbox-card"><input type="checkbox" checked={repin} onChange={(event) => setRepin(event.target.checked)} /><span>Ghim phiên bản kế hoạch hiện tại khi tạo bản nháp mới</span></label>}
            {presentation && <p className="tw-meta">
              <span>Phiên bản {presentation.revision}{occurrence?.scheduled_date ? ` · ${formatDateDdMmYyyy(occurrence.scheduled_date)}` : ""}</span>
              <span aria-hidden="true"> · </span>
              <span>{presentation.presentable ? "Có thể trình bày" : "Chưa sẵn sàng"}</span>
            </p>}
            {isStale && presentation?.stale_reasons.length ? <p className="tw-meta">{presentation.stale_reasons.map(staleReasonLabel).join(", ")}</p> : null}
            <FormActionBar>
              <Button type="button" disabled={busy || imageImportCount > 0 || hasUnsavedEdits} onClick={() => setReload((value) => value + 1)}>Tải lại</Button>
              <Button type="button" disabled={!readyRevision || busy || loading} onClick={(event) => { setPreviewMode("ready"); setPreviewIndex(0); open(event.currentTarget); }}>Xem bản sẵn sàng</Button>
              <Button type="button" disabled={busy || imageImportCount > 0 || presentation?.head.state !== "DRAFT" || isStale} onClick={() => void readyHead()}>Đánh dấu sẵn sàng</Button>
            </FormActionBar>
            {selectedSlide && (
              <FormField label="Ghi chú cho giáo viên (không hiện khi trình chiếu)" htmlFor="slide-notes">
                <textarea id="slide-notes" className="cozy-textarea" maxLength={1000} rows={4} value={selectedSlide.notes ?? ""} disabled={busy} onChange={(event) => updateContent(selectedSlide.slide_id, { notes: event.target.value })} />
              </FormField>
            )}
          </div>
        </section>
        </div>
        <div className="tsl-pane" role="tabpanel" id="tsl-pane-media" aria-labelledby="tsl-tab-media" data-active={tool === "media" || undefined}>
        <section className="tsl-pane-body" aria-label="Đính kèm hình ảnh minh họa">
          <div className="tp-form-column">
            <h2><ImageIcon size={18} aria-hidden="true" /> Hình ảnh cho slide đang chọn</h2>
            <div className="cozy-form-grid">
              <FormField className="cozy-span-2" label="Slide" htmlFor="slide-media-target">
                <Select id="slide-media-target" value={selectedSlide?.slide_id ?? ""} onChange={(event) => chooseSlide(event.target.value)}>
                  {slides.map((slide, index) => <option key={slide.slide_id} value={slide.slide_id}>Slide {index + 1}</option>)}
                </Select>
              </FormField>
              <FormField className="cozy-span-2" label="Loại nội dung" htmlFor="slide-media-kind">
                <Select id="slide-media-kind" value={mediaKind} onChange={(event) => {
                  const nextKind = event.target.value as typeof mediaKind;
                  if (nextKind === "SVG_CATALOG" && mediaKind !== "SVG_CATALOG") { setCatalogLoaded(false); setCatalogReadUnavailable(false); }
                  setMediaKind(nextKind);
                }}>
                  <option value="IMAGE">Ảnh tải lên</option>
                  <option value="SVG_CATALOG">Danh mục SVG</option>
                  <option value="SVG_AI">SVG gợi ý AI</option>
                  <option value="VIDEO_EMBED">YouTube / Vimeo</option>
                </Select>
              </FormField>
              <FormField className="cozy-span-2" label="Vị trí" htmlFor="slide-media-placement">
                <Select id="slide-media-placement" value={placement} onChange={(event) => {
                  if (!selectedSlide) return;
                  setPlacementChoice({ slideId: selectedSlide.slide_id, value: event.target.value as typeof placement, sourcePlacement: selectedMediaPlacement, sourcePresentation: presentation });
                }}>
                  <option value="FULL">Toàn slide</option>
                  <option value="LEFT">Bên trái</option>
                  <option value="RIGHT">Bên phải</option>
                </Select>
              </FormField>
            </div>
            {isFreeSlide(selectedSlide) && <p className="s2l-note">Slide tự do: thêm ảnh hoặc video bằng thanh “Thêm vào slide” ngay trên slide.</p>}
            {mediaKind === "IMAGE" && <div className="cozy-form-stack">
              <div className="teacher-file-field">
                <span id="presentation-image-label" className="cozy-form-label">Ảnh JPEG, PNG hoặc WebP</span>
                <label className="teacher-file-picker" htmlFor="presentation-image">
                  <span className="teacher-file-picker-button"><Upload size={16} aria-hidden="true" /> Chọn tệp</span>
                  <span className="teacher-file-picker-name">{imageFile?.name ?? "Chưa chọn tệp"}</span>
                  <input id="presentation-image" className="teacher-file-picker-input" type="file" accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp" aria-labelledby="presentation-image-label" disabled={uploading || busy} onChange={(event) => { const file = event.target.files?.[0] ?? null; setImageFile(file); setAssetRef(""); uploadKeys.current = null; }} />
                </label>
                <p className="cozy-form-hint">Dung lượng tối đa 20 MiB.</p>
              </div>
              <FormActionBar>
                <Button type="button" variant="secondary" disabled={!imageFile || uploading || busy} onClick={() => void uploadImage()}>{uploading ? `Đang tải ${uploadProgress ?? 0}%…` : "Tải ảnh lên"}</Button>
              </FormActionBar>
              {assetRef && <p className="s2l-note" role="status">Ảnh đã tải lên, sẵn sàng để đính kèm.</p>}
              {assetRef && <p className="cozy-form-hint">{imageNextStep}</p>}
            </div>}
            {mediaKind === "SVG_CATALOG" && <div className="cozy-form-grid">
              <FormField className="cozy-span-3" label="Danh mục SVG" htmlFor="slide-catalog-select" help={catalogLoading ? "Đang tải danh mục SVG…" : catalogUnavailable ? "Danh mục chưa thể tải. Có thể nhập mã SVG đã biết." : undefined}>
                <Select id="slide-catalog-select" value={catalogEntries.some((entry) => entry.id === catalogId) ? catalogId : ""} disabled={catalogLoading} onChange={(event) => setCatalogId(event.target.value)}>
                  <option value="">Chọn SVG đang hoạt động</option>
                  {catalogEntries.map((entry) => <option key={entry.id} value={entry.id}>{entry.title}</option>)}
                </Select>
              </FormField>
              {!catalogLoading && catalogEntries.length === 0 && <p className="s2l-note">Chỉ SVG đã được duyệt xuất hiện ở đây. Hãy gửi duyệt hình của trường trong Danh mục SVG.</p>}
              <FormField className="cozy-span-3" label="Mã SVG trong danh mục" htmlFor="slide-catalog-id">
                <input id="slide-catalog-id" className="cozy-input" value={catalogId} maxLength={128} onChange={(event) => setCatalogId(event.target.value)} />
              </FormField>
            </div>}
            {mediaKind === "SVG_AI" && <p className="s2l-note">{draftMediaId ? "SVG đã được chấp nhận: sẵn sàng để đính kèm." : "Hãy yêu cầu một bản SVG, xem trước rồi chấp nhận trước khi đính kèm."}</p>}
            {mediaKind === "VIDEO_EMBED" && <FormField label="Liên kết YouTube hoặc Vimeo" htmlFor="slide-video-url"><input id="slide-video-url" className="cozy-input" type="url" maxLength={2048} value={videoUrl} onChange={(event) => setVideoUrl(event.target.value)} /></FormField>}
            {mediaKind !== "VIDEO_EMBED" && <FormField label="Mô tả hình ảnh" htmlFor="slide-media-alt"><input id="slide-media-alt" className="cozy-input" maxLength={300} value={altText} onChange={(event) => setAltText(event.target.value)} /></FormField>}
            <FormActionBar className="tp-slide-media-actions">
              <Button type="button" variant="secondary" disabled={busy || !selectedSlide || selectedSlide.slide_id.startsWith("local-") || selectedMediaEdit === null || (!selectedSlide.media && !selectedMediaEdit)} onClick={removeSelectedMedia}>Gỡ hình ảnh</Button>
              <Button type="button" variant="secondary" disabled={busy || !selectedSlide || selectedSlide.slide_id.startsWith("local-") || selectedMediaEdit === null || (!selectedSlide.media && !selectedMediaEdit) || selectedMediaPlacement === placement} onClick={repositionCurrentMedia}>Cập nhật vị trí hiện tại</Button>
              <Button type="button" variant="primary" disabled={busy || uploading || !selectedSlide || isFreeSlide(selectedSlide) || selectedSlide.slide_id.startsWith("local-") || (mediaKind !== "VIDEO_EMBED" && !altText.trim()) || (mediaKind === "IMAGE" && !assetRef) || (mediaKind === "SVG_CATALOG" && !catalogId.trim()) || (mediaKind === "SVG_AI" && !draftMediaId) || (mediaKind === "VIDEO_EMBED" && !videoUrl.trim())} onClick={attachMedia}>Đính kèm vào bản nháp</Button>
              {selectedMediaActionStatus && <p className="tp-slide-media-status" role="status" aria-live="polite">{selectedMediaActionStatus}</p>}
            </FormActionBar>
          </div>
        </section>

        </div>
        <div className="tsl-pane" role="tabpanel" id="tsl-pane-svg" aria-labelledby="tsl-tab-svg" data-active={tool === "svg" || undefined}>
        <section className="tsl-pane-body" aria-label="Bản SVG minh họa do AI tạo">
          <div className="tp-form-column">
            <h2>SVG minh họa · chỉ tạo khi bạn yêu cầu</h2>
            <p className="tw-sub">Yêu cầu chỉ dùng tiêu đề hoạt động trong kế hoạch và chủ thể bạn nhập.</p>
            <div className="cozy-form-grid">
              <FormField className="cozy-span-3" label="Hoạt động trong kế hoạch" htmlFor="svg-plan-activity">
                <Select id="svg-plan-activity" value={planActivityId} onChange={(event) => setPlanActivityId(event.target.value)}>
                  <option value="">Chọn hoạt động</option>
                  {selectedPlanActivities.map((activity) => <option key={activity.plan_activity_id} value={activity.plan_activity_id!}>{activity.title}</option>)}
                </Select>
              </FormField>
              <FormField className="cozy-span-3" label="Chủ thể" htmlFor="svg-subject">
                <input id="svg-subject" className="cozy-input" maxLength={80} value={subjectText} onChange={(event) => setSubjectText(event.target.value)} placeholder="Ví dụ: con mèo" />
              </FormField>
            </div>
            {!selectedPlanActivities.length && <p className="s2l-note">Kế hoạch hiện tại chưa có hoạt động để tạo SVG.</p>}
            <FormActionBar>
              <Button type="button" variant="secondary" disabled={busy || svgPending || svgBlocked || cooldownActive || !presentation || !planActivityId || !subjectPattern.test(subjectText)} onClick={requestSvgDraft}>{svgPending ? "Đang tạo bản SVG…" : svgBlocked ? "Đang chờ kết quả…" : cooldownActive ? `Thử lại sau ${svgCooldown} giây` : "Yêu cầu tạo bản SVG"}</Button>
            </FormActionBar>
            {svgPending && <p className="s2l-note" role="status">Đang tạo bản SVG, có thể mất vài phút{svgMinutes > 0 ? ` (đã ${svgMinutes} phút)` : ""}. Bạn có thể rời màn hình và quay lại; không cần bấm lại.</p>}
            {decisionDraft && <div className="s2l-data-card cozy-form-stack" aria-label="Xem trước bản SVG nháp">
              <h3>Bản nháp cần bạn quyết định</h3>
              <img alt="Bản SVG nháp đã được máy chủ làm sạch" src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(draft.preview_svg)}`} style={{ width: "min(100%, 24rem)", maxHeight: "20rem" }} />
              <p className="tw-meta">Giấy phép {draft.license_id}</p>
              <FormActionBar>
                <Button type="button" variant="secondary" disabled={busy} onClick={() => void decideSvgDraft("DISCARD")}>Bỏ bản nháp</Button>
                <Button type="button" variant="primary" disabled={busy} onClick={() => void decideSvgDraft("ACCEPT")}>Chấp nhận</Button>
              </FormActionBar>
            </div>}
            {draft?.state === "ACCEPTED" && <p className="s2l-note" role="status">Bản SVG đã được chấp nhận. Chọn loại nội dung SVG gợi ý AI để đính kèm.</p>}
            {draft?.state === "DISCARDED" && <p className="s2l-note" role="status">Bản SVG nháp đã được bỏ.</p>}
          </div>
        </section>
        </div>
        </aside>
  );
  const previewStateMeta = previewMode === "ready"
    ? { label: "Sẵn sàng", tone: "success" as const }
    : teacherStatusMeta(presentation?.head.state ?? "DRAFT", "lesson");

  return (
    // While the full-screen editor covers the page, the page behind is hidden from assistive tech and from Tab.
    <div className="s2l-page teacher-workspace teacher-slides-workspace" aria-hidden={shellOpen || undefined} inert={shellOpen || undefined}>
      <PageHeading
        eyebrow="Giáo viên · Buổi dạy"
        title="Trình bày giáo án"
        description="Soạn và trình bày các slide gắn với kế hoạch đã duyệt của buổi dạy. Mỗi lần lưu tạo một phiên bản mới."
        action={<div className="teacher-page-actions"><TeacherBackLink to="/teacher/t04-session-sketch-deck" label="Buổi dạy" /><Button type="button" disabled={loading || busy} onClick={() => setReload((value) => value + 1)}><RefreshCw size={16} aria-hidden="true" />Tải lại</Button></div>}
      />
      {!occurrenceId && <OccurrencePicker description="Chọn buổi dạy để chuẩn bị và trình bày giáo án." />}
      {loading && <Alert>Đang tải buổi dạy và bản trình bày…</Alert>}
      {!shellOpen && error && <Alert role="alert" tone="danger">{error}</Alert>}
      {!shellOpen && notice && <Alert tone="success">{notice}</Alert>}
      {!shellOpen && warning && <Alert tone="warning">{warning}</Alert>}

      {occurrence && !presentation && <div className="teacher-split teacher-slide-setup">
        <section className="teacher-panel" aria-label="Buổi dạy">
          <div className="tw-row tw-between tw-wrap">
            <div>
              <h2>{occurrence.title}</h2>
              <p className="tw-sub">{occurrence.scheduled_date ? formatDateDdMmYyyy(occurrence.scheduled_date) : "Chưa đặt ngày"}</p>
            </div>
            <StatusBadge tone={teacherStatusMeta(occurrence.state, "session").tone} dot>{occurrenceStateLabel[occurrence.state]}</StatusBadge>
          </div>
          {!occurrence.approved_plan && <p className="s2l-alert">Cần có kế hoạch đã duyệt trước khi tạo trình bày.</p>}
          {occurrence.approved_plan && <p>Kế hoạch đã duyệt · Phiên bản {occurrence.approved_plan.revision_no}</p>}
        </section>

        {!loading && !error && <section className="teacher-panel" aria-label="Tạo trình bày">
          <h2>Tạo bản trình bày</h2>
          <p>Mỗi buổi dạy có một bộ slide trình bày. Bản tạo từ hoạt động sẽ lấy các hoạt động của kế hoạch đã duyệt.</p>
          <FormActionBar hint={!occurrence.approved_plan ? "Cần xác nhận kế hoạch của buổi dạy trước khi tạo trình bày." : undefined}>
            <Button type="button" variant="secondary" disabled={busy || !occurrence.approved_plan} onClick={() => void createPresentation("BLANK")}>Tạo slide trống</Button>
            <Button type="button" variant="primary" disabled={busy || !occurrence.approved_plan} onClick={() => void createPresentation("PLAN_ACTIVITIES")}>Tạo từ hoạt động kế hoạch</Button>
          </FormActionBar>
        </section>}
      </div>}

      {presentation && <>
        {deckDialog && createPortal(
          <Suspense fallback={<div className="ed-canvas-gallery-loading" role="status">Đang tải bài học có sẵn…</div>}>
            <DeckDialog
              initialDeckId={deckDialog.initialDeckId}
              canReplace={slides.length > 0}
              slideCount={slides.length}
              savedSlideCount={presentation.head.slides.length}
              onPick={insertDeck}
              onClose={() => setDeckDialog(null)}
            />
          </Suspense>,
          document.body,
        )}
        <SlidePresenter
          revisionLabel={previewMode === "ready" && readyRevision ? "Bản sẵn sàng" : "Bản nháp"}
          slideIndex={shownIndex}
          slideCount={previewSlides.length}
          onPrevious={() => showPreviewSlide(shownIndex - 1)}
          onNext={() => showPreviewSlide(shownIndex + 1)}
        >
          {({ isPresenting, open }) => (<>
            {isPresenting && previewSlide && (
              <section className="s2l-data-card cozy-form-stack tp-slide-presenter-content" aria-label="Xem trước slide">
                <div className={`tp-slide-preview-canvas tp-slide-presenter-canvas${isFreeSlide(previewSlide) ? " is-free" : ""}${previewSlide.media ? " has-media" : ""}${previewSlide.media?.kind === "VIDEO_EMBED" ? " has-video" : ""}${previewSlide.layout === "DRAW_STEPS" ? " has-draw" : ""}`}>
                  <StatusBadge tone={previewStateMeta.tone} size="sm" dot>Slide {shownIndex + 1} / {previewSlides.length} · {previewStateMeta.label}</StatusBadge>
                  {isFreeSlide(previewSlide) ? (
                    <Suspense fallback={canvasLoading}>
                      <CanvasSlideView key={previewSlide.slide_id} slide={previewSlide} occurrenceId={occurrenceId} referencePhotoId={referencePhotoId} />
                    </Suspense>
                  ) : <>
                    {previewSlide.title && <h3 className="tp-slide-preview-title">{previewSlide.title}</h3>}
                    {previewSlide.blocks?.length
                      ? <SlideBlocksView key={previewSlide.slide_id} layout={previewSlide.layout} blocks={previewSlide.blocks} referencePhotoId={referencePhotoId} />
                      : previewSlide.body_text && <p className="tp-slide-preview-body">{previewSlide.body_text}</p>}
                    <MediaPreview occurrenceId={occurrenceId} media={previewSlide.media} draft={draft} catalogEntries={previewCatalogEntries} catalogLoading={catalogLoading} catalogUnavailable={catalogUnavailable} isPresentation />
                  </>}
                </div>
              </section>
            )}
            <EditorShell
              exitRoute
              title={occurrence?.title ?? "Trình bày buổi dạy"}
              slideLabel={selectedSlide ? `Slide ${selectedIndex + 1} / ${slides.length}` : "Chưa có slide"}
              onClose={() => {
                if (hasUnsavedEdits) storeLocalDraft();
                navigate("/teacher/t04-session-sketch-deck", { replace: true });
              }}
              saving={busy}
              dirty={hasUnsavedEdits}
              saveDisabled={saveDisabled}
              onSave={saveRevision}
              onKeyDown={saveFromKeyboard}
              onPresent={(button) => { setPreviewMode("head"); open(button); }}
              presentDisabled={slides.length === 0}
              tools={selectedSlide && isFreeSlide(selectedSlide) ? [...menuTabs(), { id: "keys", label: "Phím tắt" }] : menuTabs()}
              onTool={(id) => {
                if (isToolTab(id)) openInspector(id);
                else if (id === "keys") document.querySelector<HTMLButtonElement>('[data-testid="editor-shortcuts-toggle"]')?.click();
              }}
              onUndo={history.undo}
              onRedo={history.redo}
              canUndo={history.canUndo}
              canRedo={history.canRedo}
              hidden={isPresenting}
              messages={shellMessages}
              leftPanel={<AddPanel tab={panelTab} onTab={(tab) => { setPanelTab(tab); if (tab !== "lessons") setAddAfterId(null); }} open={catalogOpen}
                onToggle={() => setCatalogOpen((current) => !current)} occurrenceId={occurrenceId} referencePhotoId={referencePhotoId}
                canAdd={Boolean(selectedSlide && isFreeSlide(selectedSlide) && (canvasOf(selectedSlide)?.elements.length ?? 0) < MAX_ELEMENTS)}
                disabled={busy || Boolean(deckDialog)}
                intake={imageIntake}
                blockMode={Boolean(selectedSlide && !isFreeSlide(selectedSlide))} onFreeUp={selectedSlide && !isFreeSlide(selectedSlide) && canConvert(selectedSlide) ? () => freeUp(selectedSlide) : undefined}
                guide={{ subjects: guideSubjects, loading: guideDrawing.loading, preload: guideDrawing.preload, pick: guideDrawing.pick, drop: guideDrawing.drop }}
                activities={{ subjects: guideSubjects, loading: guideDrawing.loading, has: guideDrawing.hasActivity, drop: guideDrawing.dropActivity }}
                sets={{
                  occurrenceId, subjects: guideSubjects, busy: busy || guideBusy,
                  plan: (subjectId) => {
                    if (checkingSets) return { kind: "checking" };
                    const target = setToReplace(guideRuns, subjectId);
                    return target ? { kind: "replace", name: target.name, count: target.to - target.from } : { kind: "add" };
                  },
                  addAll: (subjectId, age) => { void addGuideSlides(subjectId, age).then(collapseCompactLibrary); },
                  addSlides: addGuideSlidePicks,
                }}
                afterSlide={selectedSlide ? { id: selectedSlide.slide_id, number: selectedIndex + 1 } : undefined}
                onAddItem={(item) => panelAddRef.current?.(item) ?? false}
                onAddSlideCard={(card) => {
                  if (card.kind === "LESSON") return applyLesson(card.pick) ?? undefined;
                  // A blank free slide takes the layout itself, as it takes a drawing.
                  if (card.choice.kind === "FREE" && card.choice.canvas.elements.length && !addAfterId && selectedSlide && isEmptyFree(selectedSlide)) editOnSlide(selectedSlide.slide_id, { blocks: [card.choice.canvas] });
                  else addSlide(card.choice, addAfterId ?? selectedSlide?.slide_id ?? null);
                  collapseCompactLibrary();
                }} />}
              inspector={renderInspector(open)}
              filmstrip={<Filmstrip onCopy={copySlide} onPaste={pasteSlide} slides={slides} selectedId={selectedSlide?.slide_id ?? ""} occurrenceId={occurrenceId} onSelect={chooseSlide} onAdd={addBlankSlide} onDuplicate={duplicateSlide} onDelete={removeSlide} onMove={moveSlideTo} onRename={(id, title) => editOnSlide(id, { title })} onDropCard={dropSlideCard} disabled={busy} elementSelected={() => selectedCount.current > 0} />}
            >
              {isPresenting ? null : !selectedSlide ? (
                <section className="ed-deck-empty ed-shell-empty" aria-label="Bắt đầu với bài học có sẵn">
                  <h2>Bài chưa có slide</h2>
                  <Button type="button" variant="primary" disabled={busy} onClick={() => showPanel("lessons")}>Bài mẫu</Button>
                  <ul>
                    {LESSON_DECKS.map((item) => (
                      <li key={item.id}>
                        <button type="button" className="ed-deck-card" aria-label={`${item.name} · ${item.slideCount} slide`} disabled={busy} onClick={() => setDeckDialog({ initialDeckId: item.id })}>
                          <span className="ed-deck-card__top"><strong>{item.name}</strong><span className="ed-deck-pill">{item.slideCount} slide</span></span>
                          <span className="ed-deck-card__desc">{item.description}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : isFreeSlide(selectedSlide) ? renderEditor(selectedSlide) : (
                <>
                <div className="ed-block-bar" role="toolbar" aria-label="Công cụ slide chữ">
                  {canConvert(selectedSlide) && <button type="button" className="ed-block-free" disabled={busy} onClick={() => freeUp(selectedSlide)}>Kéo thả và sửa slide này</button>}
                  <details className="ed-block-add">
                    <summary>+ Thêm khối</summary>
                    <div ref={setBlockToolbar} />
                  </details>
                </div>
                <StatusPortal><div className="ed-block-bar__zoom" role="group" aria-label="Thu phóng slide chữ">
                    <button type="button" aria-label="Thu nhỏ" title="Thu nhỏ (Ctrl + lăn chuột xuống)" disabled={blockZoom <= 0.5} onClick={() => zoomBlock(blockZoom - 0.1)}>−</button>
                    <output aria-live="off">{Math.round(blockZoom * 100)}%</output>
                    <button type="button" aria-label="Phóng to" title="Phóng to (Ctrl + lăn chuột lên)" disabled={blockZoom >= 2} onClick={() => zoomBlock(blockZoom + 0.1)}>+</button>
                    <button type="button" className="ed-block-bar__fit" disabled={blockZoom === 1} onClick={() => setBlockZoom(1)}>Vừa khung</button>
                </div></StatusPortal>
                <div ref={blockWorkRef} className="ed-shell-blockwork">
                  <section className="teacher-slide-preview ed-shell-blockpage" aria-label="Slide đang sửa" onPointerDownCapture={(event) => { if (event.button === 0 && canConvert(selectedSlide)) { event.preventDefault(); freeUp(selectedSlide); } }} style={blockZoom === 1 ? undefined : { zoom: blockZoom }}>
                    <div className={`tp-slide-preview-canvas is-editing${selectedSlide.media ? " has-media" : ""}${selectedSlide.media?.kind === "VIDEO_EMBED" ? " has-video" : ""}${selectedSlide.layout === "DRAW_STEPS" ? " has-draw" : ""}`}>
                      {renderEditor(selectedSlide)}
                      <MediaPreview occurrenceId={occurrenceId} media={selectedSlide.media} draft={draft} catalogEntries={previewCatalogEntries} catalogLoading={catalogLoading} catalogUnavailable={catalogUnavailable} isPresentation={false} />
                    </div>
                  </section>
                </div>
                </>
              )}
            </EditorShell>
          </>)}
        </SlidePresenter>
      </>}
    </div>
  );
}
