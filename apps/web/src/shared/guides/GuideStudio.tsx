import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, Plus, Trash2 } from "lucide-react";
import { Alert, Button, FormField, StatusBadge } from "../ui";
import { GuideGallery } from "./GuideGallery";
import { GuideTopics } from "./GuideTopics";
import { NewSubjectDialog } from "./NewSubjectDialog";
import { NewSubjectView } from "./NewSubjectView";
import { GuideSubjectReview } from "./GuideSubjectReview";
import { GuideWorkbench } from "./GuideWorkbench";
import { guideApi, type GuideDoc, type GuideMeta, type GuideStatus, type GuideWorkspace, type NewSubject, type NewSubjectMeta, type SubjectSummary, type SystemGuide, type Topic } from "./guideApi";
import { STATUS_LABELS, VISIBILITY_LABELS, draftProblems, errorsOf, subjectName } from "./guideEditorLogic";
import "./guide-studio.css";

type Role = "teacher" | "admin";
type View = { kind: "home" } | { kind: "detail"; subject: string } | { kind: "system"; subject: string } | { kind: "mine"; guideId: string } | { kind: "review"; guideId: string } | { kind: "library"; guideId: string } | { kind: "topics" } | { kind: "subject"; subjectId: string };

const errorText = (cause: unknown) => (cause instanceof Error ? cause.message : "Có lỗi xảy ra. Hãy thử lại.");
const LOCKED = new Set<GuideStatus>(["IN_REVIEW", "APPROVED", "PUBLISHED"]);
const TONE: Record<GuideStatus, "neutral" | "warn" | "success" | "danger"> = {
  DRAFT: "neutral", IN_REVIEW: "warn", PUBLISHED: "success", APPROVED: "success", REJECTED: "danger",
};

/** Drawing guides for a subject. A teacher keeps their own and sends them for review; an admin edits the system guide
 *  and reviews what teachers send. Shown as a tab of the drawing catalogue page. */
export function GuideStudio({ role }: { role: Role }) {
  const [view, setView] = useState<View>({ kind: "home" });
  const [subjects, setSubjects] = useState<SubjectSummary[]>([]);
  const [mine, setMine] = useState<GuideMeta[]>([]);
  const [queue, setQueue] = useState<GuideMeta[]>([]);
  const [library, setLibrary] = useState<GuideMeta[]>([]);
  const [topics, setTopics] = useState<Topic[]>([]);
  const [newSubjects, setNewSubjects] = useState<NewSubjectMeta[]>([]);
  const [subject, setSubject] = useState<NewSubject | null>(null);
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: "success" | "danger"; text: string } | null>(null);
  const [dirty, setDirty] = useState(false);
  const [system, setSystem] = useState<SystemGuide | null>(null);
  const [work, setWork] = useState<GuideWorkspace | null>(null);
  const [doc, setDoc] = useState<GuideDoc | null>(null);
  const [localName, setLocalName] = useState("");
  const [reason, setReason] = useState("");

  const say = (tone: "success" | "danger", text: string) => setMessage({ tone, text });
  const fail = (cause: unknown) => say("danger", errorText(cause));

  const refresh = useCallback(async () => {
    const [nextSubjects, nextMine, nextQueue, nextLibrary, nextTopics, nextNew] = await Promise.all([
      guideApi.subjects(), guideApi.guides({ mine: true }), role === "admin" ? guideApi.guides({ status: "IN_REVIEW" }) : Promise.resolve([]),
      guideApi.library(), guideApi.topics(), guideApi.newSubjects(),
    ]);
    setSubjects(nextSubjects); setMine(nextMine); setQueue(nextQueue); setLibrary(nextLibrary); setTopics(nextTopics); setNewSubjects(nextNew);
  }, [role]);
  useEffect(() => { refresh().catch(fail); }, [refresh]);

  const run = async (action: () => Promise<void>, done?: string) => {
    setBusy(true);
    try { await action(); if (done) say("success", done); }
    catch (cause) { fail(cause); }
    finally { setBusy(false); }
  };
  const go = (next: View) => {
    if (dirty && !window.confirm("Thay đổi chưa lưu sẽ mất. Tiếp tục?")) return;
    setDirty(false); setMessage(null); setView(next);
  };

  useEffect(() => {
    if (view.kind === "subject") {
      void run(async () => { setSubject(await guideApi.newSubject(view.subjectId)); });
    } else if (view.kind === "system" || view.kind === "detail") {
      void run(async () => { const loaded = await guideApi.system(view.subject); setSystem(loaded); setDoc(loaded.draft); setWork(null); });
    } else if (view.kind === "mine" || view.kind === "review" || view.kind === "library") {
      void run(async () => {
        const loaded = view.kind === "library" ? await guideApi.libraryGuide(view.guideId) : await guideApi.guide(view.guideId);
        setWork(loaded); setDoc(loaded.guide); setLocalName(loaded.guide.name); setSystem(null); setReason("");
      });
    }
  }, [view]);

  const edit = (next: GuideDoc) => { setDoc(next); setDirty(true); setMessage(null); };
  const create = (subject: string, fromSystem: boolean, name?: string) => run(async () => {
    const made = await guideApi.createGuide(subject, name ?? (fromSystem ? `${subjectName(subject)} của tôi` : `${subjectName(subject)} (bản trống)`), fromSystem);
    await refresh(); setView({ kind: "mine", guideId: made.guide.guide_id });
  });
  const takeFromLibrary = () => work && run(async () => {
    const copy = await guideApi.copyFromLibrary(work.guide.guide_id, `${work.guide.name}`.slice(0, 60));
    await refresh(); setView({ kind: "mine", guideId: copy.guide.guide_id });
  }, "Đã lưu về bản của tôi.");
  const share = (visibility: "PRIVATE" | "SCHOOL" | "TEACHERS" | "PARENTS") => work && run(async () => {
    const saved = await guideApi.setVisibility(work.guide.guide_id, visibility);
    setWork({ ...work, guide: { ...work.guide, visibility: saved.visibility, status: saved.status } }); await refresh();
  }, visibility === "PRIVATE" ? "Đã chuyển về riêng tư." : visibility === "PARENTS" ? "Đã gửi admin duyệt. Duyệt xong phụ huynh sẽ thấy bài này." : "Đã chia sẻ.");
  const copyTo = (title: string) => doc && run(async () => {
    const copy = await guideApi.createGuide(doc.subject_id, title.slice(0, 60), false);
    await guideApi.saveGuide(copy.guide.guide_id, title.slice(0, 60), doc);
    await refresh(); setDirty(false); setView({ kind: "mine", guideId: copy.guide.guide_id });
  }, "Đã lưu thành bản mới.");
  const saveMine = () => doc && work && run(async () => {
    const saved = await guideApi.saveGuide(work.guide.guide_id, localName, doc);
    setWork(saved); setDoc(saved.guide); setDirty(false); await refresh();
  }, "Đã lưu.");
  const submit = () => work && run(async () => {
    await guideApi.submit(work.guide.guide_id); setDirty(false); await refresh();
    const loaded = await guideApi.guide(work.guide.guide_id); setWork(loaded); setDoc(loaded.guide);
  }, "Đã gửi duyệt.");
  const remove = () => work && window.confirm("Xóa hướng dẫn này?") && run(async () => {
    await guideApi.deleteGuide(work.guide.guide_id); setDirty(false); await refresh(); setView({ kind: "home" });
  }, "Đã xóa.");
  const saveSystem = () => doc && system && run(async () => {
    const saved = await guideApi.saveSystem(system.draft.subject_id, doc); setSystem({ ...system, ...saved, draft: doc }); setDirty(false);
  }, "Đã lưu nháp.");
  const publishSystem = () => system && run(async () => {
    await guideApi.publishSystem(system.draft.subject_id); await refresh();
  }, "Đã gửi cho admin khác duyệt. Bản này chỉ hiện cho phụ huynh sau khi được duyệt.");
  const unpublishSystem = () => system && run(async () => {
    await guideApi.unpublishSystem(system.draft.subject_id); setSystem({ ...system, is_published: false }); await refresh();
  }, "Đã gỡ, dùng bản gốc.");
  const approve = () => work && run(async () => { await guideApi.approve(work.guide.guide_id); await refresh(); setView({ kind: "home" }); }, "Đã duyệt và xuất bản.");
  const reject = () => work && run(async () => { await guideApi.reject(work.guide.guide_id, reason); await refresh(); setView({ kind: "home" }); }, "Đã trả lại giáo viên.");

  // Saving only needs well-formed rows; sending or publishing also needs every rule check to pass.
  const invalid = (doc ? draftProblems(doc).length : 0) > 0;
  const checks = work?.checks ?? system?.checks ?? [];
  const blocked = invalid || errorsOf(checks).length > 0;

  const saveMark = (locked = false) => (
    <span className={`gs-save${dirty ? " is-dirty" : ""}`} role="status" aria-live="polite">
      {locked ? "Đang khóa" : busy ? "Đang xử lý…" : dirty ? "● Chưa lưu" : "✓ Đã lưu"}
    </span>
  );
  const back = view.kind !== "home" && (
    <Button variant="ghost" size="sm" iconLeft={<ArrowLeft size={16} aria-hidden="true" />} onClick={() => go({ kind: "home" })}>Danh sách</Button>
  );

  return (
    <div className="gs">
      {message && <Alert tone={message.tone}>{message.text}</Alert>}

      {view.kind === "home" && (
        <GuideGallery role={role} subjects={subjects} mine={mine} queue={queue}
          library={library} busy={busy} onLibrary={(guideId) => go({ kind: "library", guideId })}
          newSubjects={newSubjects} onNew={() => setCreating(true)} onNewSubject={(subjectId) => go({ kind: "subject", subjectId })} onTopics={() => go({ kind: "topics" })} onDecided={() => { refresh().catch(fail); }}
          onSaveSubject={(subject) => create(subject, true)}
          onSaveShared={(item) => run(async () => {
            const copy = await guideApi.copyFromLibrary(item.guide_id, item.name.slice(0, 60));
            await refresh(); setView({ kind: "mine", guideId: copy.guide.guide_id });
          }, "Đã lưu về bản của tôi.")}
          onSubject={(subject) => go({ kind: "detail", subject })} onMine={(guideId) => go({ kind: "mine", guideId })}
          onReview={(guideId) => go({ kind: "review", guideId })} onEditSystem={(subject) => go({ kind: "system", subject })} />
      )}

      {view.kind === "detail" && system && doc && (
        <GuideWorkbench workspace={system} doc={doc} onDoc={() => undefined} onError={(text) => say("danger", text)} busy={busy} readOnlyReview detail
          header={<>{back}<h2 className="gs-title">{subjectName(system.draft.subject_id)}</h2>
            {system.is_published && <StatusBadge tone="success">Đã sửa</StatusBadge>}</>}
          reviewActions={<section className="gs-card gs-use">
            <div className="gs-use-text">
              <h3>Dùng hướng dẫn này</h3>
              <p className="gs-note">Lưu về thành bản của bạn để sửa chữ, khoanh lại và thêm video, rồi gửi duyệt hoặc chia sẻ. Bản gốc không đổi.</p>
            </div>
            <div className="gs-use-buttons">
              <Button variant="primary" iconLeft={<Plus size={16} aria-hidden="true" />} disabled={busy} onClick={() => create(system.draft.subject_id, true)}>Lưu về bản của tôi</Button>
              {role === "admin" && <Button disabled={busy} onClick={() => go({ kind: "system", subject: system.draft.subject_id })}>Soạn bản hệ thống</Button>}
            </div>
          </section>} />
      )}

      {view.kind === "system" && system && doc && (
        <GuideWorkbench workspace={system} doc={doc} onDoc={edit} onError={(text) => say("danger", text)} busy={busy} isAdmin={role === "admin"}
          header={<>{back}<h2 className="gs-title">{subjectName(system.draft.subject_id)} · bản hệ thống{system.is_published ? " · đã sửa" : ""}</h2>{saveMark()}</>}
          actions={<>
            <Button variant={dirty ? "primary" : "secondary"} onClick={saveSystem} disabled={busy || !dirty || invalid}>Lưu nháp</Button>
            <Button variant={dirty ? "secondary" : "primary"} onClick={publishSystem} disabled={busy || dirty || doc.steps.length === 0 || blocked} title={dirty ? "Hãy lưu nháp trước." : "Cần một admin khác duyệt"}>Gửi duyệt</Button>
          </>}
          more={<>
            <Button variant="ghost" onClick={() => copyTo(`${subjectName(system.draft.subject_id)} (bản sao)`)} disabled={busy}>Lưu thành bản của tôi</Button>
            {system.is_published && <Button variant="ghost" onClick={unpublishSystem} disabled={busy}>Gỡ</Button>}
          </>} />
      )}

      {view.kind === "mine" && work && doc && (
        <GuideWorkbench workspace={work} doc={doc} onDoc={edit} onError={(text) => say("danger", text)} busy={busy} locked={LOCKED.has(work.guide.status)} guideId={work.guide.guide_id} isAdmin={role === "admin"}
          header={<>{back}
            <input className="cozy-input gs-name" aria-label="Tên hướng dẫn" placeholder="Tên hướng dẫn" value={localName} maxLength={60} disabled={LOCKED.has(work.guide.status)} onChange={(event) => { setLocalName(event.target.value); setDirty(true); }} />
            <StatusBadge tone={TONE[work.guide.status]}>{STATUS_LABELS[work.guide.status]}</StatusBadge>
            {saveMark(LOCKED.has(work.guide.status))}
            {work.guide.status === "APPROVED"
              ? <StatusBadge tone="success">{work.guide.visibility === "PARENTS" ? VISIBILITY_LABELS.PARENTS : VISIBILITY_LABELS.PUBLIC}</StatusBadge>
              : (
                <label className="gs-share">Ai xem được
                  <select className="cozy-input" aria-label="Ai xem được bài này" value={work.guide.visibility === "SCHOOL" || work.guide.visibility === "TEACHERS" || (work.guide.visibility === "PARENTS" && work.guide.status === "IN_REVIEW") ? work.guide.visibility : work.guide.status === "IN_REVIEW" && work.guide.for_parents ? "PARENTS" : "PRIVATE"}
                    disabled={busy || dirty || LOCKED.has(work.guide.status) || invalid}
                    title={dirty ? "Hãy lưu trước khi đổi người xem." : "Chia sẻ cho phụ huynh cần admin duyệt. Gửi duyệt để thay bản hệ thống."}
                    onChange={(event) => share(event.target.value as "PRIVATE" | "SCHOOL" | "TEACHERS" | "PARENTS")}>
                    <option value="PRIVATE">{VISIBILITY_LABELS.PRIVATE}</option>
                    <option value="SCHOOL">{VISIBILITY_LABELS.SCHOOL}</option>
                    <option value="TEACHERS">{VISIBILITY_LABELS.TEACHERS}</option>
                    <option value="PARENTS">{VISIBILITY_LABELS.PARENTS} (admin duyệt)</option>
                  </select>
                </label>
              )}
            {work.guide.status === "REJECTED" && work.guide.review.reason && <p className="gs-reason">Lý do trả lại: {work.guide.review.reason}</p>}
          </>}
          actions={<>
            <Button variant={dirty ? "primary" : "secondary"} onClick={saveMine} disabled={busy || !dirty || invalid || LOCKED.has(work.guide.status)}>Lưu</Button>
            <Button variant={dirty ? "secondary" : "primary"} onClick={submit} disabled={busy || dirty || blocked || LOCKED.has(work.guide.status) || doc.steps.length === 0} title={dirty ? "Hãy lưu trước." : undefined}>Gửi duyệt</Button>
          </>}
          more={<>
            <Button variant="ghost" onClick={() => copyTo(`${localName} (bản sao)`)} disabled={busy}>Lưu thành bản mới</Button>
            <Button variant="ghost" iconLeft={<Trash2 size={16} aria-hidden="true" />} onClick={remove} disabled={busy || work.guide.status === "IN_REVIEW"}>Xóa</Button>
          </>} />
      )}

      {view.kind === "topics" && (
        <>
          <div className="gs-card gs-bar"><div className="gs-bar-name">{back}<h2 className="gs-title">Chủ đề và chủ thể</h2></div></div>
          <GuideTopics topics={topics} subjects={newSubjects} builtin={subjects.map((item) => item.subject_id)} busy={busy}
            onChanged={() => { refresh().catch(fail); }} onError={(text) => say("danger", text)} onOpenSubject={(subjectId) => go({ kind: "subject", subjectId })} />
        </>
      )}

      {view.kind === "subject" && subject && (
        <>
          <div className="gs-card gs-bar"><div className="gs-bar-name">{back}<h2 className="gs-title">{subject.name_vi}</h2></div></div>
          <NewSubjectView subject={subject} topics={topics} busy={busy}
            onSave={(change) => run(async () => { setSubject(await guideApi.editNewSubject(subject.subject_id, change)); await refresh(); }, "Đã lưu.")}
            onTexts={(steps) => run(async () => { setSubject(await guideApi.writeTexts(subject.subject_id, steps)); await refresh(); }, "Đã lưu chữ.")}
            onSubmit={() => run(async () => { setSubject(await guideApi.submitNewSubject(subject.subject_id)); await refresh(); }, "Đã gửi duyệt.")}
            onDelete={() => window.confirm("Xóa chủ thể này?") && run(async () => { await guideApi.deleteNewSubject(subject.subject_id); await refresh(); setView({ kind: "home" }); }, "Đã xóa.")} />
        </>
      )}

      {view.kind === "library" && work && doc && (
        <GuideWorkbench workspace={work} doc={doc} onDoc={() => undefined} onError={(text) => say("danger", text)} busy={busy} readOnlyReview detail
          header={<>{back}<h2 className="gs-title">{work.guide.name} · {subjectName(work.guide.subject_id)}</h2>
            <StatusBadge tone="neutral">{VISIBILITY_LABELS[work.guide.visibility ?? "PUBLIC"]}</StatusBadge></>}
          reviewActions={<section className="gs-card gs-use">
            <div className="gs-use-text">
              <h3>Dùng bài này</h3>
              <p className="gs-note">Lưu về thành bản của bạn để sửa theo ý mình. Bản gốc không bị thay đổi.</p>
            </div>
            <div className="gs-use-buttons">
              <Button variant="primary" iconLeft={<Plus size={16} aria-hidden="true" />} disabled={busy} onClick={takeFromLibrary}>Lưu về bản của tôi</Button>
            </div>
          </section>} />
      )}

      {view.kind === "review" && work && doc && (
        <GuideWorkbench workspace={work} doc={doc} onDoc={() => undefined} onError={(text) => say("danger", text)} busy={busy} readOnlyReview
          header={<>{back}<h2 className="gs-title">{work.guide.name} · {subjectName(work.guide.subject_id)}</h2></>}
          reviewActions={<section className="gs-card">
            <header><h3>Quyết định</h3></header>
            <div className="gs-body">
              <FormField label="Lý do trả lại"><textarea className="cozy-textarea" rows={2} value={reason} maxLength={300} onChange={(event) => setReason(event.target.value)} /></FormField>
              <div className="gs-row">
                <Button variant="primary" onClick={approve} disabled={busy || errorsOf(work.checks).length > 0}>Duyệt</Button>
                <Button onClick={reject} disabled={busy || !reason.trim()}>Trả lại</Button>
              </div>
            </div>
          </section>} />
      )}
      <NewSubjectDialog open={creating} onOpenChange={setCreating} role={role} topics={topics}
        onCreated={(made) => { void refresh().catch(fail); say("success", "Đã cắt ảnh thành các bước vẽ."); setSubject(made); setView({ kind: "subject", subjectId: made.subject_id }); }} />
    </div>
  );
}
