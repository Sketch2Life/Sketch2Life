import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { OccurrencePicker } from "../components/OccurrencePicker";
import { PageHeading } from "../../../shared/components/FeatureAvailability";
import { Alert, Button, formatDateTimeDdMmYyyy } from "../../../shared/ui";
import { FormActionBar } from "../components/FormActionBar";
import { BackendApiError } from "../../../shared/api/backendApi";
import { teacherOccurrenceApi, type Occurrence } from "../../../shared/api/teacherOccurrenceApi";
import { readTeacherPlayback } from "../../../shared/api/teacherPlayback";
import { teacherRunApi, type ProjectionReceipt, type TeacherRun } from "../../../shared/api/teacherRunApi";
import { ActionKeys } from "../services/actionKeys";
import { recalledSampleRun } from "../services/lastSampleRun";
import { copy, projectionCopy as text, projectionError } from "../services/teacherRunCopy";

export function TeacherProjectionPage() {
  const [params] = useSearchParams();
  const id = params.get("occurrence") ?? "";
  return <ProjectionForOccurrence key={id} id={id} />;
}

function ProjectionForOccurrence({ id }: { id: string }) {
  const valid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id);
  const [occ, setOcc] = useState<Occurrence | null>(null);
  const [run, setRun] = useState<TeacherRun | null>(null);
  const [receipt, setReceipt] = useState<ProjectionReceipt | null>(null);
  // The server's answer for a confirmation given earlier, per run and video version.
  const [earlier, setEarlier] = useState<{ version: string; confirmed: boolean } | null>(null);
  const [ack, setAck] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [url, setUrl] = useState("");
  const etag = useRef<string | undefined>(undefined);
  const occurrenceId = useRef(id);
  const revision = useRef<number | undefined>(undefined);
  const keys = useRef(new ActionKeys());
  const controller = useRef<AbortController | null>(null);
  const objectUrl = useRef("");
  const alive = useRef(true);
  const lock = useRef(false);
  const clearVideo = useCallback(() => { controller.current?.abort(); if (objectUrl.current) URL.revokeObjectURL(objectUrl.current); objectUrl.current = ""; setUrl(""); }, []);
  const fail = useCallback((cause: unknown) => { if (!alive.current) return; setError(projectionError(cause)); if (cause instanceof BackendApiError && cause.status === 404) { clearVideo(); setOcc(null); setRun(null); setReceipt(null); } }, [clearVideo]);
  const load = useCallback(async () => {
    if (occurrenceId.current !== id) { occurrenceId.current = id; etag.current = undefined; revision.current = undefined; setReceipt(null); setRun(null); }
    const [o, r] = await Promise.all([teacherOccurrenceApi.get(id, etag.current), teacherRunApi.active()]);
    if (!alive.current) return;
    if (o.etag) etag.current = o.etag;
    if (o.data) { if (revision.current !== undefined && revision.current !== o.data.revision) keys.current = new ActionKeys(); revision.current = o.data.revision; setOcc(o.data); }
    let current = "story_run" in r ? r.story_run : null;
    if ("story_run" in r && !current && o.data?.sample_video.run_ref) {
      const runId = o.data.sample_video.run_ref;
      const byId = await teacherRunApi.get(runId);
      if (!alive.current) return;
      current = byId.data && "story_run" in byId.data ? byId.data.story_run : null;
    }
    // Completed before any projection confirmation: no active run and no run_ref on the occurrence.
    const remembered = "story_run" in r && !current && !o.data?.sample_video.run_ref ? recalledSampleRun(id) : null;
    if (remembered) {
      try {
        const byId = await teacherRunApi.get(remembered);
        current = byId.data && "story_run" in byId.data ? byId.data.story_run : null;
      } catch (cause) {
        if (!(cause instanceof BackendApiError && cause.status === 404)) throw cause;
      }
      if (!alive.current) return;
    }
    setRun(current);
  }, [id]);
  useEffect(() => { alive.current = true; if (valid) void load().catch(fail); return () => { alive.current = false; controller.current?.abort(); if (objectUrl.current) URL.revokeObjectURL(objectUrl.current); }; }, [valid, load, fail]);
  const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
  const claimedForRun = !!occ && !!run && occ.sample_video.slot_state === "CLAIMED" && occ.sample_video.run_ref === run.run_id;
  const completedAt = run?.timeline?.find((event) => event.event === "RUN_COMPLETED")?.at;
  const claimTime = occ?.sample_video.claimed_at ? Date.parse(occ.sample_video.claimed_at) : Number.NaN;
  const completeTime = completedAt ? Date.parse(completedAt) : Number.NaN;
  const claimAfterComplete = run?.run_state === "COMPLETED" && claimedForRun && Number.isFinite(claimTime) && Number.isFinite(completeTime) && claimTime >= completeTime;
  const claimBeforeComplete = run?.run_state === "COMPLETED" && claimedForRun && Number.isFinite(claimTime) && Number.isFinite(completeTime) && claimTime < completeTime;
  const slotAvailable = occ?.sample_video.slot_state === "AVAILABLE";
  const slotUsable = slotAvailable || (run?.run_state === "VIDEO_READY" && claimedForRun) || claimAfterComplete;
  const ready = !!occ && !!run && run.occurrence_id === id && uuid.test(run.run_id) && ["VIDEO_READY", "COMPLETED"].includes(run.run_state) && run.video?.playback.state === "AVAILABLE" && !!run.video.current_generation_id && uuid.test(run.video.current_generation_id) && slotUsable && ["APPROVED", "SAMPLE_AVAILABLE", "SAMPLE_USED"].includes(occ.state);
  const generationId = run?.video?.current_generation_id ?? "";
  const fresh = ready && receipt?.run_id === run.run_id && receipt.generation_id === generationId ? receipt : null;
  const version = `${run?.run_id ?? ""}.${generationId}`;
  const answer = ready && earlier?.version === version ? earlier : null;
  const confirmed = !!fresh || !!answer?.confirmed;
  // Only a claimed sample slot can hold an earlier confirmation.
  const checking = ready && claimedForRun && !fresh && !answer;
  useEffect(() => {
    if (!checking) return;
    let active = true;
    // The server grants projection playback only for a current confirmation of this video, and the
    // grant writes nothing, so asking for one answers "already confirmed?". The token is not kept.
    teacherRunApi.projectionToken(id).then(
      () => { if (active) setEarlier({ version, confirmed: true }); },
      () => { if (active) setEarlier({ version, confirmed: false }); },
    );
    return () => { active = false; };
  }, [checking, id, version]);
  const videoPending = !!run && run.occurrence_id === id && ["VIDEO_ADMISSION_PENDING", "VIDEO_QUEUED", "VIDEO_GENERATING", "VIDEO_SAFETY_VALIDATING"].includes(run.run_state);
  async function refresh() {
    if (lock.current) return;
    lock.current = true; setBusy(true); setError(""); clearVideo(); setReceipt(null); setEarlier(null); setAck(false);
    try { await load(); }
    catch (cause) { fail(cause); }
    finally { lock.current = false; if (alive.current) setBusy(false); }
  }
  async function confirm() {
    if (!ready || !occ || (occ.sample_video.slot_state !== "AVAILABLE" && !claimedForRun) || !run?.video?.current_generation_id || !ack || lock.current) return;
    lock.current = true; setBusy(true); setError("");
    const fingerprint = [id, occ.revision, run.run_id, run.video.current_generation_id];
    try {
      const result = await teacherRunApi.projectionConfirm(id, occ.revision, run.run_id, run.video.current_generation_id, keys.current.key(...fingerprint));
      keys.current.settled(fingerprint); setReceipt(result); setAck(false); await load();
    } catch (cause) {
      keys.current.settled(fingerprint, cause); fail(cause);
      if (cause instanceof BackendApiError && cause.status === 409 && cause.code === "STALE_REVISION") { setReceipt(null); setEarlier(null); setAck(false); clearVideo(); try { await load(); } catch (next) { fail(next); } }
    } finally { lock.current = false; if (alive.current) setBusy(false); }
  }
  async function play() {
    if (!confirmed || !run || lock.current) return;
    lock.current = true; setBusy(true); setError(""); clearVideo(); const c = new AbortController(); controller.current = c;
    try { const blob = await readTeacherPlayback(run.run_id, c.signal, () => teacherRunApi.projectionToken(id)); if (!c.signal.aborted && alive.current) { objectUrl.current = URL.createObjectURL(blob); setUrl(objectUrl.current); } }
    catch (cause) {
      if (!c.signal.aborted) {
        // A refused playback means the confirmation no longer holds: ask again.
        if (cause instanceof BackendApiError && cause.status === 409) { setReceipt(null); setEarlier({ version, confirmed: false }); }
        fail(cause);
      }
    }
    finally { lock.current = false; if (alive.current) setBusy(false); }
  }
  const deadEnd = !!occ && !!run && run.occurrence_id === id && claimBeforeComplete;
  return (
    <div className="s2l-page teacher-workspace teacher-projection-page">
      <PageHeading
        eyebrow="Giáo viên · Buổi dạy"
        title={text.title}
        description="Xác nhận và phát video mẫu đã sẵn sàng cho cả lớp."
        action={<Link className="s2l-button" to="/teacher/t04-session-sketch-deck">{copy.back}</Link>}
      />
      {!valid && (
        <OccurrencePicker description="Chọn lớp và buổi dạy để chiếu video mẫu cho cả lớp." />
      )}
      {error && <Alert tone="danger">{error}</Alert>}
      {occ && (
        <div className="teacher-split teacher-projection-workspace">
          <section className="teacher-panel" aria-label="Chiếu cho lớp">
            <h2>{occ.title}</h2>
            {deadEnd ? (
              <Alert tone="warning">{text.deadEnd}</Alert>
            ) : !ready ? (
              <div className="cozy-form-stack">
                <Alert>{videoPending ? text.waiting : text.unavailable}</Alert>
                {videoPending && <Button type="button" disabled={busy} onClick={() => void refresh()}>{busy ? text.refreshing : text.refresh}</Button>}
              </div>
            ) : (
              <div className="teacher-panel-stack">
                {checking && <Alert>{text.checking}</Alert>}
                {!checking && !confirmed && (
                  <div className="teacher-projection-gate cozy-form-stack">
                    <div className="tp-form-section-intro">
                      <h3>1. Xác nhận video hiện tại</h3>
                      <p>{text.confirmationRequired}</p>
                    </div>
                    <label className="cozy-form-checkbox-card">
                      <input type="checkbox" checked={ack} onChange={(e) => setAck(e.target.checked)} />
                      <span>{text.acknowledgement}</span>
                    </label>
                    <FormActionBar hint={!ack ? "Đánh dấu xác nhận ở trên để bật nút chiếu cho lớp." : undefined}>
                      <Button type="button" variant="primary" disabled={!ack || busy} onClick={() => void confirm()}>{text.confirm}</Button>
                    </FormActionBar>
                  </div>
                )}
                {confirmed && (
                  <div className="teacher-projection-gate cozy-form-stack" data-s2l-presenting="true">
                    <div className="tp-form-section-intro">
                      <h3>Phát video cho lớp</h3>
                    </div>
                    <div className="cozy-form-stack">
                      <p className="s2l-note">{fresh ? `${text.confirmedCurrent} ${formatDateTimeDdMmYyyy(fresh.confirmed_at)}` : text.alreadyConfirmed}</p>
                      {fresh && !fresh.plan.is_current && <Alert tone="warning">{text.planNote}</Alert>}
                    </div>
                    <FormActionBar>
                      <Button type="button" variant="primary" disabled={busy} onClick={() => void play()}>{text.play}</Button>
                    </FormActionBar>
                  </div>
                )}
                {url && <video className="tp-run-video" controls controlsList="nodownload noremoteplayback" disablePictureInPicture src={url} />}
              </div>
            )}
          </section>
          <aside className="teacher-panel">
            <h2>Buổi dạy</h2>
            <p className="teacher-panel-copy">{occ.title}</p>
            <Link className="teacher-row-action" to="/teacher/t04-session-sketch-deck">{copy.back}</Link>
          </aside>
        </div>
      )}
    </div>
  );
}
