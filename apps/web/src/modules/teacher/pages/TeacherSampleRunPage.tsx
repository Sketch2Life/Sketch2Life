import { TeacherRunInputs } from "../components/TeacherRunInputs";
import { TeacherRunStory } from "../components/TeacherRunStory";
import { TeacherRunVideo } from "../components/TeacherRunVideo";
import { TeacherRunWaiting } from "../components/TeacherRunWaiting";
import { FormActionBar } from "../components/FormActionBar";
import runner from "../assets/video-loading-runner.gif";
import runnerStill from "../assets/video-loading-runner-static.png";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { OccurrencePicker } from "../components/OccurrencePicker";
import { PageHeading } from "../../../shared/components/FeatureAvailability";
import { Alert, Button, ConfirmDialog, StatusBadge } from "../../../shared/ui";
import { teacherStatusMeta } from "../services/teacherStatus";
import { BackendApiError, configuredOrganizationId } from "../../../shared/api/backendApi";
import { teacherOccurrenceApi, type Occurrence, type PlanRevision } from "../../../shared/api/teacherOccurrenceApi";
import { teacherRunApi, type ChildSelection, type RunResponse, type TeacherRun } from "../../../shared/api/teacherRunApi";
import type { VideoProgress } from "../../../shared/api/teacherRunApi";
import { videoEtaText, videoStageText } from "../services/videoWait";
import { teacherQuotaApi } from "../../../shared/api/teacherQuotaApi";
import { ActionKeys } from "../services/actionKeys";
import { shownChildName } from "../../../shared/api/teacherRosterApi";
import { recalledSampleRun, rememberSampleRun } from "../services/lastSampleRun";
import { ageLabel, copy, deleteErrorCopy, errorCopy, stateLabel, storyVideoCopy } from "../services/teacherRunCopy";
import { drawingRefusal, storyRefusal, availableActions, shouldPoll, waitingForFirstStory } from "../services/teacherRunLogic";

type PendingRunAction = {
  kind: "cancel" | "delete";
  occurrenceId: string;
  runId: string;
  runRevision: number;
  runState: string;
};

const WAITING_CAPTIONS = [
  "Đang đọc kịch bản của bạn…",
  "Đang vẽ từng cảnh một…",
  "Thêm chút màu cho khu vườn…",
  "Ghép các cảnh lại với nhau…",
  "Kiểm tra lại cho thật an toàn…",
  "Sắp xong rồi, chờ một chút nhé!",
];

function SampleVideoWaiting({ text, progress }: { text: string; progress?: VideoProgress | null }) {
  return <div className="teacher-sample-waiting"><span className="teacher-sample-live" role="status">{text}</span><div className="teacher-sample-loader" aria-hidden="true">
    <div className="teacher-sample-runner"><picture><source media="(prefers-reduced-motion: reduce)" srcSet={runnerStill} /><img src={runner} alt="" /></picture></div>
    <div className="teacher-sample-shimmer"><i /></div>
    {progress
      ? <div className="teacher-sample-progress"><strong>{videoStageText(progress)}</strong><span>{videoEtaText(progress.eta_seconds)}</span></div>
      : <div className="teacher-sample-captions">{WAITING_CAPTIONS.map((c) => <span key={c}>{c}</span>)}</div>}
    <p className="teacher-sample-wait-note">Bạn có thể để trang này mở và làm việc khác.</p>
  </div></div>;
}

export function TeacherSampleRunPage() {
  const [params] = useSearchParams();
  const id = params.get("occurrence") ?? "";
  return <SampleRunForOccurrence key={id} id={id} />;
}

function SampleRunForOccurrence({ id }: { id: string }) {
  const activitySelectId = useId();
  const quotaOrganizationId = configuredOrganizationId();
  const valid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id);
  const [occ, setOcc] = useState<Occurrence | null>(null);
  const [plan, setPlan] = useState<PlanRevision | null>(null);
  const [selection, setSelection] = useState<ChildSelection | null>(null);
  const [selectionReady, setSelectionReady] = useState(false);
  const [activity, setActivity] = useState("");
  const [run, setRun] = useState<TeacherRun | null>(null);
  const [lifecycle, setLifecycle] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [purgeState, setPurgeState] = useState("");
  const [quotaBalance, setQuotaBalance] = useState<string>(quotaOrganizationId ? copy.quotaLoading : copy.quotaUnavailable);
  const [now, setNow] = useState(0);
  const [planFenceRunId, setPlanFenceRunId] = useState<string | null>(null);
  const [pendingRunAction, setPendingRunAction] = useState<PendingRunAction | null>(null);
  const [pollExpired, setPollExpired] = useState(false);
  const pollStart = useRef<{ id: string; at: number } | null>(null);
  const keys = useRef(new ActionKeys());
  const runEtag = useRef<string | undefined>(undefined);
  const runEtagId = useRef<string | undefined>(undefined);
  const selectionEtag = useRef<string | undefined>(undefined);
  const occurrenceEtag = useRef<string | undefined>(undefined);
  const lock = useRef(false);

  const fail = useCallback((cause: unknown) => {
    setError(errorCopy(cause));
    if (cause instanceof BackendApiError && cause.status === 404) {
      setRun(null); setSelection(null); setOcc(null); setPlan(null); setLifecycle(""); setPurgeState("");
    }
  }, []);

  const applyRun = useCallback((value: RunResponse) => {
    setSelection(null);
    setSelectionReady(false);
    if ("lifecycle" in value) {
      setRun(null); setLifecycle(value.lifecycle.run_state); setPurgeState(value.lifecycle.purge_state); setPlanFenceRunId(null);
    } else {
      setLifecycle(""); setPurgeState(""); setRun(value.story_run);
      setPlanFenceRunId((current) => current && value.story_run?.run_id !== current ? null : current);
    }
  }, []);

  const loadOccurrence = useCallback(async (): Promise<Occurrence | null> => {
    const result = await teacherOccurrenceApi.get(id, occurrenceEtag.current);
    if (result.etag) occurrenceEtag.current = result.etag;
    if (result.data) {
      setOcc(result.data);
      if (result.data.approved_plan) {
        const p = await teacherOccurrenceApi.getPlan(id, result.data.approved_plan.revision_no);
        setPlan(p.data);
      } else setPlan(null);
    }
    return result.data;
  }, [id]);

  const active = useCallback(async () => {
    const response = await teacherRunApi.active();
    if ("lifecycle" in response) {
      setRun(null); setLifecycle(response.lifecycle.run_state); setPurgeState(response.lifecycle.purge_state);
    } else {
      setRun(response.story_run); setLifecycle(""); setPurgeState("");
    }
    return response;
  }, []);

  const refreshRun = useCallback(async (runId: string, signal?: AbortSignal, force = false): Promise<TeacherRun | null> => {
    if (force || runEtagId.current !== runId) {
      runEtagId.current = runId;
      runEtag.current = undefined;
    }
    try {
      const result = await teacherRunApi.get(runId, runEtag.current, signal);
      if (result.etag) runEtag.current = result.etag;
      if (result.data) {
        applyRun(result.data);
        return "story_run" in result.data ? result.data.story_run : null;
      }
    } catch (e) {
      if (!(e instanceof Error && e.name === "AbortError")) fail(e);
    }
    return null;
  }, [applyRun, fail]);

  useEffect(() => {
    let alive = true;
    async function load() {
      setLoading(true); setError(""); setRun(null); setSelection(null); setOcc(null); setPlan(null);
      setLifecycle(""); setPurgeState(""); setPlanFenceRunId(null);
      runEtag.current = undefined; runEtagId.current = undefined;
      if (valid) {
        try {
          const [current, occurrence] = await Promise.all([active(), loadOccurrence()]);
          if (alive && "story_run" in current && !current.story_run && occurrence?.sample_video.run_ref) {
            await refreshRun(occurrence.sample_video.run_ref);
          } else if (alive && "story_run" in current && !current.story_run) {
            // A finished sample that was not yet shown to the class has no active run and no run_ref.
            const remembered = recalledSampleRun(id);
            if (remembered) {
              try {
                const byId = await teacherRunApi.get(remembered);
                if (alive && byId.data && "story_run" in byId.data && byId.data.story_run?.run_state === "COMPLETED" && byId.data.story_run.occurrence_id === id) applyRun(byId.data);
              } catch (e) {
                if (!(e instanceof BackendApiError && e.status === 404)) throw e;
              }
            }
          }
        } catch (e) {
          if (alive) fail(e);
        }
      }
      if (alive) setLoading(false);
    }
    void load();
    return () => { alive = false; };
  }, [valid, id, active, loadOccurrence, refreshRun, applyRun, fail]);

  useEffect(() => {
    if (!selection?.confirmation_expires_at || selection.state !== "CONFIRMED") return;
    const delay = Date.parse(selection.confirmation_expires_at) - Date.now();
    const timer = setTimeout(() => setNow(Date.now()), Math.max(0, Math.min(delay, 2147483647)));
    return () => clearTimeout(timer);
  }, [selection]);

  useEffect(() => {
    let alive = true;
    if (!quotaOrganizationId) return () => { alive = false; };
    teacherQuotaApi.getMyVideoQuota(quotaOrganizationId)
      .then((value) => { if (alive) setQuotaBalance(!value.allocation || !value.allocation.active ? copy.noQuota : copy.quotaBalance(value.allocation.available_units)); })
      .catch((cause: unknown) => { if (alive) setQuotaBalance(cause instanceof BackendApiError && cause.status === 503 ? copy.quotaServiceUnavailable : copy.quotaUnavailable); });
    return () => { alive = false; };
  }, [quotaOrganizationId]);

  const sampleRunId = run && run.occurrence_id === id ? run.run_id : null;
  useEffect(() => { if (sampleRunId) rememberSampleRun(id, sampleRunId); }, [id, sampleRunId]);

  const pollingRunId = run && run.occurrence_id === id && shouldPoll(run) ? run.run_id : null;
  const pollingState = run?.run_state;
  useEffect(() => {
    if (!pollingRunId) { pollStart.current = null; setPollExpired(false); return; }
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    let delay = 2000;
    const marker = `${pollingRunId}:${pollingState}`;
    if (pollStart.current?.id !== marker) {
      pollStart.current = { id: marker, at: Date.now() };
      setPollExpired(false);
    }
    if (pollExpired) return;
    const deadline = pollStart.current.at + 600_000;
    const tick = () => {
      timer = setTimeout(() => {
        if (Date.now() >= deadline) { setPollExpired(true); return; }
        if (document.hidden) { tick(); return; }
        void (async () => { if (!controller.signal.aborted) await refreshRun(pollingRunId, controller.signal); })()
          .finally(() => { if (!controller.signal.aborted) { delay = Math.min(delay * 2, 10000); tick(); } });
      }, Math.min(delay, deadline - Date.now()));
    };
    tick();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [pollingRunId, pollingState, refreshRun, pollExpired]);

  async function command<T>(fingerprint: unknown[], action: (key: string) => Promise<T>): Promise<T | undefined> {
    if (lock.current) return;
    lock.current = true; setBusy(true); setError("");
    try {
      const value = await action(keys.current.key(...fingerprint));
      keys.current.settled(fingerprint);
      return value;
    } catch (e) {
      keys.current.settled(fingerprint, e);
      throw e;
    } finally {
      lock.current = false; setBusy(false);
    }
  }

  async function readSelection(value: ChildSelection) {
    if (!value.selection_id) { setSelection(value); setSelectionReady(false); return; }
    const result = await teacherRunApi.getSelection(id, value.selection_id, selectionEtag.current);
    if (result.etag) selectionEtag.current = result.etag;
    const next = result.data ?? value;
    setSelection(next);
    setSelectionReady(next.state === "OPEN" && !!next.child);
  }

  async function draw() {
    try {
      selectionEtag.current = undefined;
      const result = await command(["draw", id], (key) => teacherRunApi.draw(id, key));
      if (result) { setSelection(result); await readSelection(result); }
    } catch (e) { fail(e); }
  }

  async function confirm() {
    if (!selection?.selection_id || selection.revision === null || !selection.selection_sha256) return;
    const s = selection;
    try {
      const result = await command(["confirm", id, s.selection_id, s.revision, s.selection_sha256], (key) => teacherRunApi.confirmSelection(id, s.selection_id!, s.revision!, s.selection_sha256!, key));
      if (result) { setSelection(result); setSelectionReady(false); }
    } catch (e) {
      fail(e);
      if (e instanceof BackendApiError && e.code === "STALE_REVISION") {
        try { selectionEtag.current = undefined; await readSelection(s); } catch (err) { fail(err); }
      }
    }
  }

  const [sampleExists, setSampleExists] = useState(false);
  async function create() {
    if (!selection?.child || !selection.selection_id || !selection.selection_sha256 || !selection.plan || !activity || !selection.confirmation_expires_at || Date.parse(selection.confirmation_expires_at) <= Date.now()) return;
    const input = { profile_ref: { kind: "MANAGED_PROFILE" as const, id: selection.child.profile_id }, occurrence_id: id, plan: selection.plan, activity_id: activity, selection_id: selection.selection_id, selection_sha256: selection.selection_sha256 };
    try {
      const response = await command(["create", input], (key) => teacherRunApi.create(input, key));
      if (response) applyRun(response);
    } catch (e) {
      if (e instanceof BackendApiError && e.code === "ACTIVE_RUN_EXISTS") {
        try {
          setSelection(null);
          const current = await active();
          if ("story_run" in current && !current.story_run) setError(copy.active);
        } catch (err) { fail(err); }
      } else {
        fail(e);
        if (e instanceof BackendApiError && e.code === "SAMPLE_VIDEO_ALREADY_EXISTS") setSampleExists(true);
        if (e instanceof BackendApiError && e.code === "STALE_REVISION") {
          try { await loadOccurrence(); selectionEtag.current = undefined; await readSelection(selection); } catch (err) { fail(err); }
        }
      }
    }
  }

  async function storyVideoCommand(fingerprint: unknown[], action: (key: string) => Promise<unknown>) {
    if (!run) return;
    const sentRunRevision = run.run_revision;
    try {
      const result = await command(fingerprint, action);
      if (!result) return;
      if (typeof result === "object" && ("story_run" in result || "lifecycle" in result)) applyRun(result as RunResponse);
      else await refreshRun(run.run_id);
    } catch (e) {
      if (fingerprint[0] === "generate" && e instanceof BackendApiError && e.status === 503 && e.code === "PROVIDER_UNAVAILABLE") {
        setError(storyVideoCopy.generateUnavailable);
        return;
      }
      if (fingerprint[0] === "generate" && e instanceof BackendApiError && e.status === 409 && e.code === "STALE_REVISION") {
        const current = await refreshRun(run.run_id, undefined, true);
        if (current?.run_revision === sentRunRevision) { setPlanFenceRunId(run.run_id); setError(storyVideoCopy.planFence); }
        else setError(errorCopy(e));
        return;
      }
      if (fingerprint[0] === "unsuitable" && e instanceof BackendApiError && e.status === 409 && e.code === "STALE_REVISION") {
        fail(e);
        await refreshRun(run.run_id, undefined, true);
        return;
      }
      fail(e);
    }
  }

  const options = plan?.activities.filter((a) => !!a.plan_activity_id) ?? [];
  const canDraw = occ && ["APPROVED", "SAMPLE_AVAILABLE", "SAMPLE_USED"].includes(occ.state) && occ.approved_plan && occ.sample_video.slot_state === "AVAILABLE";
  const runActions = run ? availableActions(run) : { cancel: false, delete: false };
  const activePendingRunAction = pendingRunAction &&
    run &&
    pendingRunAction.occurrenceId === id &&
    run.run_id === pendingRunAction.runId &&
    run.run_revision === pendingRunAction.runRevision &&
    run.run_state === pendingRunAction.runState &&
    (pendingRunAction.kind === "cancel" ? runActions.cancel : runActions.delete)
    ? pendingRunAction
    : null;

  if (pendingRunAction && !activePendingRunAction) {
    setPendingRunAction(null);
  }

  function requestCancel() {
    if (!run || lock.current || busy || activePendingRunAction) return;
    setPendingRunAction({ kind: "cancel", occurrenceId: id, runId: run.run_id, runRevision: run.run_revision, runState: run.run_state });
  }

  function requestDeleteRun() {
    if (!run || lock.current || busy || activePendingRunAction) return;
    setPendingRunAction({ kind: "delete", occurrenceId: id, runId: run.run_id, runRevision: run.run_revision, runState: run.run_state });
  }

  async function confirmRunAction() {
    const action = activePendingRunAction;
    if (!action) return;
    setPendingRunAction(null);
    if (action.kind === "cancel") {
      try {
        const value = await command(["cancel", action.runId, action.runRevision], (key) => teacherRunApi.cancel(action.runId, action.runRevision, key));
        if (value) applyRun(value);
      } catch (e) { fail(e); }
      return;
    }
    try {
      const value = await command(["delete", action.runId], (key) => teacherRunApi.delete(action.runId, key));
      if (value) applyRun(value);
    } catch (e) {
      setError(deleteErrorCopy(e));
      if (e instanceof BackendApiError && e.status === 404) {
        setRun(null); setSelection(null); setOcc(null); setPlan(null); setLifecycle(""); setPurgeState("");
      }
    }
  }

  const isOwnRun = run?.occurrence_id === id;
  const runStatusTone = run ? teacherStatusMeta(run.run_state, "job").tone : "neutral";
  const destructiveAction = run && runActions.cancel
    ? <Button type="button" variant="danger" className="tp-quiet-danger" disabled={busy || Boolean(activePendingRunAction)} onClick={requestCancel}>{copy.cancel}</Button>
    : run && runActions.delete
      ? <Button type="button" variant="danger" className="tp-quiet-danger" disabled={busy || Boolean(activePendingRunAction)} onClick={requestDeleteRun}>{copy.delete}</Button>
      : undefined;

  return (
    <div className="s2l-page teacher-workspace teacher-sample-page">
      <PageHeading
        eyebrow="Giáo viên · Buổi dạy"
        title={copy.title}
        description="Chọn bé, xem kịch bản và tạo video mẫu cho buổi dạy."
        action={<div className="teacher-sample-header-actions"><span className="teacher-sample-quota" role="status">{quotaBalance}</span><Link className="s2l-button" to="/teacher/t04-session-sketch-deck">{copy.back}</Link></div>}
      />
      {valid && <nav className="teacher-sample-progress" aria-label="Tiến trình tạo video">
        {[
          { label: "Chọn bé", done: !!run || selection?.state === "CONFIRMED", summary: selection?.state === "CONFIRMED" ? selection.child && shownChildName(selection.child.display_name) : undefined },
          { label: "Hoạt động", done: !!run || !!activity, summary: options.find((option) => option.plan_activity_id === activity)?.title },
          { label: "Kịch bản", done: !!run?.story && (run.story_status === "CONFIRMED" || ["VIDEO_QUEUED", "VIDEO_GENERATING", "VIDEO_SAFETY_VALIDATING", "VIDEO_READY", "COMPLETED"].includes(run.run_state)), summary: run?.story ? `${run.story.scenes.length} cảnh` : undefined },
          { label: "Video", done: run?.run_state === "VIDEO_READY" || run?.run_state === "COMPLETED", summary: run?.video ? stateLabel(run.run_state) : undefined },
        ].map((step, index, steps) => {
          const current = !step.done && steps.slice(0, index).every((previous) => previous.done);
          return <div className={`teacher-sample-step${step.done ? " is-done" : current ? " is-current" : ""}`} key={step.label} aria-current={current ? "step" : undefined}><span className="teacher-sample-step-number">{step.done ? "✓" : index + 1}</span><span><strong>{step.label}</strong>{step.summary && <small>{step.summary}</small>}</span></div>;
        })}
      </nav>}
      <div className={valid && !run ? "teacher-split teacher-sample-setup" : "teacher-panel-stack"}>
      {!valid ? (
        <OccurrencePicker description="Chọn lớp và buổi dạy để tạo video mẫu." />
      ) : !run ? (
        <section className="teacher-panel teacher-sample-balance">
          {loading && <p className="s2l-muted-copy" role="status">{copy.loading}</p>}
          {error && <Alert tone="danger">{error}</Alert>}
          {lifecycle && (
            <div className="cozy-form-stack">
              <StatusBadge tone="neutral" dot>{stateLabel(lifecycle)}</StatusBadge>
              {(lifecycle === "DELETE_PENDING" || purgeState === "PENDING") && <p className="s2l-muted-copy" role="status">{copy.deletePending}</p>}
              {lifecycle === "DELETED" && purgeState !== "PENDING" && <p className="s2l-muted-copy" role="status">{copy.deleted}</p>}
            </div>
          )}
        </section>
      ) : (
        error && <Alert tone="danger">{error}</Alert>
      )}

      {run && (
        <div className="teacher-sample-run-layout">
        <div className="teacher-panel-stack teacher-sample-run-main">
          <section className="teacher-panel teacher-run-status" aria-label="Trạng thái lượt video mẫu">
            <div className="s2l-section-heading">
              <div>
                <h2>{isOwnRun && run.story?.title ? run.story.title : occ?.title ?? "Lượt video mẫu"}</h2>
              </div>
              <div className="tp-chip-row">
                {isOwnRun && <StatusBadge tone={runStatusTone} dot>{stateLabel(run.run_state)}</StatusBadge>}
              </div>
            </div>
            {run.occurrence_id && run.occurrence_id !== id && (
              <div className="s2l-note">
                <span>{copy.active} {copy.other}</span>
                <Link className="s2l-button" to={`/teacher/t06-sample-story-run?occurrence=${encodeURIComponent(run.occurrence_id)}`}>{copy.openOther}</Link>
              </div>
            )}
            {isOwnRun && run.run_state === "COMPLETED" && (
              <p className="s2l-note" role="status">Buổi này đã có video mẫu. Bấm "Chiếu cho lớp" để phát.</p>
            )}
            {isOwnRun && (run.story_revision_no === null || !run.story) && (run.run_state === "SCRIPT_GENERATING" || waitingForFirstStory(run)) && (
              <p className="s2l-muted-copy">
                {run.run_state === "SCRIPT_GENERATING" ? copy.generatingStory : waitingForFirstStory(run) ? copy.waitingStory : copy.firstStory}
              </p>
            )}
            {isOwnRun && (["VIDEO_QUEUED", "VIDEO_GENERATING", "VIDEO_SAFETY_VALIDATING"].includes(run.run_state) ? <SampleVideoWaiting text={stateLabel(run.run_state)} progress={run.video?.progress} /> : (["STORY_GENERATING", "SCRIPT_GENERATING", "SCRIPT_GENERATION_UNKNOWN"].includes(run.run_state) || (run.run_state === "INPUT_PROCESSING" && ["QUEUED", "RUNNING"].includes(run.job_state ?? ""))) && <TeacherRunWaiting text={stateLabel(run.run_state)} />)}
            {isOwnRun && ["VIDEO_QUEUED", "VIDEO_GENERATING", "VIDEO_SAFETY_VALIDATING"].includes(run.run_state) && <p>Video đang được tạo, có thể mất hơn 10 phút</p>}
            {isOwnRun && run.run_state === "COMPLETED" && (
              <FormActionBar>
                <Link className="s2l-button" to={`/teacher/t07-video-presentation-confirmation?occurrence=${encodeURIComponent(id)}`}>Chiếu cho lớp</Link>
              </FormActionBar>
            )}

          {isOwnRun && drawingRefusal(run) && <p className="s2l-note" role="alert">{drawingRefusal(run)}</p>}
          {isOwnRun && storyRefusal(run) && <p className="s2l-note" role="alert">{storyRefusal(run)}</p>}

          {isOwnRun && <>
          <TeacherRunVideo key={`video-${run.run_id}`} run={run} fail={fail} execute={storyVideoCommand} planFenced={planFenceRunId === run.run_id} presentationAction={<Link className="s2l-button is-primary" to={`/teacher/t07-video-presentation-confirmation?occurrence=${encodeURIComponent(id)}`}>Chiếu cho lớp</Link>} />
          <TeacherRunStory key={`story-${run.run_id}`} run={run} execute={storyVideoCommand} planFenced={planFenceRunId === run.run_id} />
          </>}
          </section>
          {isOwnRun && <div className="teacher-panel-stack teacher-run-workspace">
          <TeacherRunInputs key={run.run_id} run={run} refresh={async () => { await refreshRun(run.run_id); }} fail={fail} lifecycle={applyRun} />
          </div>}
        </div>
        <aside className="teacher-panel teacher-sample-run-todo"><h2>Việc cần làm</h2>
          {pollExpired && pollingRunId ? <p role="status">Đang lâu hơn dự kiến</p> : <p>{isOwnRun ? ["VIDEO_QUEUED", "VIDEO_GENERATING", "VIDEO_SAFETY_VALIDATING"].includes(run.run_state) ? "Video đang được tạo. Bạn có thể chờ trong lúc các cảnh được hoàn thành." : "Theo dõi tiến trình tạo video mẫu." : copy.other}</p>}
          {isOwnRun && ["VIDEO_QUEUED", "VIDEO_GENERATING", "VIDEO_SAFETY_VALIDATING"].includes(run.run_state) && <Button type="button" variant="primary" disabled>Đang tạo video</Button>}
          <Button type="button" onClick={() => {
            if (pollExpired) {
              pollStart.current = null;
              setPollExpired(false);
            }
            if (isOwnRun) void refreshRun(run.run_id);
            else void active().catch(fail);
            void loadOccurrence().catch(fail);
          }}>{copy.refresh}</Button>{destructiveAction}</aside>
        </div>
      )}

      {!loading && !run && sampleExists && (
        <section className="teacher-panel teacher-sample-content">
          <p className="s2l-note">Buổi này đã có video mẫu nên không tạo thêm được.</p>
          <FormActionBar>
            <Link className="s2l-button is-primary" to={`/teacher/t07-video-presentation-confirmation?occurrence=${encodeURIComponent(id)}`}>Chiếu cho lớp</Link>
          </FormActionBar>
        </section>
      )}

      {!loading && !run && !lifecycle && !sampleExists && occ && (
        <section className="teacher-panel teacher-sample-content">
          <div className="tp-form-column">
            {!canDraw ? (
              <p className="s2l-note">{!occ.approved_plan ? copy.noPlan : occ.sample_video.slot_state !== "AVAILABLE" ? copy.used : copy.unavailable}</p>
            ) : !selection ? (
              <div className="cozy-form-section">
                <div className="tp-form-section-intro">
                  <h3>1. Chọn bé cho video mẫu</h3>
                  <p>Hệ thống chọn ngẫu nhiên một trẻ đủ điều kiện trong lớp để tạo video mẫu.</p>
                </div>
                <FormActionBar>
                  <Button type="button" variant="primary" disabled={busy} aria-busy={busy} onClick={() => void draw()}>{busy ? "Đang chọn bé…" : copy.draw}</Button>
                </FormActionBar>
              </div>
            ) : (
              <>
                {selection.child && ["OPEN", "CONFIRMED"].includes(selection.state) && (
                  <div className="cozy-form-section">
                    <div className="tp-form-section-intro">
                      <h3>{selection.state === "CONFIRMED" ? "1. Bé đã xác nhận" : "1. Thông tin bé được chọn"}</h3>
                      <p>{selection.state === "CONFIRMED" ? "Bé này sẽ xuất hiện trong video mẫu." : copy.offer}</p>
                    </div>
                    <p className="teacher-sample-child"><span className="teacher-sample-avatar" aria-hidden="true">{shownChildName(selection.child.display_name).trim().split(/\s+/).slice(-2).map((part) => part[0]).join("").toLocaleUpperCase("vi-VN")}</span><span><strong>{shownChildName(selection.child.display_name)}</strong> · {ageLabel(selection.child.age_months)}</span></p>
                    <p className="s2l-muted-copy">{copy.until} {new Date((selection.state === "CONFIRMED" ? selection.confirmation_expires_at : selection.expires_at) ?? "").toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })}</p>
                    {selection.state === "OPEN" && (
                      <FormActionBar>
                        <Button type="button" variant="primary" disabled={busy || !selectionReady} onClick={() => void confirm()}>{copy.confirm}</Button>
                      </FormActionBar>
                    )}
                  </div>
                )}
                {selection.state === "CONFIRMED" && (
                  <div className="cozy-form-section">
                    <div className="tp-form-section-intro">
                      <h3>2. Chọn hoạt động và bắt đầu</h3>
                      <p>Chọn một hoạt động từ kế hoạch đã duyệt để khởi tạo lượt tạo video mẫu.</p>
                    </div>
                    {options.length === 0 ? (
                      <p className="s2l-note">{copy.activityGap}</p>
                    ) : (
                      <fieldset className="teacher-sample-activities"><legend>{copy.activity}</legend><div className="teacher-sample-activity-grid">
                        {options.map((a) => <label className="teacher-sample-activity" key={a.plan_activity_id}><input type="radio" name={activitySelectId} value={a.plan_activity_id!} checked={activity === a.plan_activity_id} onChange={(e) => setActivity(e.target.value)} /><span>{a.title ?? copy.activity}</span></label>)}
                      </div></fieldset>
                    )}
                  </div>
                )}
                {(["EXPIRED", "STALE", "VOID"].includes(selection.state)) && (
                  <div className="cozy-form-stack">
                    <p className="s2l-alert">{selection.state === "STALE" ? copy.stale : copy.expired}</p>
                    <FormActionBar>
                      <Button type="button" variant="primary" disabled={busy} onClick={() => void draw()}>{copy.reselect}</Button>
                    </FormActionBar>
                  </div>
                )}
                {(selection.outcome === "NO_ELIGIBLE_CHILD" || selection.state === "EMPTY") && selection.state !== "STOPPED" && <p className="s2l-note">{copy.empty}</p>}
                {selection.state === "STOPPED" && <p className="s2l-note">{copy.stopped}</p>}
                {selection.state === "CONSUMED" && (
                  <div className="cozy-form-stack">
                    <p className="s2l-note">{copy.consumed}</p>
                    {selection.consumed_run_ref && (
                      <FormActionBar>
                        <Button type="button" variant="primary" onClick={() => void refreshRun(selection.consumed_run_ref!)}>{copy.openRun}</Button>
                      </FormActionBar>
                    )}
                  </div>
                )}
              </>
            )}
          </div>
        </section>
      )}
      {!loading && !run && selection?.state === "CONFIRMED" && <aside className="teacher-panel teacher-sample-todo"><h2>Việc cần làm</h2><p>Chọn hoạt động để bắt đầu tạo video mẫu.</p><Button type="button" variant="primary" disabled={busy || !activity || !selection.confirmation_expires_at || Date.parse(selection.confirmation_expires_at) <= now} onClick={() => void create()}>{copy.create}</Button></aside>}
      </div>
      <ConfirmDialog
        open={Boolean(activePendingRunAction)}
        onOpenChange={(open) => {
          if (!open) setPendingRunAction(null);
        }}
        title={activePendingRunAction?.kind === "delete" ? "Xóa lượt kể chuyện?" : "Hủy lượt?"}
        description={activePendingRunAction?.kind === "delete" ? copy.deleteConfirm : copy.cancelConfirm}
        confirmLabel={activePendingRunAction?.kind === "delete" ? "Xóa" : "Hủy lượt"}
        tone="danger"
        onConfirm={() => { void confirmRunAction(); }}
      />
    </div>
  );
}
