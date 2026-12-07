import { ModalPortal } from "../../../shared/ui/ModalPortal";
import { useEffect, useState } from "react";
import { teacherWorkspaceApi, type TeacherAccountProfile } from "../../../shared/api/teacherWorkspaceApi";
import { TeacherNameForm } from "./TeacherNameForm";

const SESSION_KEY = "teacher-name-deferred";
export function TeacherNamePopup({ hidden }: { hidden: boolean }) {
  const [missing, setMissing] = useState(false);
  const [deferred, setDeferred] = useState(() => {
    try { return sessionStorage.getItem(SESSION_KEY) === "1"; } catch { return false; }
  });
  useEffect(() => {
    let active = true;
    let updated = false;
    teacherWorkspaceApi.profile().then((profile) => { if (active && !updated) setMissing(!profile.display_name?.trim()); }).catch(() => {});
    const changed = (event: Event) => { updated = true; setMissing(!(event as CustomEvent<TeacherAccountProfile>).detail.display_name?.trim()); };
    window.addEventListener("teacher-profile-updated", changed);
    return () => { active = false; window.removeEventListener("teacher-profile-updated", changed); };
  }, []);
  const dismiss = () => {
    setDeferred(true);
    try { sessionStorage.setItem(SESSION_KEY, "1"); } catch { /* storage may be unavailable */ }
  };
  useEffect(() => {
    if (!missing || deferred || hidden) return;
    const keydown = (event: KeyboardEvent) => { if (event.key === "Escape") dismiss(); };
    window.addEventListener("keydown", keydown);
    return () => window.removeEventListener("keydown", keydown);
  }, [missing, deferred, hidden]);
  if (!missing || deferred || hidden) return null;
  return <ModalPortal>
    <div className="s2l-dialog-overlay" aria-hidden="true" />
    <div className="s2l-dialog-content teacher-name-dialog" role="dialog" aria-modal="true" aria-labelledby="teacher-name-title">
      <h2 id="teacher-name-title" className="s2l-dialog-title">Nhập họ tên của bạn</h2>
      <TeacherNameForm cancelLabel="Để sau" onCancel={dismiss} onSaved={() => setMissing(false)} />
    </div>
  </ModalPortal>;
}
