// Client for the guide authoring routes (FEAT-113 amendments 2 and 3). The built-in guide is read-only; every guide is a
// layer over it. Teachers make their own guides and send them for review; a platform admin writes the system guide.
import { apiBaseUrl } from "../api/backendApi";
import { authorizedHeaders, data, request } from "../api/teacherHttp";

export interface Box { x: number; y: number; w: number; h: number }
export type RingColorName = "orange" | "blue" | "green" | "pink" | "purple" | "red";
export interface Mark extends Box { label: string; note: string; color?: RingColorName | null }
export interface PhotoChoice { photo_id: string; focus?: Box; marks: Mark[] }
export interface VideoLink { url: string; label_vi: string; start: number; end: number }
export type TextKey = "term_vi" | "callout_vi" | "core_vi" | "more_vi" | "challenge_vi" | "answer_vi";
/** ``photo`` holds the rings on the whole drawing (its id is ``ill_<subject>``); ``closeup`` is the picture of the part, with no ring. */
export interface DraftStep { step_index: number; texts?: Partial<Record<TextKey, string>>; photo?: PhotoChoice; closeup?: { photo_id: string }; videos?: VideoLink[] }
export interface UploadMeta { origin?: string; aspect: number }
export type GuideStatus = "DRAFT" | "IN_REVIEW" | "PUBLISHED" | "APPROVED" | "REJECTED";
export type Polyline = [number, number][];
export interface DrawingStep { part: string; text: string; strokes: Polyline[] }
export interface DrawingLayer { steps: DrawingStep[] }
export interface GuideDoc {
  schema_version: "sketch2life.guide-customization.v1"; subject_id: string; status: GuideStatus;
  uploads: Record<string, UploadMeta>; steps: DraftStep[]; drawing?: DrawingLayer; voice_id?: string;
}
export interface ReviewRecord { submitted_at?: string; decided_by?: string; decided_at?: string; decision?: string; reason?: string }
export type Visibility = "PRIVATE" | "SCHOOL" | "TEACHERS" | "PARENTS" | "PUBLIC";
export interface GuideMeta {
  guide_id: string; subject_id: string; name: string; owner?: string; based_on: string; status: GuideStatus;
  /** Who can see it. In the library list, `is_mine` says whether it is the viewer's own (the owner id is not sent). */
  visibility?: Visibility; is_mine?: boolean; for_parents?: boolean;
  created_at: string; updated_at: string; review: ReviewRecord;
}
export interface Check { code: string; level: "error" | "warn" | "info"; message_vi: string; step_index: number | null }
export interface Clip { clip_id?: string; text: string }
export interface StepPicture { photo_id: string; aspect?: number | null; focus?: Box | null; marks: Mark[]; origin?: string }
export interface LearningStep {
  step_index: number; term_vi: string; callout_vi: string;
  knowledge: { core_vi: string; more_vi: string; challenge_vi: string; answer_vi?: string };
  /** The picture the rings are on: the whole drawing with this step's part circled (or, in an older guide, the one picture). */
  photo?: StepPicture | null;
  /** The close-up of the part: shown large, the whole drawing small beside it. */
  closeup?: StepPicture | null;
  voice?: { core: Clip; more: Clip; challenge?: Clip | null; answer?: Clip | null };
  videos: { video_id: string; label_vi: string; author?: string; license?: string; source_url?: string; aspect?: number }[];
  embeds?: { label_vi: string; embed_url: string }[];
  tour: { label: string; clip: Clip }[];
}
export interface Learning { subject_id: string; steps: LearningStep[] }
export interface SubjectSummary { subject_id: string; step_count: number; has_draft: boolean; is_published: boolean; my_guides: number; in_review: number }
export interface MissingClip { clip_id: string; text: string }
export interface VoiceOption { voice_id: string; label_vi: string }
export interface AudioState { total: number; ready: number; failed: number; pending: number }
export interface VoiceState { voice_id: string; voices: VoiceOption[]; audio: AudioState }
export interface Workspace { builtin: Learning; preview: Learning; missing_audio: MissingClip[]; checks: Check[]; voice?: VoiceState }
export interface SystemGuide extends Workspace { draft: GuideDoc; is_published: boolean }
export interface GuideWorkspace extends Workspace { guide: GuideMeta & GuideDoc }
export interface LineStroke { shape: string; fill?: string | null; points: [number, number][] }
export interface UploadedPhoto { photo_id: string; aspect: number; meta: UploadMeta }

export interface Topic { topic_id: string; name_vi: string; builtin: boolean }
export type SubjectScope = "SCHOOL" | "PLATFORM";
/** A subject someone added from a picture. `strokes` has the drawing steps, each a list of lines, each a list of [x, y] in a 0-100 square. */
export interface NewSubjectMeta {
  subject_id: string; name_vi: string; topic_id: string | null; owner?: string; scope: SubjectScope; organization_id: string | null;
  topic_name?: string | null; status: GuideStatus; picture_id: string; step_count: number; is_mine?: boolean; review?: { by?: string; reason?: string }; created_at: string; updated_at: string;
}
export interface StepText { label_vi: string; instruction_vi: string }
export interface NewSubject extends Omit<NewSubjectMeta, "step_count"> { strokes: [number, number][][][]; texts: StepText[]; texts_done: boolean }

const base = "/api/guide-custom/v1";
const enc = encodeURIComponent;
const send = (method: string, body?: unknown): RequestInit => ({ method, body: body === undefined ? undefined : JSON.stringify(body) });

async function fetchMedia(path: string): Promise<string> {
  const response = await fetch(`${apiBaseUrl()}/api/parent/v1/${path}`, { headers: await authorizedHeaders(), cache: "no-cache" });
  if (!response.ok) throw new Error("MEDIA_UNAVAILABLE");
  return URL.createObjectURL(await response.blob());
}

export const guideApi = {
  async subjects(): Promise<SubjectSummary[]> {
    return data(await request<{ subjects: SubjectSummary[] }>(`${base}/subjects`)).subjects;
  },
  /** The strokes of a subject, one list per step, drawn in a 0–100 square: for the preview that draws itself. */
  async lineart(subjectId: string): Promise<LineStroke[][]> {
    return data(await request<{ steps: LineStroke[][] }>(`${base}/subjects/${enc(subjectId)}/lineart`)).steps;
  },
  /** The automatic split of the picture into drawing steps, the start of the step editor. */
  async drawingDraft(subjectId: string): Promise<DrawingLayer> {
    const body = data(await request<{ steps: DrawingStep[] }>(`${base}/subjects/${enc(subjectId)}/drawing-draft`));
    return { steps: body.steps };
  },
  async system(subjectId: string): Promise<SystemGuide> {
    return data(await request<SystemGuide>(`${base}/subjects/${enc(subjectId)}/system`));
  },
  async saveSystem(subjectId: string, draft: GuideDoc): Promise<Workspace> {
    return data(await request<Workspace>(`${base}/subjects/${enc(subjectId)}/system/draft`, send("PUT", draft)));
  },
  /** Sends the system draft to the review queue: another admin has to approve it before parents see it. */
  async publishSystem(subjectId: string): Promise<{ is_published: boolean; pending_review: string }> {
    return data(await request<{ is_published: boolean; pending_review: string }>(`${base}/subjects/${enc(subjectId)}/system/publish`, send("POST")));
  },
  /** Guides shared with the viewer: their school, all teachers, or approved for everyone. */
  async library(): Promise<GuideMeta[]> {
    return data(await request<{ guides: GuideMeta[] }>(`${base}/guides/library`)).guides;
  },
  async libraryGuide(guideId: string): Promise<GuideWorkspace> {
    return data(await request<GuideWorkspace>(`${base}/guides/library/${enc(guideId)}`));
  },
  async copyFromLibrary(guideId: string, name: string): Promise<GuideWorkspace> {
    return data(await request<GuideWorkspace>(`${base}/guides/library/${enc(guideId)}/copy`, send("POST", { name })));
  },
  async setVisibility(guideId: string, visibility: Exclude<Visibility, "PUBLIC">): Promise<GuideMeta> {
    return data(await request<{ guide: GuideMeta }>(`${base}/guides/${enc(guideId)}/visibility`, send("PUT", { visibility }))).guide;
  },
  async unpublishSystem(subjectId: string): Promise<void> {
    await request(`${base}/subjects/${enc(subjectId)}/system/publish`, send("DELETE"));
  },
  async guides(filter: { subject_id?: string; status?: GuideStatus; mine?: boolean } = {}): Promise<GuideMeta[]> {
    const query = new URLSearchParams(Object.entries(filter).filter(([, value]) => value).map(([key, value]) => [key, String(value)])).toString();
    return data(await request<{ guides: GuideMeta[] }>(`${base}/guides${query ? `?${query}` : ""}`)).guides;
  },
  async createGuide(subjectId: string, name: string, fromSystem: boolean): Promise<GuideWorkspace> {
    return data(await request<GuideWorkspace>(`${base}/guides`, send("POST", { subject_id: subjectId, name, from_system: fromSystem })));
  },
  async guide(guideId: string): Promise<GuideWorkspace> {
    return data(await request<GuideWorkspace>(`${base}/guides/${enc(guideId)}`));
  },
  async saveGuide(guideId: string, name: string, document: GuideDoc): Promise<GuideWorkspace> {
    return data(await request<GuideWorkspace>(`${base}/guides/${enc(guideId)}`, send("PUT", { name, document })));
  },
  async deleteGuide(guideId: string): Promise<void> {
    await request(`${base}/guides/${enc(guideId)}`, send("DELETE"));
  },
  async submit(guideId: string): Promise<GuideMeta> {
    return data(await request<{ guide: GuideMeta }>(`${base}/guides/${enc(guideId)}/submit`, send("POST"))).guide;
  },
  async approve(guideId: string): Promise<GuideMeta> {
    return data(await request<{ guide: GuideMeta }>(`${base}/guides/${enc(guideId)}/approve`, send("POST"))).guide;
  },
  async reject(guideId: string, reason: string): Promise<GuideMeta> {
    return data(await request<{ guide: GuideMeta }>(`${base}/guides/${enc(guideId)}/reject`, send("POST", { reason }))).guide;
  },
  async topics(): Promise<Topic[]> {
    return data(await request<{ topics: Topic[] }>(`${base}/topics`)).topics;
  },
  async addTopic(name: string): Promise<Topic> {
    return data(await request<{ topic: Topic }>(`${base}/topics`, send("POST", { name_vi: name }))).topic;
  },
  async renameTopic(topicId: string, name: string): Promise<Topic> {
    return data(await request<{ topic: Topic }>(`${base}/topics/${enc(topicId)}`, send("PUT", { name_vi: name }))).topic;
  },
  async removeTopic(topicId: string): Promise<void> {
    await request(`${base}/topics/${enc(topicId)}`, send("DELETE"));
  },
  async newSubjects(): Promise<NewSubjectMeta[]> {
    return data(await request<{ subjects: NewSubjectMeta[] }>(`${base}/new-subjects`)).subjects;
  },
  async newSubject(subjectId: string): Promise<NewSubject> {
    return data(await request<{ subject: NewSubject }>(`${base}/new-subjects/${enc(subjectId)}`)).subject;
  },
  /** Makes a subject from a picture: the server cleans it and cuts it into drawing steps, which can take a few seconds. */
  async createNewSubject(input: { file: File; name_vi: string; topic_id?: string; topic_name?: string; scope: SubjectScope }): Promise<NewSubject> {
    const form = new FormData();
    form.set("file", input.file); form.set("name_vi", input.name_vi); if (input.topic_id) form.set("topic_id", input.topic_id); else form.set("topic_name", input.topic_name ?? ""); form.set("scope", input.scope);
    return data(await request<{ subject: NewSubject }>(`${base}/new-subjects`, { method: "POST", body: form })).subject;
  },
  async editNewSubject(subjectId: string, change: { name_vi?: string; topic_id?: string }): Promise<NewSubject> {
    return data(await request<{ subject: NewSubject }>(`${base}/new-subjects/${enc(subjectId)}`, send("PUT", change))).subject;
  },
  async writeTexts(subjectId: string, steps: StepText[]): Promise<NewSubject> {
    return data(await request<{ subject: NewSubject }>(`${base}/new-subjects/${enc(subjectId)}/texts`, send("PUT", { steps }))).subject;
  },
  async submitNewSubject(subjectId: string): Promise<NewSubject> {
    return data(await request<{ subject: NewSubject }>(`${base}/new-subjects/${enc(subjectId)}/submit`, send("POST"))).subject;
  },
  /** What this person may approve: a school's subjects for its manager, any for an admin (never their own). */
  async subjectQueue(): Promise<NewSubject[]> {
    return data(await request<{ subjects: NewSubject[] }>(`${base}/new-subjects/review`)).subjects;
  },
  async approveNewSubject(subjectId: string): Promise<NewSubject> {
    return data(await request<{ subject: NewSubject }>(`${base}/new-subjects/${enc(subjectId)}/approve`, send("POST"))).subject;
  },
  async rejectNewSubject(subjectId: string, reason: string): Promise<NewSubject> {
    return data(await request<{ subject: NewSubject }>(`${base}/new-subjects/${enc(subjectId)}/reject`, send("POST", { reason }))).subject;
  },
  async deleteNewSubject(subjectId: string): Promise<void> {
    await request(`${base}/new-subjects/${enc(subjectId)}`, send("DELETE"));
  },
  /** The teacher's own photo: only the file is needed, there is no credit to fill in. */
  async upload(file: File): Promise<UploadedPhoto> {
    const form = new FormData();
    form.set("file", file);
    return data(await request<UploadedPhoto>(`${base}/photos`, { method: "POST", body: form }));
  },
  /** A picture needs the bearer token, so an <img src> cannot load it: fetch it and hand back an object URL. */
  async photoUrl(photoId: string): Promise<string> { return fetchMedia(`guide-photo/${enc(photoId)}.jpg`); },
  /** The recorded voice of one clip. A text with no recording has none: the preview then waits as long as it takes to read. */
  audioUrl(clipId: string): Promise<string> { return fetchMedia(`guide-audio/${enc(clipId)}.wav`); },
  /** The voices a guide can be read in, and the one the system uses. */
  async voices(): Promise<{ voices: VoiceOption[]; default: string; preview_voices?: VoiceOption[] }> {
    return data(await request<{ voices: VoiceOption[]; default: string; preview_voices?: VoiceOption[] }>(`${base}/voices`));
  },
  /** One sentence read right now by a cloud voice, for the teacher's listen button. Nothing is saved. Gives an object URL. */
  async speak(text: string, voiceId: string): Promise<string> {
    const headers = await authorizedHeaders(); // a Headers object: it cannot be spread
    headers.set("Content-Type", "application/json");
    const response = await fetch(`${apiBaseUrl()}${base}/voices/speak`, { method: "POST", headers, body: JSON.stringify({ text, voice_id: voiceId }) });
    if (!response.ok) throw new Error(response.status === 503 ? "VOICE_OFF" : response.status === 429 ? "VOICE_TOO_MANY" : "VOICE_FAILED");
    return URL.createObjectURL(await response.blob());
  },
  async setDefaultVoice(voiceId: string): Promise<string> {
    return data(await request<{ default: string }>(`${base}/voices/default`, send("PUT", { voice_id: voiceId }))).default;
  },
  /** Asks for one sentence in a voice. ``ready`` means the file exists already; ``queued`` means the worker will make it. */
  async previewVoice(text: string, voiceId: string): Promise<{ clip_id: string; state: "ready" | "queued" | "off" }> {
    return data(await request<{ clip_id: string; state: "ready" | "queued" | "off" }>(`${base}/voices/preview`, send("POST", { text, voice_id: voiceId })));
  },
  async voiceStatus(subjectId: string, guideId?: string): Promise<VoiceState> {
    const query = new URLSearchParams({ subject_id: subjectId, ...(guideId ? { guide_id: guideId } : {}) }).toString();
    return data(await request<VoiceState>(`${base}/voices/status?${query}`));
  },
  videoUrl(videoId: string): Promise<string> { return fetchMedia(`guide-video/${enc(videoId)}.webm`); },
};
