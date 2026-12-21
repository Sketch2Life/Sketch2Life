import { Suspense, lazy, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useSearchParams } from "react-router-dom";
import { ArrowDown, ArrowUp, BookOpen, Copy, Image as ImageIcon, Maximize2, Pencil, Plus, Redo2, RefreshCw, Sparkles, Trash2, Undo2, Upload, X } from "lucide-react";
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
import { MAX_SLIDES, SlideRail, duplicateSlideContent } from "../canvas/SlideRail";
import { EditorShell } from "../canvas/EditorShell";
import { Filmstrip, slideName } from "../canvas/Filmstrip";
import { LESSON_DECKS } from "../canvas/canvasDecks";
import { deckSlideName, freshCanvas } from "../canvas/deckInsert";
import { hasClipboard } from "../canvas/canvasEditorMemory";
import { clearCanvasImageCache } from "../canvas/useCanvasImage";
import { PASTE_NEEDS_FREE_NOTICE, isCanvasBlock, type CanvasBlock } from "../canvas/canvasTypes";
import type { DeckPick } from "../canvas/DeckDialog";
import "../canvas/canvas-editor.css";
import { SlideCanvasEditor, type SlideCanvasPatch } from "../components/SlideCanvasEditor";
import { useSlideHistory } from "../components/useSlideHistory";
import { ADDABLE_BLOCKS, BLOCK_LABELS, LAYOUTS, LAYOUT_LABELS, MAX_BLOCKS, blockToText, cleanBlocks, isSlideLayout, newBlock, textToBlock, type SlideBlock, type SlideBlockType, type SlideLayout } from "../../../shared/slides/slideBlocks";
import type { TemplateChoice } from "../canvas/TemplateGallery";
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
const TemplateGallery = lazy(() => import("../canvas/TemplateGallery").then((module) => ({ default: module.TemplateGallery })));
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

function mediaKindLabel(kind: PresentationMedia["kind"]): string {
  if (kind === "IMAGE") return "Ảnh tải lên";
  if (kind === "SVG_CATALOG") return "Danh mục SVG";
  if (kind === "SVG_AI") return "SVG gợi ý AI";
  return "Video nhúng";
}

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
  return { layout: slide.layout && isSlideLayout(slide.layout) ? slide.layout : "TEXT", blocks: cleanBlocks(slide.blocks ?? []), notes: (slide.notes ?? "").trim() };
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

const GUIDE_OPENING = "Hôm nay mình vẽ";
const GUIDE_CLOSING = "Ôn lại";

/** Where the drawing guide sits in a deck: from its opening slide through "Ôn lại". A lesson holds one set only. */
function guideRange(list: readonly DeckSlide[]): [number, number] | null {
  const first = list.findIndex((slide) => slide.layout === "TITLE" && slide.title.startsWith(GUIDE_OPENING));
  if (first < 0) return null;
  const closing = list.findIndex((slide, index) => index > first && slide.title === GUIDE_CLOSING);
  return [first, closing < 0 ? list.length : closing + 1];
}

/** What tells an old guide from the current one: its drawing steps and how many questions carry an answer. */
function guideFingerprint(list: readonly Pick<DeckSlide, "blocks">[]): string {
  return list.flatMap((slide) => (slide.blocks ?? []).flatMap((block) => {
    if (block.type === "DRAW_STEPS") return [`D${block.steps.length}.${block.steps.reduce((sum, step) => sum + step.strokes.length, 0)}`];
    if (block.type === "QUESTIONS") return [`Q${block.items.filter((item) => item.answer).length}/${block.items.length}`];
    return [];
  })).join("|");
}

/** The deck with the built guide in place of the old one (or after the last slide when there is none). */
function deckWithGuide(current: readonly DeckSlide[], built: readonly Pick<DeckSlide, "title" | "body_text" | "layout" | "blocks" | "notes">[]): { slides: DeckSlide[]; replaced: boolean } {
  const added: DeckSlide[] = built.map((slide) => ({
    slide_id: `local-${createIdempotencyKey()}`, position: 0, title: slide.title, body_text: slide.body_text,
    media: null, media_state: null, layout: slide.layout, blocks: slide.blocks, notes: slide.notes,
  }));
  const blank = current.length === 1 && !current[0].title && !current[0].body_text && !current[0].media && !(current[0].blocks ?? []).length;
  const range = blank ? null : guideRange(current);
  const next = blank ? added : range ? [...current.slice(0, range[0]), ...added, ...current.slice(range[1])] : [...current, ...added];
  return { slides: next.map((slide, index) => ({ ...slide, position: index + 1 })), replaced: range !== null };
}

type ToolTab = "content" | "media" | "guide" | "svg";
const TOOL_TABS: { id: ToolTab; label: string }[] = [
  { id: "content", label: "Nội dung" }, { id: "media", label: "Hình ảnh" }, { id: "guide", label: "Hướng dẫn vẽ" }, { id: "svg", label: "SVG AI" },
];
/** The same tabs as offered from the full-screen editor (they open on the page). */
const SHELL_TOOLS: { id: ToolTab; label: string }[] = [
  { id: "content", label: "Ghi chú và thứ tự slide" }, { id: "media", label: "Hình ảnh của slide" }, { id: "guide", label: "Dựng từ hướng dẫn vẽ" }, { id: "svg", label: "SVG minh họa AI" },
];
const isToolTab = (id: string): id is ToolTab => TOOL_TABS.some((tab) => tab.id === id);
/** A success notice in the full-screen editor goes away on its own after this long; warnings and errors stay. */
const NOTICE_MS = 4000;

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
  const [mediaEdits, setMediaEdits] = useState<Record<string, SlideMediaInput | null>>({});
  const [previewMode, setPreviewMode] = useState<PreviewMode>("head");
  const [previewIndex, setPreviewIndex] = useState(0);
  const [draft, setDraft] = useState<PresentationSvgDraft | null>(null);
  const [loading, setLoading] = useState(Boolean(occurrenceId));
  const [busy, setBusy] = useState(false);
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
  const [guideSubject, setGuideSubject] = useState("");
  const [guideAge, setGuideAge] = useState<"3_4" | "5_6">("3_4");
  const [guideBusy, setGuideBusy] = useState(false);
  const [guideStale, setGuideStale] = useState<{ subjectId: string; age: "3_4" | "5_6" } | null>(null);
  const [tool, setTool] = useState<ToolTab>("content");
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
  const [galleryOpen, setGalleryOpen] = useState(false);
  /** The lesson-deck dialog, open with the deck card picked before it opened (if any). */
  const [deckDialog, setDeckDialog] = useState<{ initialDeckId?: string } | null>(null);
  /** Where the gallery's new slide goes: after this slide, or at the end (null). */
  const [addAfterId, setAddAfterId] = useState<string | null>(null);
  // "Thêm slide" (page rail, filmstrip "+") opens the template gallery: its code is fetched once the deck is shown.
  const hasPresentation = presentation !== null;
  useEffect(() => { if (hasPresentation) void import("../canvas/TemplateGallery").catch(() => undefined); }, [hasPresentation]);
  const canEditOnSlide = previewMode === "head" && slides.length > 0;
  /**
   * The full-screen editor (Phase 5). "auto": opens by itself on a FREE slide; "open": stays open on any slide (block
   * slides too) until closed; "closed": the teacher left it, the page editor is used until "Chỉnh sửa toàn màn hình".
   */
  const [shellMode, setShellMode] = useState<"auto" | "open" | "closed">("auto");
  const reopenRef = useRef<HTMLButtonElement>(null);
  /** A page tool picked from full screen: its tab gets focus (and comes into view) once the page is back. */
  const toolFocus = useRef<ToolTab | null>(null);
  const { undo, redo } = history;
  const selectedSlide = slides.find((slide) => slide.slide_id === selectedSlideId) ?? slides[0] ?? null;
  const selectedIsFree = isFreeSlide(selectedSlide);
  const shellOpen = canEditOnSlide && (shellMode === "open" || (shellMode === "auto" && selectedIsFree));
  useEffect(() => { if (shellOpen && shellMode === "auto") setShellMode("open"); }, [shellOpen, shellMode]);
  // In full screen a success notice goes away after a moment (warnings and errors stay until dismissed).
  useEffect(() => {
    if (!shellOpen || !notice) return undefined;
    const timer = setTimeout(() => setNotice((current) => (current === notice ? null : current)), NOTICE_MS);
    return () => clearTimeout(timer);
  }, [shellOpen, notice]);
  // Leaving full screen puts focus on the control that brings it back.
  const wasShellOpen = useRef(shellOpen);
  useEffect(() => {
    if (wasShellOpen.current && !shellOpen) {
      const tab = toolFocus.current ? document.getElementById(`tsl-tab-${toolFocus.current}`) : null;
      toolFocus.current = null;
      if (tab) { tab.focus({ preventScroll: true }); tab.scrollIntoView?.({ block: "nearest" }); }
      else {
        const active = document.activeElement;
        if (!active || active === document.body) reopenRef.current?.focus({ preventScroll: true });
      }
    }
    wasShellOpen.current = shellOpen;
  }, [shellOpen]);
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
  const saveDisabled = busy || operations.length === 0 || operations.length > 50 || deckTooLarge || (Boolean(isStale) && !repin);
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
  const chooseMediaSlide = chooseSlide;
  const imageNextStep = selectedSlide?.slide_id.startsWith("local-")
    ? "Slide mới thêm: hãy lưu bản nháp trước rồi mới gắn ảnh."
    : !altText.trim()
      ? "Nhập “Mô tả hình ảnh” để bật nút đính kèm."
      : "Bấm “Đính kèm vào bản nháp”, rồi “Lưu bản nháp mới” để ảnh vào slide.";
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
      .then((items) => { if (active) { setGuideSubjects(items); setGuideSubject((current) => current || items[0]?.subject_id || ""); } })
      .catch(() => { if (active) setGuideSubjects([]); });
    return () => { active = false; };
  }, [occurrenceId, presentation?.presentation_id]);

  // A guide saved earlier can be older than the guide the system builds now: say so, and offer the update.
  useEffect(() => {
    setGuideStale(null);
    if (!occurrenceId || !presentation || !guideSubjects.length) return undefined;
    const saved = presentation.head.slides;
    const range = guideRange(saved);
    if (!range) return undefined;
    const set = saved.slice(range[0], range[1]);
    const name = set[0].title.slice(GUIDE_OPENING.length).trim();
    const subject = guideSubjects.find((item) => item.name_vi === name);
    if (!subject) return undefined;
    const age = set.some((slide) => slide.title.includes("5–6")) ? "5_6" : "3_4";
    let active = true;
    Promise.resolve().then(() => teacherPresentationApi.guideSlides(occurrenceId, subject.subject_id, age))
      .then((built) => { if (active && built && guideFingerprint(built.slides) !== guideFingerprint(set)) setGuideStale({ subjectId: subject.subject_id, age }); })
      .catch(() => undefined);
    return () => { active = false; };
  }, [occurrenceId, presentation?.presentation_id, presentation?.head_revision_no, guideSubjects]);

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
      if (!(event.ctrlKey || event.metaKey) || event.altKey) return;
      const target = event.target as HTMLElement | null;
      // A free slide's canvas takes Ctrl+Z too; its text fields (the text overlay, the slide name) keep the browser's own undo.
      const inField = Boolean(target && (/^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName) || target.isContentEditable));
      const onCanvas = Boolean(target?.closest?.(".cvs-shell")) && !inField;
      // Anywhere in the full-screen editor (filmstrip, top bar) except its text fields.
      const inShell = Boolean(target?.closest?.(".esh")) && !inField;
      if (target && target !== document.body && !target.closest?.(".sce") && !onCanvas && !inShell) return;
      const key = event.key.toLowerCase();
      if (key === "z" && !event.shiftKey) { event.preventDefault(); undo(); }
      else if ((key === "z" && event.shiftKey) || key === "y") { event.preventDefault(); redo(); }
      // Canvas elements on the clipboard never go into a block slide (that would make a CANVAS block there).
      else if (key === "v" && !inField && !onCanvas && !selectedIsFree && hasClipboard()) { event.preventDefault(); setWarning(PASTE_NEEDS_FREE_NOTICE); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [canEditOnSlide, undo, redo, selectedIsFree]);

  // Unsaved slide edits are kept in this browser, so a closed tab or a reload does not lose them.
  // They are not saved to the server on their own: every server save is a new version, and a lesson keeps at most 50.
  const draftKey = occurrenceId && presentation ? `s2l.slides-draft.${occurrenceId}` : "";
  const [restorable, setRestorable] = useState<{ slides: PresentationRevision["slides"]; savedAt: number } | null>(null);
  const clearLocalDraft = () => { if (draftKey) { try { window.localStorage.removeItem(draftKey); } catch { /* storage unavailable */ } } };
  useEffect(() => {
    setRestorable(null);
    if (!draftKey || !presentation) return;
    try {
      const raw = window.localStorage.getItem(draftKey);
      if (!raw) return;
      const saved = JSON.parse(raw) as { baseRevision?: number; headRevisionNo?: number; savedAt?: number; slides?: unknown[] };
      const same = saved.baseRevision === presentation.revision && saved.headRevisionNo === presentation.head_revision_no && Array.isArray(saved.slides);
      if (same && !saved.slides!.every(isDraftSlide)) {
        window.localStorage.removeItem(draftKey);
        setNotice("Bản chỉnh sửa chưa lưu trong trình duyệt bị lỗi nên đã được bỏ.");
        return;
      }
      if (same && buildOperations(presentation.head.slides, saved.slides as DeckSlide[], {}).length > 0) setRestorable({ slides: saved.slides as DeckSlide[], savedAt: saved.savedAt ?? Date.now() });
      else window.localStorage.removeItem(draftKey);
    } catch { /* unreadable draft: ignore */ }
  }, [draftKey, presentation?.revision, presentation?.head_revision_no]);
  useEffect(() => {
    if (!draftKey || !presentation || !hasUnsavedEdits) return undefined;
    const timer = window.setTimeout(() => {
      try { window.localStorage.setItem(draftKey, JSON.stringify({ baseRevision: presentation.revision, headRevisionNo: presentation.head_revision_no, savedAt: Date.now(), slides })); } catch { /* storage full or unavailable */ }
    }, 1500);
    return () => window.clearTimeout(timer);
  }, [draftKey, presentation, slides, hasUnsavedEdits]);
  useEffect(() => { if (hasUnsavedEdits) setRestorable(null); }, [hasUnsavedEdits]);

  const keyFor = (signature: string) => {
    const key = actionKeys.current.get(signature) ?? createIdempotencyKey();
    actionKeys.current.set(signature, key);
    return key;
  };

  useEffect(() => {
    let active = true;
    if (!occurrenceId) { setLoading(false); return () => { active = false; }; }
    setLoading(true);
    setError(null);
    setPresentation(null);
    setOccurrence(null);
    setPlan(null);
    setReadyRevision(null);
    teacherOccurrenceApi.get(occurrenceId)
      .then(async (result) => {
        if (!result.data) throw new BackendApiError("Không tìm thấy dữ liệu hoặc bạn không có quyền truy cập.", "RESOURCE_NOT_FOUND", 404);
        if (!active) return;
        setOccurrence(result.data);
        if (result.data.approved_plan) {
          const pinnedPlan = await teacherOccurrenceApi.getPlan(occurrenceId, result.data.approved_plan.revision_no);
          if (active && pinnedPlan.data) setPlan(pinnedPlan.data);
        }
        try {
          const current = await teacherPresentationApi.get(occurrenceId);
          if (!active) return;
          setPresentation(current);
          resetSlides(current.head.slides);
          setSelectedSlideId(current.head.slides[0]?.slide_id ?? "");
          if (current.ready_revision_no !== null) {
            const ready = current.ready_revision_no === current.head_revision_no ? current.head : await teacherPresentationApi.getRevision(occurrenceId, current.ready_revision_no);
            if (active) { setReadyRevision(ready); setPreviewMode("ready"); }
          }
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
    if (!presentation || ops.length === 0 || ops.length > 50 || busy) return false;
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
      if (cause instanceof BackendApiError && cause.code === "STALE_REVISION") { actionKeys.current.delete(signature); setReload((value) => value + 1); }
      else if (cause instanceof BackendApiError && cause.status < 500 && cause.status !== 0) actionKeys.current.delete(signature);
      return false;
    } finally { setBusy(false); }
  };
  const saveRevision = () => commitOperations(operations);

  const readyHead = async () => {
    if (!presentation || presentation.head.state !== "DRAFT" || busy) return;
    const signature = JSON.stringify(["ready", occurrenceId, presentation.revision, presentation.head_revision_no]);
    setBusy(true); setError(null); setNotice(null);
    try {
      const next = await teacherPresentationApi.ready(occurrenceId, presentation.head_revision_no, presentation.revision, keyFor(signature));
      actionKeys.current.delete(signature);
      setPresentation(next); resetSlides(next.head.slides); setMediaEdits({}); setReadyRevision(next.head); setPreviewMode("ready"); setRepin(false);
      setNotice("Bản trình bày đã sẵn sàng.");
    } catch (cause) {
      setError(safePresentationError(cause));
      if (cause instanceof BackendApiError && cause.code === "STALE_REVISION") { actionKeys.current.delete(signature); setReload((value) => value + 1); }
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
    setNotice("Nội dung đã chọn. Lưu bản nháp để áp dụng thay đổi.");
  };

  const repositionCurrentMedia = () => {
    if (!selectedSlide || selectedSlide.slide_id.startsWith("local-") || selectedMediaEdit === null) return;
    const mediaToReposition = selectedMediaEdit ?? (selectedSlide.media
      ? { media: mediaInput(selectedSlide.media), placement: selectedSlide.media.placement }
      : null);
    if (!mediaToReposition) return;
    setMediaEdits((current) => ({ ...current, [selectedSlide.slide_id]: { media: mediaToReposition.media, placement } }));
    setNotice("Vị trí hình ảnh đã chọn. Lưu bản nháp để áp dụng thay đổi.");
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
      if (cause instanceof BackendApiError && cause.code === "STALE_REVISION") { actionKeys.current.delete(signature); setReload((value) => value + 1); }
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
  const addGuideSlides = async (subjectId = guideSubject, age = guideAge, saveNow = false) => {
    if (!subjectId || !presentation || busy || guideBusy) return;
    setGuideBusy(true); setError(null); setNotice(null);
    try {
      const built = await teacherPresentationApi.guideSlides(occurrenceId, subjectId, age);
      const { slides: next, replaced } = deckWithGuide(slides, built.slides);
      if (next.length > 100) { setError("Bộ slide làm vượt giới hạn 100 slide. Hãy xóa bớt slide trước."); return; }
      const first = next.findIndex((slide) => slide.layout === "TITLE" && slide.title.startsWith(GUIDE_OPENING));
      const verb = replaced ? "Đã thay bộ hướng dẫn cũ bằng" : "Đã thêm";
      const ops = saveNow && !hasUnsavedEdits && !isStale ? buildOperations(presentation.head.slides, next, {}) : [];
      setSlides(next);
      setSelectedSlideId(next[Math.max(0, first)]?.slide_id ?? "");
      setGuideStale(null);
      setNotice(`${verb} ${built.slides.length} slide về ${built.name_vi}. Mỗi bài chỉ có một bộ hướng dẫn vẽ. Xem lại, chỉnh sửa rồi bấm “Lưu bản nháp mới”.`);
      if (ops.length > 0 && ops.length <= 50) {
        const wasReady = presentation.ready_revision_no !== null && presentation.ready_revision_no === presentation.head_revision_no;
        setGuideBusy(false);
        if (await commitOperations(ops, wasReady)) setNotice(`${verb} ${built.slides.length} slide về ${built.name_vi} và đã lưu${wasReady ? ", bản sẵn sàng cũng đã được cập nhật" : ""}.`);
      }
    } catch (cause) {
      setError(safePresentationError(cause));
    } finally { setGuideBusy(false); }
  };

  const moveSlide = (slideId: string, delta: -1 | 1) => {
    setSlides((current) => {
      const from = current.findIndex((slide) => slide.slide_id === slideId);
      const to = from + delta;
      if (from < 0 || to < 0 || to >= current.length) return current;
      const next = [...current];
      [next[from], next[to]] = [next[to], next[from]];
      return next;
    });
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
  const insertDeck = (pick: DeckPick): string | null => {
    if (!presentation || pick.slides.length === 0) return null;
    const replace = pick.mode === "replace" && slides.length > 0;
    const base = replace ? [] : slides;
    if (base.length + pick.slides.length > MAX_SLIDES) return DECK_FULL;
    const added: DeckSlide[] = pick.slides.map((canvas, index) => ({
      slide_id: `local-${createIdempotencyKey()}`, position: base.length + index + 1, title: deckSlideName(canvas), body_text: "",
      media: null, media_state: null, layout: "FREE", blocks: [freshCanvas(canvas)],
    }));
    const next = [...base, ...added];
    if (buildOperations(presentation.head.slides, next, mediaEdits).length > 50) return replace ? REPLACE_TOO_BIG : OPS_LIMIT;
    if (isDeckTooLarge(next)) return DECK_TOO_LARGE;
    setDeckDialog(null);
    setGalleryOpen(false);
    setSlides(next);
    setPlacementChoice(null);
    setSelectedSlideId(added[0].slide_id);
    if (previewMode === "ready") setPreviewMode("head");
    setError(null);
    setNotice(replace ? `Đã thay thế bài bằng ${added.length} slide. Bấm “Hoàn tác” để lấy lại các slide cũ.` : `Đã thêm ${added.length} slide`);
    return null;
  };

  const addSlide = (choice: TemplateChoice = { kind: "BLOCKS" }) => {
    if (choice.kind === "DECK") {
      const refusal = insertDeck(choice.pick);
      if (refusal) { setNotice(null); setError(refusal); }
      return;
    }
    setGalleryOpen(false);
    if (slides.length >= 100) return;
    const localId = `local-${createIdempotencyKey()}`;
    const slide: DeckSlide = choice.kind === "FREE"
      ? { slide_id: localId, position: slides.length + 1, title: "", body_text: "", media: null, media_state: null, layout: "FREE", blocks: [choice.canvas] }
      : { slide_id: localId, position: slides.length + 1, title: "", body_text: "", media: null, media_state: null };
    const after = addAfterId;
    setAddAfterId(null);
    setSlides((current) => {
      const at = after === null ? -1 : current.findIndex((item) => item.slide_id === after);
      return at < 0 ? [...current, slide] : [...current.slice(0, at + 1), slide, ...current.slice(at + 1)];
    });
    setSelectedSlideId(localId);
    if (previewMode === "ready") setPreviewMode("head");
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
  const renderEditor = (slide: DeckSlide, fill: boolean) => isFreeSlide(slide) ? (
    <Suspense fallback={canvasLoading}>
      <CanvasSlideEditor
        key={slide.slide_id}
        slide={slide}
        occurrenceId={occurrenceId}
        referencePhotoId={referencePhotoId}
        disabled={busy}
        onChange={(patch, mergeKey) => editOnSlide(slide.slide_id, patch, mergeKey)}
        onBackgroundAll={setFreeBackgrounds}
        onOpenDecks={() => setDeckDialog({})}
        layout={fill ? "fill" : "inline"}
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
      onChangeMedia={() => { setTool("media"); if (fill) { toolFocus.current = "media"; setShellMode("closed"); } }}
    />
  );
  const openGallery = (afterId: string | null) => { setAddAfterId(afterId); setGalleryOpen(true); };
  // The page's messages, shown in the full-screen editor while it covers the page.
  const dismiss = (clear: () => void) => <button type="button" className="esh-msg__close" aria-label="Đóng thông báo" title="Đóng thông báo" onClick={clear}><X size={16} aria-hidden="true" /></button>;
  const shellMessages = shellOpen && (error || warning || notice || restorable || operations.length > 50 || deckTooLarge || (isStale && !repin)) ? <>
    {error && <div className="esh-msg esh-msg--danger" role="alert"><span className="esh-msg__text">{error}</span>{dismiss(() => setError(null))}</div>}
    {warning && <div className="esh-msg esh-msg--warning" role="status"><span className="esh-msg__text">{warning}</span>{dismiss(() => setWarning(null))}</div>}
    {notice && <div className="esh-msg esh-msg--success" role="status"><span className="esh-msg__text">{notice}</span>{dismiss(() => setNotice(null))}</div>}
    {restorable && <div className="esh-msg esh-msg--info" role="status">
      <span><strong>Có chỉnh sửa chưa lưu từ {new Date(restorable.savedAt).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })}.</strong> Lần trước bạn rời trang trước khi lưu.</span>
      <button type="button" className="esh-btn esh-btn--primary" onClick={() => { setSlides(restorable.slides); setRestorable(null); }}>Khôi phục</button>
      <button type="button" className="esh-btn" onClick={() => { clearLocalDraft(); setRestorable(null); }}>Bỏ</button>
    </div>}
    {operations.length > 50 && <p className="esh-msg esh-msg--warning" role="status">{OPS_LIMIT}</p>}
    {deckTooLarge && <p className="esh-msg esh-msg--warning" role="status">{DECK_TOO_LARGE}</p>}
    {isStale && !repin && <p className="esh-msg esh-msg--warning" role="status">Nguồn đã thay đổi: đóng toàn màn hình và chọn “Ghim phiên bản kế hoạch hiện tại khi tạo bản nháp mới” để lưu.</p>}
  </> : null;

  const decisionDraft = draft?.state === "PENDING_REVIEW";
  const draftMediaId = draft?.state === "ACCEPTED" ? draft.svg_draft_id : "";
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

      {presentation && !loading && <>
        {isStale && <Alert tone="warning"><strong>Nguồn đã thay đổi.</strong> Bản sẵn sàng hiện không còn mới nhất. Hãy lưu phiên bản mới và ghim lại kế hoạch trước khi đánh dấu sẵn sàng.</Alert>}
        <section className="teacher-panel teacher-slide-status" aria-label="Tình trạng bản trình bày">
          <div className="s2l-section-heading">
            <div>
              <h2>{occurrence?.title ?? "Trình bày buổi dạy"}</h2>
              <p>Phiên bản {presentation.revision}{occurrence?.scheduled_date ? ` · ${formatDateDdMmYyyy(occurrence.scheduled_date)}` : ""}</p>
            </div>
            <StatusBadge tone={presentation.presentable ? "success" : "neutral"} dot>
              {presentation.presentable ? "Có thể trình bày" : "Chưa sẵn sàng"}
            </StatusBadge>
          </div>
          <p className="tw-meta">
            Nguồn: {presentation.source_state === "CURRENT" ? "hiện hành" : "đã thay đổi"}
            {presentation.stale_reasons.length ? ` · ${presentation.stale_reasons.map(staleReasonLabel).join(", ")}` : ""}
          </p>
        </section>

        {restorable && !shellOpen && <div className="tsl-stale" role="status">
          <p><strong>Có chỉnh sửa chưa lưu từ {new Date(restorable.savedAt).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })}.</strong> Lần trước bạn rời trang trước khi bấm “Lưu bản nháp mới”.</p>
          <span className="tp-chip-row">
            <Button type="button" variant="primary" onClick={() => { setSlides(restorable.slides); setRestorable(null); }}>Khôi phục</Button>
            <Button type="button" onClick={() => { clearLocalDraft(); setRestorable(null); }}>Bỏ</Button>
          </span>
        </div>}
        {guideStale && <div className="tsl-stale" role="status">
          <p><strong>Bộ hướng dẫn trong bài này là bản cũ.</strong> Bản mới có nét vẽ và đáp án mới nhất.</p>
          <Button type="button" variant="primary" loading={guideBusy} disabled={busy || guideBusy} onClick={() => void addGuideSlides(guideStale.subjectId, guideStale.age, true)}>Cập nhật bản mới và lưu</Button>
        </div>}
        {galleryOpen && createPortal(
          <Suspense fallback={<div className="cvs-gallery-loading" role="status">Đang tải mẫu slide…</div>}>
            <TemplateGallery onPick={(choice) => addSlide(choice)} onClose={() => { setGalleryOpen(false); setAddAfterId(null); }} onDecks={() => { setGalleryOpen(false); setAddAfterId(null); setDeckDialog({}); }} />
          </Suspense>,
          document.body,
        )}
        {deckDialog && createPortal(
          <Suspense fallback={<div className="cvs-gallery-loading" role="status">Đang tải bài học có sẵn…</div>}>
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
        <div className="tsl-deck">
        {/* Full screen has its own filmstrip: the page rail is not rendered (no second set of snapshots). */}
        {shellOpen ? <div aria-hidden="true" /> : <SlideRail slides={slides} selectedId={selectedSlide?.slide_id ?? ""} occurrenceId={occurrenceId} onSelect={chooseSlide} onMove={moveSlideTo} onAdd={() => openGallery(null)} onDuplicate={duplicateSlide} onDelete={removeSlide} disabled={busy} />}
        <div className="tsl-stage">
        <SlidePresenter
          revisionLabel={previewMode === "ready" && readyRevision ? "Bản sẵn sàng" : "Bản nháp"}
          slideIndex={shownIndex}
          slideCount={previewSlides.length}
          onPrevious={() => showPreviewSlide(shownIndex - 1)}
          onNext={() => showPreviewSlide(shownIndex + 1)}
        >
          {({ isPresenting, trigger, open }) => { const inShell = shellOpen && !isPresenting; const editingOnSlide = canEditOnSlide && !isPresenting && !shellOpen; return (<>
            <section className={isPresenting ? "s2l-data-card cozy-form-stack tp-slide-presenter-content" : "teacher-panel teacher-slide-preview"} aria-label="Xem trước slide">
              <div className={`s2l-section-heading${isPresenting ? " tp-slide-presenter-heading" : ""}`}>
                <h2>Xem trước 16:9</h2>
                <div className="tp-actions" aria-hidden={isPresenting || undefined}>
                  {previewMode === "head" && <>
                    <Button type="button" aria-label="Hoàn tác (Ctrl+Z)" title="Hoàn tác (Ctrl+Z)" disabled={busy || !history.canUndo} onClick={history.undo}><Undo2 size={15} aria-hidden="true" />Hoàn tác</Button>
                    <Button type="button" aria-label="Làm lại (Ctrl+Shift+Z)" title="Làm lại (Ctrl+Shift+Z)" disabled={busy || !history.canRedo} onClick={history.redo}><Redo2 size={15} aria-hidden="true" />Làm lại</Button>
                    {canEditOnSlide && <Button ref={reopenRef} type="button" variant="secondary" title="Chỉnh sửa toàn màn hình, danh sách slide ở dưới" onClick={() => setShellMode("open")}><Maximize2 size={15} aria-hidden="true" />Chỉnh sửa toàn màn hình</Button>}
                  </>}
                  <Button type="button" variant={previewMode === "ready" ? "primary" : "secondary"} disabled={!readyRevision} aria-pressed={previewMode === "ready"} onClick={() => { setPreviewMode("ready"); setPreviewIndex(0); }}>Bản sẵn sàng</Button>
                  <Button type="button" variant={previewMode === "head" ? "primary" : "secondary"} aria-pressed={previewMode === "head"} onClick={() => { setPreviewMode("head"); setPreviewIndex(0); }}>Bản mới nhất</Button>
                </div>
                {trigger}
              </div>
              {previewMode === "ready" && !isPresenting && <p className="tw-meta tsl-readonly-note">Đang xem bản sẵn sàng, chỉ để xem. <Button type="button" variant="secondary" onClick={() => { setPreviewMode("head"); setPreviewIndex(0); }}>Sửa trên bản nháp</Button></p>}
              {previewSlide ? (
                <div className={`tp-slide-preview-canvas${isFreeSlide(previewSlide) ? " is-free" : ""}${editingOnSlide && !isPresenting ? " is-editing" : ""}${previewSlide.media ? " has-media" : ""}${previewSlide.media?.kind === "VIDEO_EMBED" ? " has-video" : ""}${previewSlide.layout === "DRAW_STEPS" ? " has-draw" : ""}${isPresenting ? " tp-slide-presenter-canvas" : ""}`}>
                  <StatusBadge tone={previewStateMeta.tone} size="sm" dot>
                    Slide {shownIndex + 1} / {previewSlides.length} · {previewStateMeta.label}
                  </StatusBadge>
                  {inShell ? (
                    <p className="tw-sub">Đang chỉnh sửa toàn màn hình.</p>
                  ) : editingOnSlide && selectedSlide ? renderEditor(selectedSlide, false) : isFreeSlide(previewSlide) ? (
                    <Suspense fallback={canvasLoading}>
                      <CanvasSlideView key={previewSlide.slide_id} slide={previewSlide} occurrenceId={occurrenceId} referencePhotoId={referencePhotoId} />
                    </Suspense>
                  ) : <>
                    {previewSlide.title && <h3 className="tp-slide-preview-title">{previewSlide.title}</h3>}
                    {previewSlide.blocks?.length
                      ? <SlideBlocksView layout={previewSlide.layout} blocks={previewSlide.blocks} referencePhotoId={referencePhotoId} />
                      : previewSlide.body_text && <p className="tp-slide-preview-body">{previewSlide.body_text}</p>}
                  </>}
                  {!inShell && !isFreeSlide(previewSlide) && <MediaPreview
                    occurrenceId={occurrenceId}
                    media={previewSlide.media}
                    draft={draft}
                    catalogEntries={previewCatalogEntries}
                    catalogLoading={catalogLoading}
                    catalogUnavailable={catalogUnavailable}
                    isPresentation={isPresenting}
                  />}
                  {!editingOnSlide && !inShell && !isFreeSlide(previewSlide) && !previewSlide.title && !previewSlide.body_text && !previewSlide.media && !previewSlide.blocks?.length && (
                    <p className="tw-sub">Slide chưa có nội dung.</p>
                  )}
                </div>
              ) : previewMode === "head" && !isPresenting ? (
                <section className="dkd-empty" aria-label="Bắt đầu với bài học có sẵn">
                  <h3>Bài chưa có slide</h3>
                  <p>Chọn một bài học có sẵn, nhập tên bài vẽ là có cả bộ slide để sửa.</p>
                  <ul>
                    {LESSON_DECKS.map((item) => (
                      <li key={item.id}>
                        <button type="button" className="dkd-card" aria-label={`${item.name} · ${item.slideCount} slide`} disabled={busy} onClick={() => setDeckDialog({ initialDeckId: item.id })}>
                          <span className="dkd-card__top"><strong>{item.name}</strong><span className="dkd-pill">{item.slideCount} slide</span></span>
                          <span className="dkd-card__desc">{item.description}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : <p className="tw-sub">Chưa có slide để xem.</p>}
              {!isPresenting && previewSlide?.notes && <p className="tw-meta teacher-slide-notes"><strong>Ghi chú của bạn:</strong> {previewSlide.notes}</p>}
              <div className={`tp-slide-pager${isPresenting ? " tp-slide-presenter-pager" : ""}`} aria-hidden={isPresenting || undefined}>
                <Button type="button" variant="secondary" disabled={!previewSlide || shownIndex <= 0} onClick={() => showPreviewSlide(shownIndex - 1)}>Slide trước</Button>
                <Button type="button" variant="secondary" disabled={!previewSlide || shownIndex >= previewSlides.length - 1} onClick={() => showPreviewSlide(shownIndex + 1)}>Slide sau</Button>
              </div>
            </section>
            {shellOpen && selectedSlide && (
              <EditorShell
                title={occurrence?.title ?? "Trình bày buổi dạy"}
                slideLabel={`Slide ${selectedIndex + 1} / ${slides.length} · ${slideName(selectedSlide)}`}
                onClose={() => setShellMode("closed")}
                saving={busy}
                dirty={hasUnsavedEdits}
                saveDisabled={saveDisabled}
                onSave={saveRevision}
                onPresent={(button) => open(button)}
                presentDisabled={slides.length === 0}
                tools={SHELL_TOOLS}
                onTool={(id) => { if (isToolTab(id)) { setTool(id); toolFocus.current = id; } }}
                onUndo={history.undo}
                onRedo={history.redo}
                canUndo={history.canUndo}
                canRedo={history.canRedo}
                hidden={isPresenting}
                messages={shellMessages}
                filmstrip={<Filmstrip slides={slides} selectedId={selectedSlide.slide_id} occurrenceId={occurrenceId} onSelect={chooseSlide} onAdd={openGallery} onDuplicate={duplicateSlide} onDelete={removeSlide} onMove={moveSlideTo} disabled={busy} />}
              >
                {isPresenting ? null : isFreeSlide(selectedSlide) ? renderEditor(selectedSlide, true) : (
                  <div className="esh-blockwork">
                    <section className="teacher-slide-preview esh-blockpage" aria-label="Slide đang sửa">
                      <div className={`tp-slide-preview-canvas is-editing${selectedSlide.media ? " has-media" : ""}${selectedSlide.media?.kind === "VIDEO_EMBED" ? " has-video" : ""}${selectedSlide.layout === "DRAW_STEPS" ? " has-draw" : ""}`}>
                        {renderEditor(selectedSlide, true)}
                        <MediaPreview occurrenceId={occurrenceId} media={selectedSlide.media} draft={draft} catalogEntries={previewCatalogEntries} catalogLoading={catalogLoading} catalogUnavailable={catalogUnavailable} isPresentation={false} />
                      </div>
                    </section>
                  </div>
                )}
              </EditorShell>
            )}
          </>); }}
        </SlidePresenter>

        {!shellOpen && <>
        <div className="tsl-tools">
          <div className="tsl-tabs" role="tablist" aria-label="Công cụ soạn slide">
            {TOOL_TABS.map((item) => <button key={item.id} type="button" role="tab" id={`tsl-tab-${item.id}`} aria-controls={`tsl-pane-${item.id}`} aria-selected={tool === item.id} onClick={() => setTool(item.id)}>
              {item.id === "content" ? <Pencil size={15} aria-hidden="true" /> : item.id === "media" ? <ImageIcon size={15} aria-hidden="true" /> : item.id === "guide" ? <BookOpen size={15} aria-hidden="true" /> : <Sparkles size={15} aria-hidden="true" />}{item.label}{item.id === "guide" && guideStale ? <i className="tsl-dot" title="Có bản hướng dẫn mới" /> : null}
            </button>)}
          </div>
        <div className="tsl-pane" role="tabpanel" id="tsl-pane-content" aria-labelledby="tsl-tab-content" data-active={tool === "content" || undefined}>
        <section className="tsl-pane-body teacher-slide-editor" aria-label="Chỉnh sửa slide">
          <div className="tp-form-column">
            <div className="s2l-section-heading"><h2>Chỉnh sửa bản nháp</h2>{operations.length >= 40 && <span className="tp-value-chip">{operations.length} / 50 thao tác</span>}</div>
            {isStale && <label className="cozy-form-checkbox-card"><input type="checkbox" checked={repin} onChange={(event) => setRepin(event.target.checked)} /><span>Ghim phiên bản kế hoạch hiện tại khi tạo bản nháp mới</span></label>}
            {selectedSlide && (() => {
              const slide = selectedSlide;
              const index = selectedIndex;
              return <div key={slide.slide_id} className="teacher-slide-edit-row">
                <div className="s2l-section-heading"><h3>Slide {index + 1} / {slides.length}</h3><div className="tp-chip-row">
                  <Button type="button" aria-label={`Đưa slide ${index + 1} lên`} disabled={busy || index === 0} onClick={() => moveSlide(slide.slide_id, -1)}><ArrowUp size={15} aria-hidden="true" /></Button>
                  <Button type="button" aria-label={`Đưa slide ${index + 1} xuống`} disabled={busy || index === slides.length - 1} onClick={() => moveSlide(slide.slide_id, 1)}><ArrowDown size={15} aria-hidden="true" /></Button>
                  <Button type="button" aria-label={`Nhân bản slide ${index + 1}`} disabled={busy || slides.length >= 100} onClick={() => duplicateSlide(slide.slide_id)}><Copy size={15} aria-hidden="true" /></Button>
                  <Button type="button" variant="danger" className="tp-quiet-danger" aria-label={`Xóa slide ${index + 1}`} disabled={busy || slides.length <= 1} onClick={() => removeSlide(slide.slide_id)}><Trash2 size={15} aria-hidden="true" /></Button>
                </div></div>
                <p className="cozy-form-hint">{isFreeSlide(slide)
                  ? "Slide tự do: thêm chữ, ảnh, hình, video và học liệu bằng thanh “Thêm vào slide”. Bấm đúp vào chữ để sửa, Ctrl+Z để hoàn tác."
                  : "Bấm thẳng vào chữ trên slide để sửa. Enter thêm một ý mới, Backspace trên ô trống để xóa ý đó. Ctrl+Z để hoàn tác."}</p>
                <FormField label="Ghi chú cho giáo viên (không hiện khi trình chiếu)" htmlFor={`slide-notes-${index}`}><textarea id={`slide-notes-${index}`} className="cozy-textarea" maxLength={1000} rows={2} value={slide.notes ?? ""} disabled={busy} onChange={(event) => updateContent(slide.slide_id, { notes: event.target.value })} /></FormField>
                <p className="tw-meta">{mediaEdits[slide.slide_id] === null ? "Hình ảnh sẽ được gỡ khi lưu." : mediaEdits[slide.slide_id] ? "Có hình ảnh mới chờ lưu." : slide.media ? `Hình ảnh hiện tại · ${mediaKindLabel(slide.media.kind)}${slide.media.kind === "VIDEO_EMBED" ? ` · ${slide.media.provider}` : ` · ${slide.media.alt_text}`}` : "Chưa có hình minh họa."}</p>
              </div>;
            })()}
            {operations.length > 50 && <p className="s2l-alert" role="status">{OPS_LIMIT}</p>}
          </div>
        </section>
        </div>
        <div className="tsl-pane" role="tabpanel" id="tsl-pane-media" aria-labelledby="tsl-tab-media" data-active={tool === "media" || undefined}>
        <section className="tsl-pane-body" aria-label="Đính kèm hình ảnh minh họa">
          <div className="tp-form-column">
            <h2><ImageIcon size={18} aria-hidden="true" /> Hình ảnh cho slide đang chọn</h2>
            <div className="cozy-form-grid">
              <FormField className="cozy-span-2" label="Slide" htmlFor="slide-media-target">
                <Select id="slide-media-target" value={selectedSlide?.slide_id ?? ""} onChange={(event) => chooseMediaSlide(event.target.value)}>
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
              <Button type="button" variant="primary" loading={busy} disabled={saveDisabled} onClick={() => void saveRevision()}>Lưu bản nháp mới</Button>
              {selectedMediaActionStatus && <p className="tp-slide-media-status" role="status" aria-live="polite">{selectedMediaActionStatus}</p>}
            </FormActionBar>
          </div>
        </section>

        </div>
        <div className="tsl-pane" role="tabpanel" id="tsl-pane-guide" aria-labelledby="tsl-tab-guide" data-active={tool === "guide" || undefined}>
        <section className="tsl-pane-body" aria-label="Dựng từ hướng dẫn vẽ">
          <div className="tp-form-column">
            <h2><BookOpen size={18} aria-hidden="true" /> Dựng từ hướng dẫn vẽ</h2>
            <p className="tw-sub">Tạo sẵn một bộ slide kiến thức về chủ thể: giới thiệu, quan sát, từng bộ phận, vẽ từng bước, câu hỏi, từ mới và an toàn. Xem lại rồi sửa trước khi lưu.</p>
            <div className="cozy-form-grid">
              <FormField className="cozy-span-3" label="Chủ đề hướng dẫn vẽ" htmlFor="guide-slide-subject">
                <Select id="guide-slide-subject" value={guideSubject} disabled={guideBusy || !guideSubjects.length} onChange={(event) => setGuideSubject(event.target.value)}>
                  {guideSubjects.map((item) => <option key={item.subject_id} value={item.subject_id}>{item.name_vi}</option>)}
                </Select>
              </FormField>
              <FormField className="cozy-span-3" label="Độ tuổi của lớp" htmlFor="guide-slide-age">
                <Select id="guide-slide-age" value={guideAge} disabled={guideBusy} onChange={(event) => setGuideAge(event.target.value as "3_4" | "5_6")}>
                  <option value="3_4">3–4 tuổi</option>
                  <option value="5_6">5–6 tuổi</option>
                </Select>
              </FormField>
            </div>
            {!guideSubjects.length && <p className="s2l-note">Chưa có chủ thể nào có hướng dẫn vẽ.</p>}
            <FormActionBar>
              <Button type="button" variant="secondary" loading={guideBusy} disabled={busy || guideBusy || !guideSubject} onClick={() => void addGuideSlides()}>{slides.some((slide) => slide.layout === "TITLE" && slide.title.startsWith("Hôm nay mình vẽ")) ? "Thay bộ hướng dẫn trong bản nháp" : "Thêm bộ slide vào bản nháp"}</Button>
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
        </div>
        <div className="tsl-savebar">
          <FormActionBar hint={deckTooLarge ? <span role="status">{DECK_TOO_LARGE}</span> : presentation.head.state !== "DRAFT" ? "Lưu một phiên bản mới trước khi chỉnh sửa bản đã công bố." : undefined}>
            <Button type="button" variant="secondary" disabled={busy || presentation.head.state !== "DRAFT" || isStale} onClick={() => void readyHead()}>Đánh dấu sẵn sàng</Button>
            <Button type="button" variant="primary" loading={busy} disabled={saveDisabled} onClick={() => void saveRevision()}>Lưu bản nháp mới</Button>
          </FormActionBar>
        </div>
        </>}
        </div>
        </div>
      </>}
    </div>
  );
}
