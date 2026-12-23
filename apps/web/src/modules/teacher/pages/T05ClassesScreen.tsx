import { TeacherEmptyState as EmptyState } from "../components/TeacherEmptyState";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, ChevronDown, LockKeyhole, RefreshCw, Users } from "lucide-react";
import { PageHeading } from "../../../shared/components/FeatureAvailability";
import { Alert, Button, DataTable, FormField, Select, StatusBadge } from "../../../shared/ui";
import { TeacherFilter, TeacherPanelHeading, TeacherSearch } from "../components/TeacherDirectory";
import { matchesTeacherSearch } from "../services/teacherDirectorySearch";
import { FormActionBar } from "../components/FormActionBar";
import { TeacherProfileInterestsFact, TeacherProfilePanels } from "../components/TeacherProfilePanels";
import { TeacherParentSharePanel } from "../components/TeacherParentSharePanel";
import { TeacherClassAgeCheck } from "../components/TeacherClassAgeCheck";
import { sharedBandLabel } from "../services/ageBands";
import { teacherProfileShareApi, type ParentSharedProfile } from "../../../shared/api/teacherProfileShareApi";
import { formatDateDdMmYyyy } from "../../../shared/ui";
import { teacherStatusMeta } from "../services/teacherStatus";
import {
  BackendApiError,
  backendApi,
  backendMessage,
  configuredOrganizationId,
  createIdempotencyKey,
  hasFirebaseAuthBridge,
  type Be1Class,
} from "../../../shared/api/backendApi";
import {
  CLASS_READ_ONLY,
  NOT_FOUND_OR_NO_ACCESS,
  PROFILE_AGE_MONTHS,
  PROFILE_NAME_MAX,
  STALE_RELOADED,
  SYNTHETIC_NAME_PREFIX, shownChildName,
  TeacherRosterApiError,
  TeacherRosterPageError,
  keepsCommandKey,
  profileInputProblem,
  teacherRosterApi,
  type TeacherConsent,
  type TeacherProfile,
} from "../../../shared/api/teacherRosterApi";

const STATE_LABELS: Record<string, string> = { active: "Đang hoạt động", suspended: "Tạm ngưng · chỉ đọc", archived: "Đã lưu trữ" };
const stateLabel = (state: string) => STATE_LABELS[state] ?? "Đang xử lý";

const PURPOSE_LABELS: Record<string, string> = {
  "classroom-learning-v1": "Hoạt động học tập trên lớp",
  "story": "Kể chuyện và minh họa",
};

function purposeLabel(purposeRef: string): string {
  return PURPOSE_LABELS[purposeRef] ?? "Học tập trên lớp";
}

/** Age in years with the recorded months beside it; under one year only months. */
function ageText(months: number): string {
  const years = Math.floor(months / 12);
  return years === 0 ? `${months} tháng` : `${years} tuổi (${months} tháng)`;
}

function consentChildLabel(childId: string, profiles: TeacherProfile[]): string {
  const displayName = profiles.find((profile) => profile.child_id === childId)?.display_name.trim();
  return displayName ? shownChildName(displayName) : `Học sinh · mã …${childId.slice(-4)}`;
}

function NoBackendSession() {
  return <div className="s2l-note"><LockKeyhole size={15} aria-hidden="true" />Lớp và hồ sơ chỉ tải khi tài khoản có phiên đăng nhập và phân công giảng dạy hợp lệ.</div>;
}

/** Roster messages are already projected (uniform 404, safe 403, Retry-After); other errors use the shared text. */
function rosterError(cause: unknown): string {
  if (cause instanceof TeacherRosterApiError) {
    return cause.message + (cause.requestId ? ` Mã yêu cầu: ${cause.requestId}.` : "");
  }
  return backendMessage(cause);
}

/** What a failed command means for the screen: reload after a stale or state refusal (SRS l.1724). */
function commandOutcome(cause: unknown): { text: string; reload: boolean } {
  const text = rosterError(cause);
  if (cause instanceof BackendApiError) {
    if (cause.code === "STALE_REVISION") return { text: `${text} ${STALE_RELOADED}`, reload: true };
    if (cause.code === "INVALID_STATE_TRANSITION" || cause.status === 404) return { text, reload: true };
  }
  return { text, reload: false };
}

export function TeacherApiClassesPage() {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [state, setState] = useState("");
  const [classes, setClasses] = useState<Be1Class[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    const organizationId = configuredOrganizationId();
    if (!hasFirebaseAuthBridge()) {
      setError("Chưa có phiên đăng nhập để tải các lớp được phân công.");
      setLoading(false);
      return () => { active = false; };
    }
    if (!organizationId) {
      setError("Chưa cấu hình tổ chức cho cổng giáo viên.");
      setLoading(false);
      return () => { active = false; };
    }

    setLoading(true);
    setError(null);
    backendApi.assignments(organizationId)
      .then(async (identity) => {
        const assignedClassIds = new Set(identity.assignments
          .filter((assignment) => assignment.role === "teacher" && assignment.active !== false)
          .flatMap((assignment) => assignment.class_id ? [assignment.class_id] : []));
        if (assignedClassIds.size === 0) return [];
        // T-7b: a suspended class stays visible to its Teacher (read-only); archived is never listed.
        const page = await backendApi.classes(organizationId, "all");
        return page.items.filter((item) => assignedClassIds.has(item.class_id));
      })
      .then((items) => { if (active) setClasses(items); })
      .catch((cause: unknown) => { if (active) setError(backendMessage(cause)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [reload]);

  return (
    <div className="s2l-page teacher-workspace">
      <PageHeading
        eyebrow="Giáo viên · Lớp học"
        title="Lớp được phân công"
        description="Danh sách các lớp học bạn đang phụ trách."
        action={<Button type="button" disabled={loading} onClick={() => setReload((value) => value + 1)}><RefreshCw size={16} aria-hidden="true" />Tải lại</Button>}
      />
      {!hasFirebaseAuthBridge() && <NoBackendSession />}
      {loading && <Alert>Đang tải danh sách lớp được phân công…</Alert>}
      {error && <Alert tone="danger">{error}</Alert>}
      {!error && <section className="teacher-directory" aria-label="Danh sách lớp">
        <TeacherPanelHeading title="Danh sách lớp" />
        <div className="teacher-toolbar">
          <TeacherSearch label="Tìm lớp theo tên" value={query} onChange={setQuery} />
          <TeacherFilter label="Trạng thái lớp" value={state} onChange={setState}>
            <option value="">Tất cả trạng thái</option>
            {[...new Set(classes.map((item) => item.state))].map((value) => <option key={value} value={value}>{stateLabel(value)}</option>)}
          </TeacherFilter>
        </div>
        <DataTable className="teacher-table" caption="Lớp được phân công" density="dense" loading={loading}
          rows={classes.filter((item) => (!state || item.state === state) && matchesTeacherSearch(query, item.display_name))}
          getRowKey={(item) => item.class_id}
          columns={[
            { key: "name", header: "Lớp", render: (item) => <span className="teacher-class-name"><Users size={18} aria-hidden="true" /><strong>{item.display_name}</strong></span> },
            { key: "state", header: "Trạng thái", render: (item) => {
              const meta = teacherStatusMeta(item.state, "default");
              return <StatusBadge tone={item.state === "active" ? "success" : "warn"} size="sm" dot>{item.state === "suspended" ? stateLabel(item.state) : meta.label}</StatusBadge>;
            } },
            { key: "open", header: "Thao tác", render: (item) => <button type="button" className="teacher-row-action"
              aria-label={item.display_name + " · Xem danh sách lớp"} onClick={() => navigate("/teacher/t05-classes-and-children/" + encodeURIComponent(item.class_id))}>Xem danh sách lớp <ArrowRight size={15} aria-hidden="true" /></button> },
          ]}
          emptyState={<EmptyState title={classes.length ? "Không có lớp phù hợp." : "Bạn chưa được phân công phụ trách lớp học nào."} />}
        />
      </section>}
      <p className="s2l-muted-copy">Chỉ hiển thị hồ sơ thử nghiệm hoặc hồ sơ đã có sự đồng ý của phụ huynh còn hiệu lực.</p>
    </div>
  );
}

type MoveDraft = { childId: string; targetClassId: string };

function TeacherApiClassDetailPage({ classId }: { classId: string }) {
  const navigate = useNavigate();
  const organizationId = configuredOrganizationId();
  const [classItem, setClassItem] = useState<Be1Class | null>(null);
  const [moveTargets, setMoveTargets] = useState<Be1Class[]>([]);
  const [isClassTeacher, setIsClassTeacher] = useState(false);
  const [rosterQuery, setRosterQuery] = useState("");
  const [selectedId, setSelectedId] = useState("");
  const [tab, setTab] = useState<"profile" | "parent">("profile");
  const [profiles, setProfiles] = useState<TeacherProfile[]>([]);
  const [activeProfileCount, setActiveProfileCount] = useState(0);
  const [consents, setConsents] = useState<TeacherConsent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [profileError, setProfileError] = useState<string | null>(null);
  const [profileHasPartialData, setProfileHasPartialData] = useState(false);
  const [consentError, setConsentError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  // T-7c / T-7d commands: one Idempotency-Key per exact user action, kept only while its outcome is unknown.
  const commandKeys = useRef(new Map<string, string>());
  const [busy, setBusy] = useState(false);
  const [commandError, setCommandError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [retrySignature, setRetrySignature] = useState<string | null>(null);
  const [profileName, setProfileName] = useState(SYNTHETIC_NAME_PREFIX);
  const [ageMonths, setAgeMonths] = useState("60");
  const [moveDraft, setMoveDraft] = useState<MoveDraft | null>(null);
  const [consentRosterChildId, setConsentRosterChildId] = useState("");
  const [consentManualChildId, setConsentManualChildId] = useState("");
  const [consentPurposeRef, setConsentPurposeRef] = useState("classroom-learning-v1");
  const [consentEvidenceRef, setConsentEvidenceRef] = useState("");
  const [consentMutationBusy, setConsentMutationBusy] = useState(false);
  const consentMutationPending = useRef(false);
  const [consentActionError, setConsentActionError] = useState<string | null>(null);
  const [consentNotice, setConsentNotice] = useState<string | null>(null);
  const [consentFormOpen, setConsentFormOpen] = useState(false);
  const [consentToRevoke, setConsentToRevoke] = useState<string | null>(null);
  const [shareSummary, setShareSummary] = useState<{ childId: string; status: string; profile?: ParentSharedProfile } | null>(null);
  const [shareReload, setShareReload] = useState(0);

  useEffect(() => {
    let active = true;
    if (!hasFirebaseAuthBridge() || !organizationId) {
      setError(!hasFirebaseAuthBridge() ? "Chưa có phiên đăng nhập." : "Chưa cấu hình tổ chức.");
      setLoading(false);
      return () => { active = false; };
    }

    setLoading(true);
    setError(null);
    setProfileError(null);
    setProfileHasPartialData(false);
    setConsentError(null);
    setProfiles([]);
    setIsClassTeacher(false);
    setActiveProfileCount(0);
    setConsents([]);
    // T-7a2 (SRS l.864-865, AC-27): the server decides 403 versus the uniform 404 for this class; the
    // page no longer turns a class outside the caller's rows into its own 403.
    Promise.allSettled([
      backendApi.classes(organizationId, "all"),
      teacherRosterApi.profiles(organizationId, classId),
      teacherRosterApi.consents(organizationId, classId),
      backendApi.assignments(organizationId),
    ]).then(([classResult, profileResult, consentResult, identityResult]) => {
      if (!active) return;
      const partialProfileError = profileResult.status === "rejected"
        && profileResult.reason instanceof TeacherRosterPageError
        ? profileResult.reason
        : null;
      const scopeFailure = partialProfileError ? undefined : [profileResult, consentResult]
        .flatMap((result) => result.status === "rejected"
          && result.reason instanceof BackendApiError
          && (result.reason.status === 404 || result.reason.status === 403) ? [result.reason] : [])
        .sort((left, right) => right.status - left.status)[0];
      if (scopeFailure) { setClassItem(null); setError(rosterError(scopeFailure)); return; }
      if (classResult.status === "rejected") { setClassItem(null); setError(backendMessage(classResult.reason)); return; }
      const actualClass = classResult.value.items.find((item) => item.class_id === classId) ?? null;
      if (!actualClass) { setClassItem(null); setError(NOT_FOUND_OR_NO_ACCESS); return; }
      setClassItem(actualClass);
      const ownClassIds = identityResult.status === "fulfilled"
        ? new Set(identityResult.value.assignments
          .filter((assignment) => assignment.role === "teacher" && assignment.active !== false && assignment.class_id)
          .map((assignment) => assignment.class_id as string))
        : new Set<string>();
      setIsClassTeacher(identityResult.status === "fulfilled" && identityResult.value.assignments.some((assignment) =>
        assignment.role === "teacher" && assignment.active !== false && assignment.class_id === classId));
      // T-7d: a move goes only to another active class taught by the same Teacher.
      setMoveTargets(classResult.value.items.filter((item) =>
        item.class_id !== classId && item.state === "active" && item.class_revision !== undefined && ownClassIds.has(item.class_id)));
      if (consentResult.status === "fulfilled") setConsents(consentResult.value);
      else setConsentError(rosterError(consentResult.reason));
      if (profileResult.status === "fulfilled") {
        setProfiles(profileResult.value.items);
        setActiveProfileCount(profileResult.value.activeProfileCount);
      }
      else {
        setProfileError(rosterError(profileResult.reason));
        if (partialProfileError) {
          setProfiles(partialProfileError.partial.items);
          setActiveProfileCount(partialProfileError.partial.activeProfileCount);
          setProfileHasPartialData(true);
        }
      }
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [classId, organizationId, reload]);

  // The roster endpoint already returns only synthetic or effectively consented profiles.
  const visibleProfiles = profiles;
  const matchingProfiles = visibleProfiles.filter((profile) => matchesTeacherSearch(rosterQuery, profile.display_name, String(profile.age_months)));
  const selected = matchingProfiles.find((profile) => profile.child_id === selectedId) ?? matchingProfiles[0];
  const selectedChildId = selected?.child_id;
  useEffect(() => {
    if (!isClassTeacher || !selectedChildId || !organizationId) return;
    let active = true;
    teacherProfileShareApi.getSharedProfile(organizationId, classId, selectedChildId)
      .then((profile) => { if (active) setShareSummary({ childId: selectedChildId, status: "Đang chia sẻ", profile }); })
      .catch((cause: unknown) => { if (active) setShareSummary({ childId: selectedChildId, status: cause instanceof BackendApiError && cause.status === 404 ? "Chưa chia sẻ" : "Chưa tải được" }); });
    return () => { active = false; };
  }, [classId, isClassTeacher, organizationId, selectedChildId, shareReload]);
  // FEAT-114 revision 6: the Parent shares an age band only; show it next to the class age.
  const parentBandRef = isClassTeacher && selected && shareSummary?.childId === selected.child_id
    ? shareSummary.profile?.fields.age_band?.band_ref ?? null
    : null;
  // FEAT-116: when the Parent shares the exact age, it is shown instead of the band.
  const parentAgeMonths = isClassTeacher && selected && shareSummary?.childId === selected.child_id && typeof shareSummary.profile?.fields.age_months === "number"
    ? shareSummary.profile.fields.age_months
    : null;
  const parentInterests = isClassTeacher && selected && shareSummary?.childId === selected.child_id
    ? shareSummary.profile?.fields.interests_summary ?? null
    : null;
  const parentBandText = parentAgeMonths !== null
    ? `Theo phụ huynh: ${parentAgeMonths} tháng`
    : parentBandRef ? `Theo phụ huynh: ${sharedBandLabel(parentBandRef)}` : null;
  const [showRevoked, setShowRevoked] = useState(false);
  const isUnconsentedSynthetic = (profile: TeacherProfile) => !consentError && profile.display_name.startsWith(SYNTHETIC_NAME_PREFIX) && !consents.some((consent) => consent.child_id === profile.child_id && consent.effective);
  const otherConsents = consents.filter((consent) => !visibleProfiles.some((profile) => profile.child_id === consent.child_id));
  const tabs: ("profile" | "parent")[] = isClassTeacher ? ["profile", "parent"] : ["profile"];
  const classRevision = classItem?.class_revision;
  const writable = classItem?.state === "active" && classRevision !== undefined;
  const consentChildId = consentManualChildId.trim() || consentRosterChildId;
  const normalizedConsentPurpose = consentPurposeRef.trim();
  const normalizedConsentEvidence = consentEvidenceRef.trim();
  const consentFormHasInput = Boolean(
    consentRosterChildId
      || consentManualChildId.trim()
      || consentPurposeRef !== "classroom-learning-v1"
      || consentEvidenceRef.trim(),
  );
  const consentDisclosureOpen = consentFormOpen || consentFormHasInput || Boolean(consentActionError);
  const consentFormValid = consentChildId.length >= 1
    && consentChildId.length <= 128
    && normalizedConsentPurpose.length >= 1
    && normalizedConsentPurpose.length <= 128
    && normalizedConsentEvidence.length <= 512;

  const runCommand = async (signature: string, send: (key: string) => Promise<string>) => {
    if (busy) return;
    const key = commandKeys.current.get(signature) ?? createIdempotencyKey();
    commandKeys.current.set(signature, key);
    setBusy(true); setCommandError(null); setNotice(null);
    try {
      const done = await send(key);
      commandKeys.current.delete(signature);
      setRetrySignature(null);
      setNotice(done);
      setMoveDraft(null);
      setReload((value) => value + 1);
    } catch (cause) {
      const keep = keepsCommandKey(cause);
      if (!keep) commandKeys.current.delete(signature);
      setRetrySignature(keep ? signature : null);
      const outcome = commandOutcome(cause);
      setCommandError(keep ? `${outcome.text} Hãy gửi lại cùng yêu cầu.` : outcome.text);
      if (outcome.reload) { setMoveDraft(null); setReload((value) => value + 1); }
    } finally {
      setBusy(false);
    }
  };

  const age = Number(ageMonths);
  const profileInput = { display_name: profileName, age_months: age };
  const inputProblem = profileInputProblem(profileInput);
  const showFieldProblems = profileName !== SYNTHETIC_NAME_PREFIX || ageMonths !== "60";
  const nameProblem = showFieldProblems
    ? !profileName.startsWith(SYNTHETIC_NAME_PREFIX) || profileName.trim().length <= SYNTHETIC_NAME_PREFIX.trim().length
      ? `Tên phải bắt đầu bằng “${SYNTHETIC_NAME_PREFIX}” rồi có tên hiển thị phía sau.`
      : profileName.length > PROFILE_NAME_MAX
        ? `Tên hồ sơ tối đa ${PROFILE_NAME_MAX} ký tự.`
        : undefined
    : undefined;
  const ageProblem = showFieldProblems && (!Number.isInteger(age) || age < PROFILE_AGE_MONTHS.min || age > PROFILE_AGE_MONTHS.max)
    ? `Tuổi tính theo tháng phải từ ${PROFILE_AGE_MONTHS.min} đến ${PROFILE_AGE_MONTHS.max}.`
    : undefined;
  const createSignature = JSON.stringify(["create", classId, profileName, age, classRevision]);
  const createProfile = () => {
    if (!writable || inputProblem || classRevision === undefined) return;
    void runCommand(createSignature, async (key) => {
      const created = await teacherRosterApi.createProfile(organizationId, classId, classRevision, profileInput, key);
      setProfileName(SYNTHETIC_NAME_PREFIX);
      return `Đã tạo hồ sơ “${shownChildName(created.display_name)}”. Hồ sơ này có thể xuất hiện trong danh sách lớp.`;
    });
  };

  const recordConsent = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!writable || !consentFormValid || consentMutationPending.current) return;
    consentMutationPending.current = true;
    setConsentMutationBusy(true);
    setConsentActionError(null);
    setConsentNotice(null);
    try {
      const input = {
        childId: consentChildId,
        purposeRef: normalizedConsentPurpose,
        ...(normalizedConsentEvidence ? { evidenceRef: normalizedConsentEvidence } : {}),
      };
      await teacherRosterApi.recordConsent(organizationId ?? "", classId, input);
      setConsentManualChildId("");
      setConsentRosterChildId("");
      setConsentEvidenceRef("");
      setConsentFormOpen(false);
      setConsentNotice("Đã ghi nhận sự đồng ý.");
      setConsentToRevoke(null);
      setReload((value) => value + 1);
    } catch (cause) {
      const outcomeUnknown = cause instanceof BackendApiError
        && (cause.code === "INVALID_RESPONSE" || cause.status >= 500 || cause.status === 0 || cause.code === "NETWORK_ERROR");
      if (outcomeUnknown) {
        setConsentActionError("Đã gửi yêu cầu, hãy kiểm tra danh sách trước khi gửi lại.");
        setReload((value) => value + 1);
      } else {
        setConsentActionError(rosterError(cause));
        if (cause instanceof BackendApiError && (cause.status === 404 || cause.status === 409)) {
          setReload((value) => value + 1);
        }
      }
    } finally {
      consentMutationPending.current = false;
      setConsentMutationBusy(false);
    }
  };

  const revokeConsent = async (consentId: string) => {
    if (!writable || consentMutationPending.current) return;
    const target = consents.find((item) => item.consent_id === consentId);
    if (!target || target.state === "revoked") return;
    consentMutationPending.current = true;
    setConsentMutationBusy(true);
    setConsentActionError(null);
    setConsentNotice(null);
    try {
      const revoked = await teacherRosterApi.revokeConsent(organizationId ?? "", classId, consentId);
      setConsents((current) => current.map((item) => item.consent_id === consentId
        ? { ...item, state: revoked.state, effective: false }
        : item));
      setConsentToRevoke(null);
      setConsentNotice("Đã thu hồi sự đồng ý của phụ huynh.");
      setReload((value) => value + 1);
    } catch (cause) {
      setConsentActionError(rosterError(cause));
      setConsentToRevoke(null);
      if (cause instanceof BackendApiError && (cause.status === 404 || cause.status === 409)) {
        setReload((value) => value + 1);
      }
    } finally {
      consentMutationPending.current = false;
      setConsentMutationBusy(false);
    }
  };

  const moveTarget = moveTargets.find((item) => item.class_id === moveDraft?.targetClassId);
  const moveSignature = moveDraft && moveTarget
    ? JSON.stringify(["move", classId, moveDraft.childId, moveTarget.class_id, classRevision, moveTarget.class_revision])
    : "";
  const moveProfile = () => {
    if (!writable || !moveDraft || !moveTarget || moveTarget.class_revision === undefined || classRevision === undefined) return;
    const target = { classId: moveTarget.class_id, revision: moveTarget.class_revision };
    void runCommand(moveSignature, async (key) => {
      await teacherRosterApi.moveProfile(classId, classRevision, moveDraft.childId, target, key);
      return `Đã chuyển hồ sơ sang lớp “${moveTarget.display_name}”; lịch sử lớp trước đó được đóng và lưu lại.`;
    });
  };

  const renderConsents = (items: TeacherConsent[], showHeading = true) => (
      <section className="teacher-class-consents" aria-label="Sự đồng ý của phụ huynh">
        {showHeading && <h3>Sự đồng ý của phụ huynh</h3>}
        {!consentError && (items.length === 0
          ? <EmptyState title="Chưa có bản ghi đồng ý nào cho lớp này." />
          : <ul className="s2l-consent-list tp-consent-list">{items.map((consent) => {
            const revoked = consent.state === "revoked";
            const pending = consent.state === "pending" && !consent.effective;
            const childLabel = consentChildLabel(consent.child_id, visibleProfiles);
            const statusLabel = revoked
              ? "Đã thu hồi"
              : consent.effective
                ? "Hiệu lực"
                : pending
                  ? "Đang chờ xác thực, chưa hiệu lực"
                  : "Chưa có hiệu lực";
            const statusTone = revoked ? "neutral" : consent.effective ? "success" : "warn";
            return (
              <li key={consent.consent_id}>
                <strong className="tp-consent-child">{childLabel}</strong>
                <span className="tp-value-chip">{purposeLabel(consent.purpose_ref)}</span>
                <StatusBadge tone={statusTone} size="sm" dot>{statusLabel}</StatusBadge>
                {writable && !revoked && (
                  consentToRevoke === consent.consent_id
                    ? <span className="teacher-consent-confirm" role="group" aria-label={`Xác nhận thu hồi sự đồng ý cho ${childLabel}`}>
                      <span>Bạn có chắc muốn thu hồi sự đồng ý này?</span>
                      <Button type="button" variant="danger" size="sm" className="tp-quiet-danger" aria-label={`Xác nhận thu hồi sự đồng ý cho ${childLabel}`} disabled={consentMutationBusy} onClick={() => void revokeConsent(consent.consent_id)}>
                        {consentMutationBusy ? "Đang thu hồi…" : "Xác nhận thu hồi"}
                      </Button>
                      <Button type="button" variant="secondary" size="sm" aria-label={`Hủy thu hồi sự đồng ý cho ${childLabel}`} disabled={consentMutationBusy} onClick={() => setConsentToRevoke(null)}>Hủy</Button>
                    </span>
                    : <Button type="button" variant="danger" size="sm" className="tp-quiet-danger" disabled={consentMutationBusy} onClick={() => {
                      setConsentToRevoke(consent.consent_id);
                      setConsentActionError(null);
                    }} aria-label={`Thu hồi sự đồng ý cho ${childLabel}`}>Thu hồi</Button>
                )}
              </li>
            );
          })}</ul>
        )}
      </section>
  );
  const consentForm = writable && (
        <details className="teacher-panel tp-collapsible" open={consentDisclosureOpen}>
          <summary
            className="tp-collapsible-summary"
            onClick={(event) => {
              event.preventDefault();
              if (consentFormHasInput || consentActionError) {
                setConsentFormOpen(true);
                return;
              }
              setConsentFormOpen((open) => !open);
            }}
          >
            <span className="tp-collapsible-title"><span>Ghi nhận sự đồng ý của phụ huynh</span></span>
            <ChevronDown size={16} aria-hidden="true" />
          </summary>
          <div className="tp-form-column tp-collapsible-body">
            <p className="cozy-form-hint" style={{ marginTop: 0 }}>Nếu trẻ chưa có trong danh sách lớp, nhập mã trẻ thủ công. Bản ghi chưa có hiệu lực và không làm trẻ xuất hiện trong danh sách lớp.</p>
            {consentActionError && <Alert role="alert" tone="danger">{consentActionError}</Alert>}
            <form className="cozy-form-stack" onSubmit={recordConsent}>
                <div className="cozy-form-grid">
                  <FormField className="cozy-span-3" label="Chọn trẻ trong danh sách lớp" htmlFor="teacher-consent-roster-child">
                    <Select id="teacher-consent-roster-child" value={consentRosterChildId} disabled={consentMutationBusy} onChange={(event) => {
                      setConsentManualChildId("");
                      setConsentRosterChildId(event.target.value);
                    }}>
                      <option value="">Chọn trẻ trong danh sách lớp</option>
                      {visibleProfiles.map((profile) => (
                        <option key={profile.child_id} value={profile.child_id}>{shownChildName(profile.display_name)}</option>
                      ))}
                    </Select>
                  </FormField>
                  <FormField className="cozy-span-3" label="Mã trẻ" htmlFor="teacher-consent-child-id" help="Chỉ nhập khi trẻ chưa có trong danh sách lớp.">
                    <input id="teacher-consent-child-id" className="cozy-input" value={consentManualChildId} maxLength={128} disabled={consentMutationBusy} onChange={(event) => {
                      setConsentRosterChildId("");
                      setConsentManualChildId(event.target.value);
                    }} />
                  </FormField>
                  <FormField className="cozy-span-3" label="Mục đích" htmlFor="teacher-consent-purpose" required help="Ví dụ: học tập trên lớp.">
                    <input id="teacher-consent-purpose" className="cozy-input" value={consentPurposeRef} maxLength={128} required disabled={consentMutationBusy} onChange={(event) => setConsentPurposeRef(event.target.value)} />
                  </FormField>
                  <FormField className="cozy-span-3" label="Tham chiếu bằng chứng" htmlFor="teacher-consent-evidence" labelAction={<span className="cozy-form-optional">(không bắt buộc)</span>}>
                    <input id="teacher-consent-evidence" className="cozy-input" value={consentEvidenceRef} maxLength={512} disabled={consentMutationBusy} onChange={(event) => setConsentEvidenceRef(event.target.value)} />
                  </FormField>
                </div>
                <FormActionBar hint={!consentMutationBusy && !consentFormValid ? "Chọn trẻ trong danh sách lớp hoặc nhập mã trẻ hợp lệ." : undefined}>
                  <Button type="submit" variant="primary" loading={consentMutationBusy} disabled={consentMutationBusy || !consentFormValid}>
                    {consentMutationBusy ? "Đang ghi nhận…" : "Ghi nhận sự đồng ý"}
                  </Button>
                </FormActionBar>
            </form>
          </div>
        </details>
  );

  return (
    <div className="s2l-page teacher-workspace">
      <button type="button" className="s2l-secondary-link" onClick={() => navigate("/teacher/t05-classes-and-children")}><ArrowLeft size={16} aria-hidden="true" />Danh sách lớp</button>
      <div className="teacher-class-top"><div><p className="teacher-class-eyebrow">Giáo viên · Danh sách lớp</p><h1>{classItem?.display_name ?? "Chi tiết lớp"}</h1>{classItem && !loading && !error && <div className="teacher-class-stats"><div><strong>{visibleProfiles.length}</strong><span>hồ sơ trong lớp</span></div><div><strong>{consents.filter((consent) => consent.effective).length}</strong><span>đồng ý còn hiệu lực</span></div></div>}</div><Button type="button" disabled={loading || busy} onClick={() => setReload((value) => value + 1)}><RefreshCw size={16} aria-hidden="true" />Tải lại</Button></div>
      {loading && <Alert>Đang tải danh sách lớp và sự đồng ý của phụ huynh…</Alert>}
      {error && <Alert tone="danger">{error}</Alert>}
      {classItem && !error && classItem.state !== "active" && <div className="s2l-note" role="status"><LockKeyhole size={15} aria-hidden="true" />{CLASS_READ_ONLY}</div>}
      {notice && <p className="s2l-note" role="status">{notice}</p>}
      {consentNotice &&<p className="s2l-muted-copy" role="status">{consentNotice}</p>}
      {classItem && !error && profileError && <Alert tone="danger">{profileHasPartialData ? "Danh sách hồ sơ chỉ tải được một phần: " : "Hồ sơ chưa thể hiển thị: "}{profileError}</Alert>}
      {classItem && !error && consentError && <Alert tone="danger">Chi tiết trạng thái đồng ý của phụ huynh chưa thể tải; danh sách lớp vẫn hiển thị theo quyền hiện tại.</Alert>}
      {classItem && !loading && !error && <>
        <div className="teacher-class-layout">
          <section className="teacher-class-card" aria-labelledby="teacher-roster-title">
            <h2 id="teacher-roster-title">Học sinh</h2><TeacherSearch label="Tìm hồ sơ theo tên hoặc tuổi" value={rosterQuery} onChange={setRosterQuery} />
            {visibleProfiles.length === 0 ? profileError && !profileHasPartialData ? null : activeProfileCount > 0 ? <p className="s2l-note">Lớp có {activeProfileCount} hồ sơ đang hoạt động nhưng chưa có hồ sơ nào đủ điều kiện hiển thị.</p> : <EmptyState title="Chưa có hồ sơ có sự đồng ý còn hiệu lực cho lớp này." /> : matchingProfiles.length === 0 ? <EmptyState title="Không có hồ sơ phù hợp." /> : <div className="teacher-class-list">{matchingProfiles.map((profile) => <button type="button" key={profile.child_id} className="teacher-class-row" aria-pressed={selected?.child_id === profile.child_id} onClick={() => { setSelectedId(profile.child_id); setMoveDraft(null); }}><span className="teacher-class-avatar" aria-hidden="true">{shownChildName(profile.display_name).trim().slice(0, 1) || "•"}</span><span className="teacher-class-row-name"><strong>{shownChildName(profile.display_name)}</strong><small>{ageText(profile.age_months)}</small></span>{!isUnconsentedSynthetic(profile) && <span className="teacher-class-dot" role="img" aria-label="Đủ điều kiện" />}</button>)}</div>}
            {(!loading && writable) && <details className="teacher-class-create tp-collapsible">
              <summary className="tp-collapsible-summary"><span>+ Tạo hồ sơ</span><ChevronDown size={16} aria-hidden="true" /></summary>
              <div className="tp-form-column tp-collapsible-body">
                <p className="cozy-form-hint" style={{ marginTop: 0 }}>Hồ sơ này chỉ dùng để kiểm tra quy trình của lớp, không nhập dữ liệu của trẻ thật. Tên phải bắt đầu đúng bằng “{SYNTHETIC_NAME_PREFIX}” rồi đến tên hiển thị.</p>
                <form className="cozy-form-stack" onSubmit={(event) => { event.preventDefault(); createProfile(); }}>
                  <FormField label="Tên hiển thị" htmlFor="teacher-profile-name" required error={nameProblem} help={`Gõ đúng phần “${SYNTHETIC_NAME_PREFIX}” ở đầu tên.`}><input id="teacher-profile-name" className="cozy-input" value={profileName} maxLength={PROFILE_NAME_MAX} required disabled={busy} onChange={(event) => setProfileName(event.target.value)} /></FormField>
                  <FormField label="Tuổi (tháng)" htmlFor="teacher-profile-age" required error={ageProblem} help={`Từ ${PROFILE_AGE_MONTHS.min} đến ${PROFILE_AGE_MONTHS.max} tháng.`}><input id="teacher-profile-age" className="cozy-input" type="number" min={PROFILE_AGE_MONTHS.min} max={PROFILE_AGE_MONTHS.max} step={1} value={ageMonths} required disabled={busy} onChange={(event) => setAgeMonths(event.target.value)} /></FormField>
                  {commandError && !moveDraft && <Alert role="alert" tone="danger">{commandError}</Alert>}
                  <FormActionBar hint={!busy && inputProblem ? `Nhập tên hợp lệ và tuổi từ ${PROFILE_AGE_MONTHS.min}–${PROFILE_AGE_MONTHS.max} tháng để bật nút tạo hồ sơ.` : undefined}><Button type="submit" variant="primary" loading={busy} disabled={busy || Boolean(inputProblem)}>{busy ? "Đang gửi…" : retrySignature !== null && retrySignature === createSignature ? "Gửi lại cùng yêu cầu" : "Tạo hồ sơ"}</Button></FormActionBar>
                </form>
              </div>
            </details>}
          </section>
          {selected && <section className="teacher-class-card teacher-class-detail" aria-label={shownChildName(selected.display_name)}>
            <div className="teacher-class-header"><span className="teacher-class-avatar" aria-hidden="true">{shownChildName(selected.display_name).trim().slice(0, 1) || "•"}</span><div><h2>{shownChildName(selected.display_name)}</h2><p>{isUnconsentedSynthetic(selected) ? ageText(selected.age_months) : "Đủ điều kiện"}</p></div>{writable && moveTargets.length > 0 && moveDraft?.childId !== selected.child_id && <Button className="teacher-class-move" type="button" disabled={busy} onClick={() => { setMoveDraft({ childId: selected.child_id, targetClassId: "" }); setCommandError(null); }}>Chuyển lớp</Button>}</div>
                    {moveDraft?.childId === selected.child_id && (
                      <div className="teacher-roster-move" role="group" aria-label={`Chuyển lớp cho ${shownChildName(selected.display_name)}`}>
                        <FormField label="Lớp đích" htmlFor={`move-target-${selected.child_id}`} required help="Khi chuyển lớp, lịch sử lớp trước đó được đóng và lưu lại.">
                          <Select id={`move-target-${selected.child_id}`} aria-label="Lớp đích" value={moveDraft.targetClassId} disabled={busy} onChange={(event) => setMoveDraft({ childId: selected.child_id, targetClassId: event.target.value })}>
                            <option value="" disabled>Chọn lớp</option>
                            {moveTargets.map((item) => <option key={item.class_id} value={item.class_id}>{item.display_name}</option>)}
                          </Select>
                        </FormField>
                        {commandError && <Alert role="alert" tone="danger">{commandError}</Alert>}
                        <FormActionBar hint={!busy && !moveTarget ? "Chọn lớp đích để bật nút xác nhận chuyển lớp." : undefined}>
                          <Button type="button" variant="secondary" disabled={busy} onClick={() => setMoveDraft(null)}>Hủy</Button>
                          <Button type="button" variant="primary" loading={busy} disabled={busy || !moveTarget} onClick={moveProfile}>
                            {retrySignature !== null && retrySignature === moveSignature ? "Gửi lại cùng yêu cầu" : "Xác nhận chuyển lớp"}
                          </Button>
                        </FormActionBar>
                      </div>
                    )}

            <TeacherClassAgeCheck key={selected.child_id} organizationId={organizationId ?? ""} classId={classId} childId={selected.child_id} childName={shownChildName(selected.display_name)} ageMonths={selected.age_months} parentBandRef={parentBandRef} parentAgeMonths={parentAgeMonths} canEdit={writable && !busy} onSaved={() => { setNotice("Đã cập nhật tuổi trong lớp."); setReload((value) => value + 1); }} />
            <div className="teacher-class-tabs" role="tablist" aria-label="Thông tin học sinh" onKeyDown={(event) => { if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return; event.preventDefault(); const index = tabs.indexOf(tab); const next = tabs[(index + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length]; setTab(next); document.getElementById(`teacher-class-tab-${next}`)?.focus(); }}>{tabs.map((item) => <button key={item} id={`teacher-class-tab-${item}`} type="button" role="tab" aria-selected={tab === item} aria-controls={`teacher-class-panel-${item}`} tabIndex={tab === item ? 0 : -1} onClick={() => setTab(item)}>{item === "profile" ? "Tổng quan" : "Phụ huynh"}</button>)}</div>
            <div role="tabpanel" id={`teacher-class-panel-${tab}`} aria-labelledby={`teacher-class-tab-${tab}`}>
              {tab === "profile" && <><div className="teacher-class-facts"><div><small>Tuổi</small><strong>{ageText(selected.age_months)}</strong>{parentBandText && <p>{parentBandText}</p>}</div>{!isUnconsentedSynthetic(selected) && <div><small>Đồng ý</small><strong>{consentError ? "Chưa tải được" : consents.some((consent) => consent.child_id === selected.child_id && consent.effective) ? "Còn hiệu lực" : "Chưa có hiệu lực"}</strong><p>{consents.filter((consent) => consent.child_id === selected.child_id && consent.effective).map((consent) => purposeLabel(consent.purpose_ref)).join(", ")}</p></div>}<div><small>Chia sẻ từ phụ huynh</small><strong>{isClassTeacher ? shareSummary?.childId === selected.child_id ? shareSummary.status : "Đang tải…" : "Chưa tải được"}</strong>{isClassTeacher && shareSummary?.childId === selected.child_id && shareSummary.profile && <p>Đến {formatDateDdMmYyyy(shareSummary.profile.expires_at)}</p>}</div><TeacherProfileInterestsFact key={selected.child_id} organizationId={organizationId ?? ""} classId={classId} childId={selected.child_id} reloadKey={reload} parentInterests={parentInterests} /></div></>}
              {tab === "parent" && isClassTeacher && <><TeacherParentSharePanel key={selected.child_id} expanded organizationId={organizationId ?? ""} classId={classId} childId={selected.child_id} canAccept={writable && !busy} classAgeMonths={selected.age_months} onShared={() => setShareReload((value) => value + 1)} />{renderConsents(consents.filter((consent) => consent.child_id === selected.child_id))}{consentForm}</>}
              {!isClassTeacher && renderConsents(consents.filter((consent) => consent.child_id === selected.child_id))}
            </div>
            <div className={tab === "profile" ? "teacher-class-panels" : "teacher-class-panels teacher-class-panels-inactive"} onClickCapture={(event) => { if ((event.target as HTMLElement).closest(".teacher-profile-panel-actions")) setTab("profile"); }}><TeacherProfilePanels key={selected.child_id} organizationId={organizationId ?? ""} classId={classId} childId={selected.child_id} canEdit={writable && !busy} onProfileSaved={() => setReload((value) => value + 1)} parentInterests={parentInterests} /></div>
          </section>}
        </div>
        {otherConsents.length > 0 && <details className="teacher-class-other tp-collapsible"><summary className="tp-collapsible-summary"><span>Đồng ý của trẻ ngoài danh sách lớp</span><ChevronDown size={16} aria-hidden="true" /></summary><div className="tp-collapsible-body">{consentActionError && selected && isClassTeacher && tab !== "parent" && <Alert role="alert" tone="danger">{consentActionError}</Alert>}<label><input type="checkbox" checked={showRevoked} onChange={(event) => setShowRevoked(event.target.checked)} /> Hiện bản ghi đã thu hồi</label>{renderConsents(otherConsents.filter((consent) => showRevoked || consent.state !== "revoked"), false)}</div></details>}
        {(!selected || !isClassTeacher) && consentForm}
      </>}
    </div>
  );
}

export function T05ClassDetailPage({ classId }: { classId: string }) {
  return <TeacherApiClassDetailPage classId={classId} />;
}
