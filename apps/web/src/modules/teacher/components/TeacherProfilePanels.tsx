import { useCallback, useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { BackendApiError, createIdempotencyKey } from "../../../shared/api/backendApi";
import { teacherProfileApi } from "../../../shared/api/teacherProfileApi";
import type {
  Be1ProfileRevisionV1,
  ProfileEditRequestV1,
} from "../../../shared/api/teacherProfileApi";
import {
  CLASS_READ_ONLY,
  NOT_FOUND_OR_NO_ACCESS,
  PROFILE_AGE_MONTHS,
  PROFILE_NAME_MAX,
  SYNTHETIC_NAME_PREFIX,
} from "../../../shared/api/teacherRosterApi";
import { Button, FormField, formatDateTimeDdMmYyyy } from "../../../shared/ui";
import { FormActionBar } from "./FormActionBar";
import { shownChildName } from "../../../shared/api/teacherRosterApi";

const RETRY_LATER = "Chưa thể hoàn tất thao tác lúc này. Hãy thử lại sau.";
const PROFILE_EDIT_UNAVAILABLE = "Hồ sơ hiện chưa khả dụng để chỉnh sửa.";
const PROFILE_HISTORY_ERROR = "Không thể tải lịch sử hồ sơ lúc này.";
const STALE_REVIEW = "Thông tin đã thay đổi. Đã tải bản mới nhất; hãy kiểm tra lại trước khi lưu.";
const DIAGNOSIS_INTEREST = "Sở thích không nên nêu chẩn đoán.";
function hasControlCharacters(value: string): boolean {
  return Array.from(value).some((character) => {
    const codePoint = character.codePointAt(0)!;
    return codePoint <= 0x1f || (codePoint >= 0x7f && codePoint <= 0x9f);
  });
}

type ApiFieldIssue = { field: string; code: string };
type ApiFailure = BackendApiError & { fieldErrors?: ApiFieldIssue[]; currentVersion?: number };

function apiFailure(cause: unknown): ApiFailure | null {
  return cause instanceof BackendApiError ? cause as ApiFailure : null;
}

function issueFor(cause: unknown, fields: string[]): ApiFieldIssue | undefined {
  return apiFailure(cause)?.fieldErrors?.find((issue) => fields.some((field) => (
    issue.field === field
    || issue.field.startsWith(`${field}.`)
    || issue.field.startsWith(`${field}[`)
  )));
}

function isRetryableOutcome(cause: unknown): boolean {
  const failure = apiFailure(cause);
  return Boolean(failure && (failure.status === 0 || failure.status === 408 || failure.status >= 500));
}

function profileFailureMessage(cause: unknown, editing = false): string {
  const failure = apiFailure(cause);
  if (!failure) return editing ? RETRY_LATER : PROFILE_HISTORY_ERROR;
  if (failure.status === 404 || failure.code === "RESOURCE_NOT_FOUND") return NOT_FOUND_OR_NO_ACCESS;
  if (failure.code === "CONSENT_NOT_EFFECTIVE") return PROFILE_EDIT_UNAVAILABLE;
  if (failure.code === "INVALID_STATE_TRANSITION") return CLASS_READ_ONLY;
  if (failure.status === 503 || failure.status === 0 || failure.status === 408) return RETRY_LATER;
  if (failure.status === 403) return "Tài khoản chưa được cấp quyền cho dữ liệu này.";
  if (failure.status === 400) return "Hãy kiểm tra các trường rồi thử lại.";
  return editing ? RETRY_LATER : PROFILE_HISTORY_ERROR;
}

function utf8Length(value: string): number {
  return new TextEncoder().encode(value).length;
}

function characterLength(value: string): number {
  return Array.from(value).length;
}

function ageBandLabel(revision: Be1ProfileRevisionV1): string {
  if (!revision.age_band) return "Không có nhóm tuổi";
  const labels: Record<string, string> = {
    AGE_36_71: "36–71 tháng",
    AGE_72_107: "72–107 tháng",
    AGE_108_120: "108–120 tháng",
  };
  return labels[revision.age_band.band_code] ?? "Không có nhóm tuổi";
}

function createdAtLabel(value: string): string {
  return formatDateTimeDdMmYyyy(value, "Thời điểm không khả dụng");
}

function profileDraftProblem(
  name: string,
  ageText: string,
  interests: string[],
): { name?: string; age?: string; interests?: string } {
  const issues: { name?: string; age?: string; interests?: string } = {};
  if (
    !name.startsWith(SYNTHETIC_NAME_PREFIX)
    || characterLength(name) < 11
    || characterLength(name) > PROFILE_NAME_MAX
    || hasControlCharacters(name)
  ) issues.name = `Tên cần có từ 1 đến ${PROFILE_NAME_MAX - SYNTHETIC_NAME_PREFIX.length} ký tự hợp lệ.`;
  const age = Number(ageText);
  if (!Number.isInteger(age) || age < PROFILE_AGE_MONTHS.min || age > PROFILE_AGE_MONTHS.max) {
    issues.age = `Tuổi phải từ ${PROFILE_AGE_MONTHS.min} đến ${PROFILE_AGE_MONTHS.max} tháng.`;
  }
  if (interests.length > 20) issues.interests = "Có thể thêm tối đa 20 sở thích.";
  else if (new Set(interests).size !== interests.length) issues.interests = "Mỗi sở thích chỉ được thêm một lần.";
  else if (interests.some((interest) => (
    characterLength(interest) < 1
    || characterLength(interest) > 80
    || utf8Length(interest) > 320
    || interest !== interest.trim()
    || interest !== interest.normalize("NFC")
    || hasControlCharacters(interest)
  ))) issues.interests = "Mỗi sở thích cần từ 1 đến 80 ký tự hợp lệ.";
  return issues;
}

function profileEditBody(
  head: Be1ProfileRevisionV1,
  name: string,
  ageText: string,
  interests: string[],
): ProfileEditRequestV1 | null {
  const body: ProfileEditRequestV1 = { expected_revision: head.revision_no };
  if (name !== head.display_name) body.display_name = name;
  const age = Number(ageText);
  if (age !== head.age_months) body.age_months = age;
  if (JSON.stringify(interests) !== JSON.stringify(head.structured_interests)) body.structured_interests = interests;
  return Object.keys(body).length > 1 ? body : null;
}

type PanelProps = {
  organizationId: string;
  classId: string;
  childId: string;
  canEdit: boolean;
  onProfileSaved: () => void;
  onClose: () => void;
  /** Interests the parent currently shares, if any. */
  parentInterests?: string | null;
};

function ProfileRevisionsPanel({ organizationId, classId, childId, canEdit, onProfileSaved, onClose, parentInterests = null }: PanelProps) {
  const [items, setItems] = useState<Be1ProfileRevisionV1[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [readError, setReadError] = useState<string | null>(null);
  const [editOpen, setEditOpen] = useState(false);
  const [name, setName] = useState("");
  const [ageText, setAgeText] = useState("");
  const [interests, setInterests] = useState<string[]>([]);
  const [interestInput, setInterestInput] = useState("");
  const [nameIssue, setNameIssue] = useState<string | undefined>();
  const [ageIssue, setAgeIssue] = useState<string | undefined>();
  const [interestIssue, setInterestIssue] = useState<string | undefined>();
  const [editMessage, setEditMessage] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [retryAvailable, setRetryAvailable] = useState(false);
  const pendingEdit = useRef<{ signature: string; key: string } | null>(null);
  const alive = useRef(true);

  const applyFirstPage = useCallback((page: { items: Be1ProfileRevisionV1[]; next_cursor: string | null }) => {
    setItems(page.items);
    setNextCursor(page.next_cursor);
    setReadError(null);
    const head = page.items[0];
    if (head) {
      setName(head.display_name);
      setAgeText(String(head.age_months));
      setInterests(head.structured_interests);
    }
  }, []);

  const loadFirstPage = useCallback(async () => {
    try {
      const page = await teacherProfileApi.listProfileRevisions(organizationId, classId, childId);
      if (alive.current) applyFirstPage(page);
      return page;
    } catch (cause) {
      if (alive.current) {
        setItems([]);
        setNextCursor(null);
        setReadError(profileFailureMessage(cause));
      }
      return null;
    } finally {
      if (alive.current) setLoading(false);
    }
  }, [applyFirstPage, childId, classId, organizationId]);

  useEffect(() => {
    alive.current = true;
    void loadFirstPage();
    return () => { alive.current = false; };
  }, [loadFirstPage]);

  const loadMore = async () => {
    if (!nextCursor || loadingMore) return;
    const cursor = nextCursor;
    setLoadingMore(true);
    setReadError(null);
    try {
      const page = await teacherProfileApi.listProfileRevisions(organizationId, classId, childId, cursor);
      if (!alive.current) return;
      setItems((current) => {
        const seen = new Set(current.map((item) => item.profile_revision_id));
        return [...current, ...page.items.filter((item) => !seen.has(item.profile_revision_id))];
      });
      setNextCursor(page.next_cursor);
    } catch (cause) {
      if (alive.current) setReadError(profileFailureMessage(cause));
    } finally {
      if (alive.current) setLoadingMore(false);
    }
  };

  const head = items[0];
  const validation = profileDraftProblem(name, ageText, interests);
  const body = head ? profileEditBody(head, name, ageText, interests) : null;
  const saveProfile = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!head || !canEdit || saving || !body) return;
    setNameIssue(validation.name);
    setAgeIssue(validation.age);
    setInterestIssue(validation.interests);
    setEditMessage(null);
    if (validation.name || validation.age || validation.interests) return;

    const signature = JSON.stringify(body);
    const key = pendingEdit.current?.signature === signature ? pendingEdit.current.key : createIdempotencyKey();
    pendingEdit.current = { signature, key };
    setSaving(true);
    try {
      await teacherProfileApi.editProfile(organizationId, classId, childId, body, key);
      if (!alive.current) {
        onProfileSaved();
        return;
      }
      pendingEdit.current = null;
      setRetryAvailable(false);
      setEditOpen(false);
      setEditMessage("Đã lưu phiên bản hồ sơ mới.");
      await loadFirstPage();
      if (alive.current) onProfileSaved();
    } catch (cause) {
      if (!alive.current) return;
      const failure = apiFailure(cause);
      if (failure?.code === "STALE_REVISION") {
        pendingEdit.current = null;
        setRetryAvailable(false);
        setLoading(true);
        const page = await loadFirstPage();
        if (!alive.current) return;
        if (page?.items[0]) {
          setEditOpen(true);
          setName(page.items[0].display_name);
          setAgeText(String(page.items[0].age_months));
          setInterests(page.items[0].structured_interests);
          setEditMessage(STALE_REVIEW);
        } else {
          setEditMessage(profileFailureMessage(cause, true));
        }
      } else if (failure?.status === 404 || failure?.code === "CONSENT_NOT_EFFECTIVE") {
        pendingEdit.current = null;
        setRetryAvailable(false);
        setItems([]);
        setNextCursor(null);
        setReadError(profileFailureMessage(cause, true));
        setEditOpen(false);
        setEditMessage(null);
      } else {
        const diagnosis = issueFor(cause, ["structured_interests"]);
        if (diagnosis?.code === "DIAGNOSIS_LIKE") setInterestIssue(DIAGNOSIS_INTEREST);
        if (!isRetryableOutcome(cause)) pendingEdit.current = null;
        setRetryAvailable(isRetryableOutcome(cause));
        setEditMessage(profileFailureMessage(cause, true));
        if (failure?.code === "INVALID_STATE_TRANSITION") onProfileSaved();
      }
    } finally {
      if (alive.current) setSaving(false);
    }
  };

  const setDraftChanged = (update: () => void) => {
    pendingEdit.current = null;
    setRetryAvailable(false);
    setEditMessage(null);
    update();
  };

  const addInterest = () => {
    const value = interestInput.trim().normalize("NFC");
    if (!value || characterLength(value) > 80 || utf8Length(value) > 320 || hasControlCharacters(value)) {
      setInterestIssue("Mỗi sở thích cần từ 1 đến 80 ký tự hợp lệ.");
      return;
    }
    if (interests.length >= 20) {
      setInterestIssue("Có thể thêm tối đa 20 sở thích.");
      return;
    }
    if (interests.includes(value)) {
      setInterestIssue("Mỗi sở thích chỉ được thêm một lần.");
      return;
    }
    setDraftChanged(() => {
      setInterests((current) => [...current, value]);
      setInterestInput("");
      setInterestIssue(undefined);
    });
  };

  const parentItems = Array.from(new Set((parentInterests ?? "").split(/[,;]/).map((item) => item.trim().normalize("NFC")).filter(Boolean)));
  const missingParentItems = parentItems.filter((item) => !interests.includes(item));
  const addParentInterests = () => {
    const next = [...interests, ...missingParentItems];
    const problem = profileDraftProblem(name, ageText, next).interests;
    if (problem) {
      setInterestIssue(problem);
      return;
    }
    setDraftChanged(() => { setInterests(next); setInterestIssue(undefined); });
  };

  return (
    <section className="s2l-data-card teacher-profile-panel" aria-label="Lịch sử hồ sơ">
      <div className="s2l-section-heading">
        <div><h3>Lịch sử hồ sơ</h3><p>Các phiên bản mới nhất hiển thị trước.</p></div>
        <button type="button" className="s2l-button" onClick={onClose}>Đóng</button>
      </div>
      {loading && <p role="status">Đang tải lịch sử hồ sơ…</p>}
      {readError && <p role="alert">{readError}</p>}
      {!loading && !readError && items.length === 0 && <p>Chưa có phiên bản hồ sơ.</p>}
      {!loading && !readError && items.map((revision) => (
        <article className="teacher-profile-revision" key={revision.profile_revision_id}>
          <h4>Phiên bản {revision.revision_no}</h4>
          <p><strong>{shownChildName(revision.display_name)}</strong> · {revision.age_months} tháng · {ageBandLabel(revision)}</p>
          <p>Sở thích: {revision.structured_interests.length ? revision.structured_interests.join(", ") : "Chưa có"}</p>
          <p>Thời điểm: {createdAtLabel(revision.created_at)}</p>
        </article>
      ))}
      {nextCursor && !readError && <button type="button" className="s2l-button" disabled={loadingMore} onClick={() => void loadMore()}>
        {loadingMore ? "Đang tải…" : "Tải thêm"}
      </button>}
      {head && !editOpen && <button type="button" className="s2l-button" disabled={!canEdit || loading} onClick={() => {
        setName(head.display_name);
        setAgeText(String(head.age_months));
        setInterests(head.structured_interests);
        setEditMessage(null);
        setRetryAvailable(false);
        setEditOpen(true);
      }}>Sửa hồ sơ</button>}
      {editOpen && head && <form className="teacher-profile-edit" autoComplete="off" onSubmit={(event) => void saveProfile(event)}>
        <h4>Sửa hồ sơ</h4>
        <FormField label="Tên hiển thị" htmlFor={`profile-name-${childId}`} error={nameIssue} help="Không nhập tên trẻ thật.">
          <input
            id={`profile-name-${childId}`}
            className="cozy-input"
            value={name.startsWith(SYNTHETIC_NAME_PREFIX) ? name.slice(SYNTHETIC_NAME_PREFIX.length) : name}
            disabled={saving}
            autoComplete="off"
            onChange={(event) => setDraftChanged(() => { setName(SYNTHETIC_NAME_PREFIX + event.target.value); setNameIssue(undefined); })}
          />
        </FormField>
        <FormField label="Tuổi (tháng)" htmlFor={`profile-age-${childId}`} error={ageIssue}>
          <input
            id={`profile-age-${childId}`}
            className="cozy-input"
            type="number"
            min={PROFILE_AGE_MONTHS.min}
            max={PROFILE_AGE_MONTHS.max}
            step={1}
            value={ageText}
            disabled={saving}
            onChange={(event) => setDraftChanged(() => { setAgeText(event.target.value); setAgeIssue(undefined); })}
          />
        </FormField>
        <FormField label="Sở thích" htmlFor={`profile-interest-${childId}`} error={interestIssue}>
          <div className="teacher-profile-interest-entry">
            <input
              id={`profile-interest-${childId}`}
              className="cozy-input"
              value={interestInput}
              disabled={saving}
              autoComplete="off"
            onChange={(event) => setDraftChanged(() => { setInterestInput(event.target.value); setInterestIssue(undefined); })}
            onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); addInterest(); } }}
            />
            <button type="button" className="s2l-button" disabled={saving} onClick={addInterest}>Thêm sở thích</button>
          </div>
          <ul className="teacher-profile-interest-list">
            {interests.map((interest, index) => <li key={`${index}-${interest}`}>
              <span>{interest}</span>
              <button type="button" className="s2l-button" disabled={saving} aria-label={`Xóa sở thích: ${interest}`} onClick={() => setDraftChanged(() => setInterests((current) => current.filter((_, itemIndex) => itemIndex !== index)))}>Xóa</button>
            </li>)}
          </ul>
        </FormField>
        {parentItems.length > 0 && <div className="teacher-profile-parent-interests">
          <p>Theo phụ huynh: <strong>{parentItems.join(", ")}</strong></p>
          <button type="button" className="s2l-button" disabled={saving || missingParentItems.length === 0} onClick={addParentInterests}>{missingParentItems.length === 0 ? "Đã thêm" : "Thêm vào sở thích"}</button>
        </div>}
        {editMessage && <p role="alert">{editMessage}</p>}
        <FormActionBar>
          <Button type="button" variant="secondary" disabled={saving} onClick={() => { pendingEdit.current = null; setEditOpen(false); }}>Hủy</Button>
          <Button type="submit" variant="primary" loading={saving} disabled={saving || !canEdit || Boolean(validation.name || validation.age || validation.interests) || !body}>
            {saving ? "Đang lưu…" : retryAvailable ? "Thử lại cùng yêu cầu" : "Lưu thay đổi"}
          </Button>
        </FormActionBar>
      </form>}
    </section>
  );
}

/** Overview fact card: class interests from the newest profile revision, plus what the parent currently shares. */
export function TeacherProfileInterestsFact({ organizationId, classId, childId, reloadKey = 0, parentInterests = null }: { organizationId: string; classId: string; childId: string; reloadKey?: number; parentInterests?: string | null }) {
  const [head, setHead] = useState<Be1ProfileRevisionV1 | null | undefined>(undefined);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let alive = true;
    teacherProfileApi.listProfileRevisions(organizationId, classId, childId)
      .then((page) => { if (alive) { setHead(page.items[0] ?? null); setFailed(false); } })
      .catch(() => { if (alive) setFailed(true); });
    return () => { alive = false; };
  }, [organizationId, classId, childId, reloadKey]);
  const value = failed ? "Chưa tải được" : head === undefined ? "Đang tải…" : head && head.structured_interests.length ? head.structured_interests.join(", ") : "Chưa có";
  return (
    <div>
      <small>Sở thích</small>
      <strong>{value}</strong>
      {parentInterests && <p>Theo phụ huynh: {parentInterests}</p>}
    </div>
  );
}

export function TeacherProfilePanels({ organizationId, classId, childId, canEdit, onProfileSaved, parentInterests }: Omit<PanelProps, "onClose">) {
  const [open, setOpen] = useState<"revisions" | null>(null);
  return (
    <div className="teacher-profile-panels">
      <div className="teacher-profile-panel-actions">
        <button type="button" className="s2l-button" aria-expanded={open === "revisions"} onClick={() => setOpen((current) => current === "revisions" ? null : "revisions")}>Lịch sử hồ sơ</button>
      </div>
      {open === "revisions" && <ProfileRevisionsPanel
        key={`${childId}-revisions`}
        organizationId={organizationId}
        classId={classId}
        childId={childId}
        canEdit={canEdit}
        onProfileSaved={onProfileSaved}
        parentInterests={parentInterests}
        onClose={() => setOpen(null)}
      />}
    </div>
  );
}
