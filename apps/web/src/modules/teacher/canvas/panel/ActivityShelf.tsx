import { useEffect, useRef, useState } from "react";
import { ArrowLeft, CircleHelp, Clapperboard, BookA } from "lucide-react";
import type { GuideSlideSubject } from "../../../../shared/api/teacherPresentationApi";
import { usePhotoUrls } from "../../../../shared/guides/usePhotoUrls";
import { newWidget } from "../canvasModel";
import type { CanvasBlock, CanvasWidgetBlock } from "../canvasTypes";
import { HoverPreview } from "../HoverPreview";
import { ACTIVITY_SIZE, type ActivityKind, type DrawingBox } from "../useGuideDrawing";
import { LibraryItemButton } from "./LibraryItemButton";
import { elementItem, type LibraryItem } from "./panelItems";
import { matchesPanelSearch } from "./usePanelSearch";

export interface Activities {
  subjects: GuideSlideSubject[];
  loading: string | null;
  has(kind: ActivityKind, subjectId: string): Promise<boolean>;
  /** One widget of this subject at `box` on that slide, once its content is here. */
  drop(kind: ActivityKind, subjectId: string, slideId: string, box: DrawingBox): void;
}

const CARDS: { kind: ActivityKind; label: string; missing: string; Icon: typeof CircleHelp; sample: CanvasWidgetBlock }[] = [
  { kind: "QUESTIONS", label: "Câu hỏi", missing: "chưa có câu hỏi", Icon: CircleHelp, sample: { type: "QUESTIONS", items: [{ text: "Con gì đây?", answer: "" }, { text: "Con thích gì nhất?", answer: "" }] } as CanvasWidgetBlock },
  { kind: "VOCAB", label: "Từ mới", missing: "chưa có từ mới", Icon: BookA, sample: { type: "VOCAB", items: [{ term: "Cánh", plain: "Giúp chim bay" }, { term: "Mỏ", plain: "Để mổ hạt" }] } as CanvasWidgetBlock },
  { kind: "CLIP", label: "Video ngắn", missing: "chưa có video", Icon: Clapperboard, sample: { type: "CLIP", video_id: "sample", label: "", credit: "" } as CanvasWidgetBlock },
];
const sampleCanvas = (kind: ActivityKind, block: CanvasWidgetBlock): CanvasBlock => ({
  type: "CANVAS", background: "#FFFFFF",
  elements: [{ id: `sample-${kind}`, type: "WIDGET", x: (1280 - ACTIVITY_SIZE[kind].w) / 2, y: (720 - ACTIVITY_SIZE[kind].h) / 2, ...ACTIVITY_SIZE[kind], rotation: 0, block }],
});

/** "Hoạt động": pick what (three picture cards), then which subject; a click or a drag adds that one widget. */
export function ActivityShelf({ activities, query, disabled, onAdd, onAlone }: {
  activities: Activities; query: string; disabled: boolean; onAdd(item: LibraryItem): void;
  /** One activity is open and has the whole panel: two grids of the same subjects would confuse. */
  onAlone(alone: boolean): void;
}) {
  const [active, setActive] = useState<ActivityKind | null>(null);
  const open = (kind: ActivityKind | null) => { setActive(kind); onAlone(kind !== null); };
  const card = CARDS.find((entry) => entry.kind === active);
  const cards = CARDS.filter((entry) => matchesPanelSearch(`Hoạt động ${entry.label}`, query));
  if (card) return <ActivitySubjects card={card} activities={activities} query={query} disabled={disabled} onAdd={onAdd} onBack={() => open(null)} />;
  if (!cards.length) return null;
  return (
    <section aria-label="Hoạt động">
      <h3>Hoạt động</h3>
      <ul className="ed-activity-grid">
        {cards.map(({ kind, label, Icon, sample }) => (
          <HoverPreview key={kind} preview={() => ({ name: label, hint: "Bấm để chọn chủ thể", shots: [{ key: `activity:${kind}`, canvas: sampleCanvas(kind, sample) }] })}>
            <button type="button" aria-label={label} disabled={disabled} onClick={() => open(kind)}>
              <Icon size={30} aria-hidden="true" />
              <span>{label}</span>
            </button>
          </HoverPreview>
        ))}
      </ul>
    </section>
  );
}

function ActivitySubjects({ card, activities, query, disabled, onAdd, onBack }: {
  card: (typeof CARDS)[number]; activities: Activities; query: string; disabled: boolean; onAdd(item: LibraryItem): void; onBack(): void;
}) {
  const urls = usePhotoUrls();
  const [missing, setMissing] = useState<string[]>([]);
  const latest = useRef(activities);
  latest.current = activities;
  const ids = activities.subjects.map((subject) => subject.subject_id).join();
  const back = useRef<HTMLButtonElement>(null);
  useEffect(() => { back.current?.focus({ preventScroll: true }); }, []);
  // Which subjects have this kind, three requests at a time. A failed one stays usable: adding it says why.
  useEffect(() => {
    let live = true;
    const queue = latest.current.subjects.map((subject) => subject.subject_id);
    for (const id of queue) urls.want(`ill_${id}`);
    const next = async () => {
      for (let id = queue.shift(); live && id; id = queue.shift()) {
        const found = await latest.current.has(card.kind, id).catch(() => true);
        if (live && !found) setMissing((now) => [...now, id!]);
      }
    };
    for (let worker = 0; worker < 3; worker += 1) void next();
    return () => { live = false; };
  }, [ids, card.kind]); // eslint-disable-line react-hooks/exhaustive-deps
  const shown = activities.subjects.filter((subject) => matchesPanelSearch(subject.name_vi, query));
  return (
    <section aria-label={card.label}>
      <button ref={back} type="button" className="ed-library-back" onClick={onBack}><ArrowLeft size={16} aria-hidden="true" />Quay lại</button>
      <h3>{card.label}</h3>
      {card.kind !== "CLIP" && <button type="button" disabled={disabled} onClick={() => {
        const block: CanvasWidgetBlock = card.kind === "QUESTIONS"
          ? { type: "QUESTIONS", items: [{ text: "Câu hỏi mới", answer: "" }] }
          : { type: "VOCAB", items: [{ term: "Từ mới", plain: "" }] };
        const item = elementItem(`custom:${card.kind}`, "WIDGET", `${card.label} tùy chỉnh`, () => newWidget(block));
        onAdd({ ...item, build: sized(item.build, ACTIVITY_SIZE[card.kind]) });
      }}>Tạo {card.label.toLowerCase()} tùy chỉnh</button>}
      <div className="ed-float-note"><p role="status">{activities.loading ? "Đang tải…" : ""}</p></div>
      {!shown.length && <p role="status">Không tìm thấy “{query}”.</p>}
      <ul className="ed-subject-grid">
        {shown.map((subject) => {
          const id = subject.subject_id;
          const none = missing.includes(id);
          const src = urls.urlOf(`ill_${id}`) ?? undefined;
          const size = ACTIVITY_SIZE[card.kind];
          const item: LibraryItem = {
            ...elementItem(`activity:${card.kind}:${id}`, "WIDGET", subject.name_vi,
              // Centred for a click; a drop moves it under the pointer.
              () => newWidget(card.sample, { x: (1280 - size.w) / 2, y: (720 - size.h) / 2 }), { src }, [subject.name_vi]),
            later: (slideId, box) => latest.current.drop(card.kind, id, slideId, box),
          };
          item.build = sized(item.build, size);
          return (
            <HoverPreview key={id} preview={() => ({ name: subject.name_vi, hint: none ? `Chủ thể này ${card.missing}` : "Bấm hoặc kéo vào slide", shots: [{ src }] })}>
              <LibraryItemButton variant="card" item={item} disabled={disabled || none || activities.loading !== null} onAdd={onAdd}
                caption={none ? `${subject.name_vi}: ${card.missing}` : subject.name_vi} />
            </HoverPreview>
          );
        })}
      </ul>
    </section>
  );
}

/** The widget of an activity has its own size, not the general widget size. */
const sized = (build: LibraryItem["build"], size: { w: number; h: number }): LibraryItem["build"] => (at) => {
  const built = build(null);
  if ("refusal" in built) return built;
  const [element] = built.elements;
  const x = at ? at.x - size.w / 2 : (1280 - size.w) / 2;
  const y = at ? at.y - size.h / 2 : (720 - size.h) / 2;
  return { elements: [{ ...element, ...size, x, y }] };
};
