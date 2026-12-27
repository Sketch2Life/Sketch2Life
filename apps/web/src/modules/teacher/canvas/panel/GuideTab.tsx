import { useEffect, useMemo, useRef } from "react";
import { HoverPreview } from "../HoverPreview";
import { newImage } from "../canvasModel";
import type { GuideSlideSubject } from "../../../../shared/api/teacherPresentationApi";
import { usePhotoUrls } from "../../../../shared/guides/usePhotoUrls";
import { DRAWING_DROP, drawingWidget, type DrawingBox } from "../useGuideDrawing";
import { LibraryItemButton } from "./LibraryItemButton";
import { EmptyState } from "../EmptyState";
import { elementItem, type LibraryItem } from "./panelItems";
import { matchesPanelSearch } from "./usePanelSearch";

export interface GuideImport {
  subjects: GuideSlideSubject[];
  /** The subject whose drawing is on its way; nothing else can be asked for until it is here. */
  loading: string | null;
  preload(subjectId: string): void;
  /** A click: one slide (or the empty free one) with this drawing. */
  pick(subjectId: string): void;
  /** A drop: one drawing widget at `box` on that slide. */
  drop(subjectId: string, slideId: string, box: DrawingBox): void;
}

/** The drawing guides of the lesson, one picture each: click for a slide, drag for a box on the current slide. */
export function GuideTab({ guide, query }: { guide?: GuideImport; query: string }) {
  const urls = usePhotoUrls();
  if (!guide?.subjects.length) return <EmptyState icon="widget" title="Bài này chưa có hướng dẫn vẽ." />;
  const shown = guide.subjects.filter((entry) => matchesPanelSearch(entry.name_vi, query));
  return <section className="ed-guide-tab" aria-label="Danh sách chủ thể hướng dẫn vẽ">
    <div className="ed-float-note"><p role="status" className="ed-guide-loading">{guide.loading ? "Đang tải hình vẽ…" : ""}</p></div>
    {!shown.length && <EmptyState title={`Không tìm thấy “${query}”.`} body="Thử từ khóa ngắn hơn." />}
    <ul className="ed-subject-grid">
      {shown.map((entry) => <DrawingTile key={entry.subject_id} subject={entry} urls={urls} guide={guide} />)}
    </ul>
  </section>;
}

function DrawingTile({ subject, urls, guide }: { subject: GuideSlideSubject; urls: ReturnType<typeof usePhotoUrls>; guide: GuideImport }) {
  const id = subject.subject_id;
  // The item keeps one identity (a new one would cancel a drag under way), so it calls through to the latest props.
  const latest = useRef(guide);
  latest.current = guide;
  return <SubjectTile subject={subject} urls={urls} disabled={guide.loading !== null} hint="Bấm để thêm slide, kéo để đặt khung vẽ"
    onNear={() => latest.current.preload(id)} onPick={() => latest.current.pick(id)}
    makeItem={(src) => ({
      ...elementItem(`guide-draw:${id}`, "WIDGET", subject.name_vi,
        () => drawingWidget({ type: "DRAW_STEPS", steps: [] }, { x: 0, y: 0, ...DRAWING_DROP }), { src }, [subject.name_vi]),
      later: (slideId, box) => latest.current.drop(id, slideId, box),
    })} />;
}

/** Ready pictures, one per subject: click to put it on the slide, or drag it there. */
export function PictureGrid({ subjects, query, disabled, onAdd }: {
  subjects: GuideSlideSubject[]; query: string; disabled: boolean; onAdd(item: LibraryItem): void;
}) {
  const urls = usePhotoUrls();
  const shown = subjects.filter((entry) => matchesPanelSearch(entry.name_vi, query));
  if (!shown.length) return null;
  return <section aria-label="Hình ảnh">
    <h3>Hình ảnh</h3>
    <ul className="ed-subject-grid">{shown.map((entry) => <SubjectTile key={entry.subject_id} subject={entry} urls={urls} disabled={false}
      dragDisabled={disabled} hint="Bấm hoặc kéo vào slide" onPick={(item) => { if (!disabled) onAdd(item); }}
      makeItem={(src) => elementItem(`guide-subject:${entry.subject_id}`, "IMAGE", entry.name_vi,
        () => newImage({ photo_id: `ill_${entry.subject_id}` }, entry.name_vi, 1), { src }, [entry.name_vi])} />)}</ul>
  </section>;
}

function SubjectTile({ subject, urls, disabled, dragDisabled, hint, makeItem, onPick, onNear }: {
  subject: GuideSlideSubject; urls: ReturnType<typeof usePhotoUrls>; disabled: boolean; dragDisabled?: boolean; hint: string;
  makeItem(src: string | undefined): LibraryItem;
  onPick(item: LibraryItem): void;
  /** The pointer or focus reached the tile. */
  onNear?(): void;
}) {
  const photoId = `ill_${subject.subject_id}`;
  useEffect(() => { urls.want(photoId); }, [photoId]); // eslint-disable-line react-hooks/exhaustive-deps
  const src = urls.urlOf(photoId) ?? undefined;
  const item = useMemo(() => makeItem(src), [src, subject]); // eslint-disable-line react-hooks/exhaustive-deps
  return <HoverPreview preview={() => ({ name: subject.name_vi, hint, shots: [{ src }] })}
    onPointerEnter={() => onNear?.()} onPointerDown={() => onNear?.()} onFocus={() => onNear?.()}>
    <LibraryItemButton variant="card" item={item} disabled={disabled} dragDisabled={dragDisabled} onAdd={onPick} caption={subject.name_vi} />
  </HoverPreview>;
}
