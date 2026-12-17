import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Pencil, Plus, Search } from "lucide-react";
import { Button, StatusBadge } from "../ui";
import { GuideSubjectReview } from "./GuideSubjectReview";
import { guideApi, type GuideMeta, type GuideStatus, type LineStroke, type NewSubjectMeta, type SubjectSummary } from "./guideApi";
import { STATUS_LABELS, SUBJECT_NAMES, VISIBILITY_LABELS, subjectName } from "./guideEditorLogic";

type Filter = "library" | "mine" | "review";
const TONE: Record<GuideStatus, "neutral" | "warn" | "success" | "danger"> = {
  DRAFT: "neutral", IN_REVIEW: "warn", PUBLISHED: "success", APPROVED: "success", REJECTED: "danger",
};

// The strokes of a subject are asked once and kept, so the second hover draws at once.
const lineartCache = new Map<string, Promise<LineStroke[][]>>();
const lineartOf = (subject: string) => {
  let known = lineartCache.get(subject);
  if (!known) {
    known = guideApi.lineart(subject);
    known.catch(() => lineartCache.delete(subject));
    lineartCache.set(subject, known);
  }
  return known;
};

const reducedMotion = () => typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const STEP_MS = 520;
const HOLD_MS = 1100;

/** Drawn over the crayon picture of the subject. At rest nothing shows; while the pointer is on the card the picture fades back and
 *  the lines draw themselves step by step, the part being drawn in red and the earlier parts in black, then start again. */
function DrawingPreview({ strokes, active }: { strokes: LineStroke[][]; active: boolean }) {
  const [at, setAt] = useState(-1);
  const animate = active && !reducedMotion();
  useEffect(() => {
    if (!animate) { setAt(-1); return; }
    let step = 0;
    setAt(0);
    const timer = window.setInterval(() => { step = step >= strokes.length + HOLD_MS / STEP_MS ? 0 : step + 1; setAt(step); }, STEP_MS);
    return () => window.clearInterval(timer);
  }, [animate, strokes.length]);
  const text = (points: [number, number][]) => points.map(([x, y]) => `${x},${y}`).join(" ");
  if (at < 0) return null;
  return (
    <svg className="gg-draw" viewBox="0 0 100 100" aria-hidden="true" focusable="false">
      {strokes.flatMap((step, stepIndex) => step.map((stroke, strokeIndex) => {
        if (stepIndex > at) return null;
        const now = stepIndex === at;
        return <polyline key={`${stepIndex}-${strokeIndex}`} points={text(stroke.points)} pathLength={1} className={`gg-line${now ? " is-new" : ""}`} />;
      }))}
    </svg>
  );
}

function useStrokes(subject: string) {
  const [strokes, setStrokes] = useState<LineStroke[][] | null>(null);
  useEffect(() => {
    if (strokes || !subject) return;
    let alive = true;
    lineartOf(subject).then((steps) => { if (alive) setStrokes(steps); }).catch(() => undefined);
    return () => { alive = false; };
  }, [strokes, subject]);
  return strokes;
}

interface CardProps {
  subject: string;
  title: string;
  sub: string;
  badge?: ReactNode;
  tag?: string;
  onOpen: () => void;
  openLabel: string;
  editLabel?: string;
  onEdit?: () => void;
  /** A new subject: the cover is its own uploaded picture, and the hover draws the strokes it was cut into. */
  photoId?: string;
  ownStrokes?: LineStroke[][];
  /** A library card: hovering it offers "save to mine" and "details" without opening it first. */
  onSave?: () => void;
  saveLabel?: string;
  busy?: boolean;
}

function Card({ subject, title, sub, badge, tag, onOpen, openLabel, editLabel, onEdit, onSave, saveLabel, busy, photoId, ownStrokes }: CardProps) {
  const [on, setOn] = useState(false);
  const fetched = useStrokes(photoId ? "" : subject);
  const strokes = ownStrokes ?? fetched;
  const [cover, setCover] = useState("");
  useEffect(() => {
    if (!photoId) return;
    let alive = true;
    guideApi.photoUrl(photoId).then((url) => { if (alive) setCover(url); }).catch(() => undefined);
    return () => { alive = false; };
  }, [photoId]);
  return (
    <li className={`gg-card${on ? " is-on" : ""}`} onMouseEnter={() => setOn(true)} onMouseLeave={() => setOn(false)} onFocus={() => setOn(true)} onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setOn(false); }}>
      <button type="button" className="gg-open" aria-label={openLabel} onClick={onOpen}>
        <span className="gg-art">
          <img className="gg-photo" src={photoId ? cover : `/guide-covers/${subject}.jpg`} alt="" loading="lazy" draggable={false} />
          {strokes && <DrawingPreview strokes={strokes} active={on} />}
          {tag && <span className="gg-tag">{tag}</span>}
        </span>
        <span className="gg-info"><strong>{title}</strong><span className="gg-sub">{sub}</span></span>
        {badge && <span className="gg-badge">{badge}</span>}
      </button>
      {onSave && (
        <div className="gg-actions">
          <Button size="sm" variant="primary" disabled={busy} aria-label={saveLabel} onClick={onSave}>Lưu về của tôi</Button>
          <Button size="sm" variant="secondary" aria-label={`Chi tiết: ${title}`} onClick={onOpen}>Chi tiết</Button>
        </div>
      )}
      {onEdit && (
        <button type="button" className="gg-edit" aria-label={editLabel} title={editLabel} onClick={onEdit}><Pencil size={16} aria-hidden="true" /></button>
      )}
    </li>
  );
}

interface Props {
  role: "teacher" | "admin";
  subjects: SubjectSummary[];
  mine: GuideMeta[];
  queue: GuideMeta[];
  library: GuideMeta[];
  busy?: boolean;
  onLibrary: (guideId: string) => void;
  newSubjects: NewSubjectMeta[];
  onNew: () => void;
  onNewSubject: (subjectId: string) => void;
  onTopics: () => void;
  onDecided?: () => void;
  onSaveSubject: (subject: string) => void;
  onSaveShared: (guide: GuideMeta) => void;
  onSubject: (subject: string) => void;
  onMine: (guideId: string) => void;
  onReview: (guideId: string) => void;
  onEditSystem: (subject: string) => void;
}

/** The list of drawing guides as a gallery: a picture for each, a preview that draws itself on hover, a click for the details. */
export function GuideGallery({ role, subjects, mine, queue, library, busy, newSubjects, onNew, onNewSubject, onTopics, onDecided, onLibrary, onSaveSubject, onSaveShared, onSubject, onMine, onReview, onEditSystem }: Props) {
  const [filter, setFilter] = useState<Filter>("library");
  const [query, setQuery] = useState("");
  const wanted = query.trim().toLowerCase();
  const fits = (subject: string, name: string) => !wanted || subjectName(subject).toLowerCase().includes(wanted) || name.toLowerCase().includes(wanted);

  const subjectList = useMemo(() => subjects.filter((item) => item.subject_id in SUBJECT_NAMES), [subjects]);
  const shownSubjects = filter === "library" ? subjectList.filter((item) => fits(item.subject_id, "")) : [];
  const shownMine = filter === "mine" ? mine.filter((item) => fits(item.subject_id, item.name)) : [];
  const shownLibrary = filter === "library" ? library.filter((item) => fits(item.subject_id, item.name)) : [];
  const shownQueue = filter === "review" ? queue.filter((item) => fits(item.subject_id, item.name)) : [];


  const chips: { value: Filter; label: string }[] = [
    { value: "library", label: "Thư viện" },
    { value: "mine", label: `Của tôi (${mine.length})` },
    ...(role === "admin" ? [{ value: "review" as const, label: `Chờ duyệt (${queue.length})` }] : []),
  ];
  const shownNew = (filter === "mine" ? newSubjects.filter((item) => item.is_mine !== false) : filter === "library" ? newSubjects.filter((item) => item.is_mine === false && item.status === "APPROVED") : []).filter((item) => !wanted || item.name_vi.toLowerCase().includes(wanted));
  const empty = filter === "review" ? false : shownSubjects.length + shownMine.length + shownQueue.length + shownLibrary.length + shownNew.length === 0;

  return (
    <section className="gg" aria-label="Thư viện hướng dẫn vẽ">
      <div className="gg-bar">
        <div className="gg-chips" role="group" aria-label="Lọc">
          {chips.map((chip) => (
            <button key={chip.value} type="button" className={`gs-chip${filter === chip.value ? " is-on" : ""}`} aria-pressed={filter === chip.value} onClick={() => setFilter(chip.value)}>{chip.label}</button>
          ))}
          {role === "admin" && <button type="button" className="gs-chip" onClick={onTopics}>Chủ đề</button>}
        </div>
        <label className="gg-search">
          <Search size={16} aria-hidden="true" />
          <input className="cozy-input" type="search" aria-label="Tìm hướng dẫn vẽ" placeholder="Tìm: con mèo, xe buýt…" value={query} maxLength={60} onChange={(event) => setQuery(event.target.value)} />
        </label>
      </div>

      {filter === "mine" && (
        <div className="gg-make">
          <Button size="sm" variant="primary" iconLeft={<Plus size={16} aria-hidden="true" />} onClick={onNew}>Tạo mới</Button>
        </div>
      )}

      {empty ? (
        <p className="gs-note gg-empty" role="status">
          {wanted ? "Không có hướng dẫn phù hợp." : filter === "library" ? "Chưa có hướng dẫn nào trong thư viện." : filter === "mine" ? "Bạn chưa có hướng dẫn nào. Bấm Tạo mới, hoặc mở Thư viện và lưu một bài về đây." : filter === "review" ? "Chưa có gì cần duyệt." : "Không có hướng dẫn phù hợp."}
        </p>
      ) : (
        <ul className="gg-grid">
          {shownQueue.map((item) => (
            <Card key={item.guide_id} subject={item.subject_id} title={item.name} sub={`${subjectName(item.subject_id)} · chờ duyệt`} tag="Chờ duyệt"
              onOpen={() => onReview(item.guide_id)} openLabel={`Xem và duyệt ${item.name}`} />
          ))}
          {shownLibrary.map((item) => (
            <Card key={item.guide_id} subject={item.subject_id} title={item.name} sub={`${subjectName(item.subject_id)} · ${VISIBILITY_LABELS[item.visibility ?? "PUBLIC"]}`}
              tag={VISIBILITY_LABELS[item.visibility ?? "PUBLIC"]} onOpen={() => onLibrary(item.guide_id)} openLabel={`Xem mẫu ${item.name}`}
              busy={busy} onSave={() => onSaveShared(item)} saveLabel={`Lưu về của tôi: ${item.name}`} />
          ))}
          {shownNew.map((item) => (
            <Card key={item.subject_id} subject={item.subject_id} photoId={item.picture_id} title={item.name_vi} sub={`Chủ thể mới · ${item.step_count} bước vẽ`} tag="Chủ thể mới"
              badge={<StatusBadge tone={TONE[item.status]}>{STATUS_LABELS[item.status]}</StatusBadge>}
              onOpen={() => onNewSubject(item.subject_id)} openLabel={`Mở chủ thể mới: ${item.name_vi}`} />
          ))}
          {shownMine.map((item) => (
            <Card key={item.guide_id} subject={item.subject_id} title={item.name} sub={subjectName(item.subject_id)} tag="Của tôi"
              badge={<StatusBadge tone={TONE[item.status]}>{STATUS_LABELS[item.status]}</StatusBadge>}
              onOpen={() => onMine(item.guide_id)} openLabel={`Mở bản của tôi: ${item.name}`} />
          ))}
          {shownSubjects.map((item) => (
            <Card key={item.subject_id} subject={item.subject_id} title={subjectName(item.subject_id)} sub={`${item.step_count} bước vẽ`}
              badge={item.is_published ? <StatusBadge tone="success">Đã sửa</StatusBadge> : item.my_guides > 0 ? <StatusBadge tone="neutral">{item.my_guides} bản của tôi</StatusBadge> : undefined}
              onOpen={() => onSubject(item.subject_id)} openLabel={`Xem ${subjectName(item.subject_id)}`}
              busy={busy} onSave={() => onSaveSubject(item.subject_id)} saveLabel={`Lưu về của tôi: ${subjectName(item.subject_id)}`}
              {...(role === "admin" ? { onEdit: () => onEditSystem(item.subject_id), editLabel: `Soạn bản hệ thống: ${subjectName(item.subject_id)}` } : {})} />
          ))}
        </ul>
      )}
      {filter === "review" && role === "admin" && <GuideSubjectReview onDecided={onDecided} />}
    </section>
  );
}
