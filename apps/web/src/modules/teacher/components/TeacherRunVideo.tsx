import { useEffect, useId, useRef, useState } from "react";
import type { ReactNode } from "react";
import { FormField, Select } from "../../../shared/ui";
import { FormActionBar } from "./FormActionBar";
import { TeacherRunWaiting } from "./TeacherRunWaiting";
import { BackendApiError } from "../../../shared/api/backendApi";
import { canWatchTeacherRun, readTeacherPlayback } from "../../../shared/api/teacherPlayback";
import { teacherRunApi, type TeacherRun, type UnsuitableReason } from "../../../shared/api/teacherRunApi";
import { storyVideoCopy as text } from "../services/teacherRunCopy";
import type { QualityReason } from "../services/teacherStoryVideo";

interface Props {
  run: TeacherRun;
  fail: (error: unknown) => void;
  execute: (fingerprint: unknown[], action: (key: string) => Promise<unknown>) => Promise<void>;
  planFenced?: boolean;
  presentationAction?: ReactNode;
}

export function TeacherRunVideo({ run, fail, execute, planFenced = false, presentationAction }: Props) {
  const reasonId = useId();
  const unsuitableReasonId = useId();
  const [unsuitableReason, setUnsuitableReason] = useState<UnsuitableReason | "">("");
  const [showReasons, setShowReasons] = useState(false);
  const [reason, setReason] = useState<QualityReason>("QUALITY_LOW");
  const [url, setUrl] = useState<string | null>(null);
  const [playError, setPlayError] = useState(false);
  const stream = useRef<AbortController | null>(null);
  const objectUrl = useRef<string | null>(null);
  useEffect(() => () => { stream.current?.abort(); if (objectUrl.current) URL.revokeObjectURL(objectUrl.current); }, []);

  async function watch() {
    stream.current?.abort();
    const controller = new AbortController();
    stream.current = controller;
    setPlayError(false);
    try {
      const blob = await readTeacherPlayback(run.run_id, controller.signal, async () => (await teacherRunApi.ownerToken(run.run_id)).playback);
      if (controller.signal.aborted) return;
      const next = URL.createObjectURL(blob);
      if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
      objectUrl.current = next;
      setUrl(next);
    } catch (e) {
      if (controller.signal.aborted) return;
      if (e instanceof BackendApiError && e.status === 404) fail(e);
      else setPlayError(true);
    }
  }

  if (!run.story || run.story_revision_no === null) return null;
  const video = run.video;
  const needsReason = (video?.video_requests_used ?? 0) > 0;
  const canWatch = canWatchTeacherRun(run);
  const completed = run.run_state === "COMPLETED";
  const safetyBlocked = video?.state === "SAFETY_BLOCKED" || video?.job?.error_code === "VIDEO_SAFETY_BLOCKED";
  const failureMessage = run.run_state === "FAILED" ? text.failureMessage(video?.job?.error_code) : null;
  const canGenerate = !planFenced && !completed && run.run_state === "SCRIPT_REVIEW" && run.story_status === "CONFIRMED" && run.story_confirmation_required !== true && (video?.video_requests_used ?? 0) < 3 && !!run.story_sha256;
  const canReviewReady = !planFenced && !completed && run.run_state === "VIDEO_READY" && !!video?.current_generation_id;

  const selectReason = (
    <FormField label={text.reason} htmlFor={reasonId}>
      <Select id={reasonId} value={reason} onChange={(e) => setReason(e.target.value as QualityReason)}>
        {Object.entries(text.reasons).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </Select>
    </FormField>
  );

  return (
    <section className="cozy-form-section cozy-form-stack tp-run-section">
      {(run.run_state === "VIDEO_ADMISSION_PENDING" || video?.state === "ADMISSION_PENDING") && <TeacherRunWaiting text={text.pending} />}
      {run.run_state === "SCRIPT_REVIEW" && !safetyBlocked && (video?.video_requests_used ?? 0) >= 3 && <p className="s2l-alert" role="alert">{text.videoLimit}</p>}
      {safetyBlocked && <p className="s2l-alert">{(video?.video_requests_used ?? 0) >= 3 ? text.videoLimit : text.blocked}</p>}
      {failureMessage && <p className="s2l-alert" role="alert">{failureMessage}</p>}
      {canGenerate && (
        <div className="cozy-form-stack">
          {video && video.video_requests_remaining > 0 && <p>{text.remaining(video.video_requests_remaining)}</p>}
          {needsReason && selectReason}
          <FormActionBar>
            <button
              type="button"
              className="s2l-button is-primary"
              onClick={() => {
                const hash = run.story_sha256!;
                const choice = needsReason ? reason : undefined;
                void execute(["generate", run.run_id, run.run_revision, hash, choice], (key) => teacherRunApi.generateVideo(run.run_id, run.run_revision, hash, choice, key));
              }}
            >
              {text.generate}
            </button>
          </FormActionBar>
        </div>
      )}
      {canWatch && (
        <div className="cozy-form-stack">
          <div className="teacher-sample-player">
            <button type="button" className={completed && !canReviewReady ? "s2l-button is-primary" : "s2l-button"} onClick={() => void watch()}>{text.watch}</button>
            {url && <video className="tp-run-video" src={url} controls controlsList="nodownload noremoteplayback" disablePictureInPicture />}
          </div>
          {playError && <p className="s2l-alert" role="alert">{text.playbackError}</p>}
        </div>
      )}
      {canReviewReady && video?.current_generation_id && (
        <div className="teacher-sample-actions" aria-label="Hành động video">
            {presentationAction}
            <button
              type="button"
              className="s2l-button"
              onClick={() => void execute(["complete", run.run_id, run.run_revision], (key) => teacherRunApi.complete(run.run_id, run.run_revision, key))}
            >
              {text.complete}
            </button>
            <button type="button" className="s2l-button" aria-label={text.unsuitable} aria-expanded={showReasons} aria-controls={unsuitableReasonId} onClick={() => setShowReasons(!showReasons)}>{text.unsuitable} ▾</button>
            {showReasons && <form id={unsuitableReasonId} className="teacher-sample-reasons" onSubmit={(event) => {
              event.preventDefault();
              if (!unsuitableReason) return;
              const generation = video.current_generation_id!;
              void execute(["unsuitable", run.run_id, run.run_revision, generation, unsuitableReason], (key) => teacherRunApi.unsuitable(run.run_id, run.run_revision, generation, unsuitableReason, key));
            }}><fieldset><legend>{text.unsuitableReason} *</legend>
              {Object.entries(text.unsuitableReasons).map(([key, label]) => <label key={key}><input type="radio" name={unsuitableReasonId} value={key} required checked={unsuitableReason === key} onChange={() => setUnsuitableReason(key as UnsuitableReason)} /> {label}</label>)}
              <button type="submit" className="s2l-button">Gửi</button>
            </fieldset></form>}
            <p className="s2l-muted-copy">{text.completeRule}</p>
        </div>
      )}
    </section>
  );
}
