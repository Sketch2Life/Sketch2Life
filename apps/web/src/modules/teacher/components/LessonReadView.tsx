import type { LessonContent } from "../../../shared/api/backendApi";
import { teacherAgeBandLabel } from "../services/ageBands";

const KIND_LABEL = { outdoor: "Ngoài trời", indoor: "Trong lớp", mixed: "Kết hợp" } as const;

const lines = (text: string) => text.split("\n").map((line) => line.trim()).filter(Boolean);

function Block({ label, text }: { label: string; text: string | null | undefined }) {
  if (!text?.trim()) return null;
  return (
    <div className="teacher-lesson-read-block">
      <dt>{label}</dt>
      <dd>{text.trim()}</dd>
    </div>
  );
}

/** Read-only layout of one lesson (FEAT-114 revision 6). It has no inputs. */
export function LessonReadView({ content }: { content: LessonContent }) {
  const objectives = content.objectives.map((item) => item.trim()).filter(Boolean);
  const steps = lines(content.drawing_steps_text);
  return (
    <article className="teacher-lesson-read" aria-label="Nội dung giáo án">
      <dl className="teacher-lesson-read-meta">
        <div><dt>Chủ đề</dt><dd>{content.topic || "—"}</dd></div>
        <div><dt>Nhóm tuổi</dt><dd>{content.target_age_band_ref ? teacherAgeBandLabel(content.target_age_band_ref) : "—"}</dd></div>
        <div><dt>Đối tượng cần vẽ</dt><dd>{content.drawing_subject || "—"}</dd></div>
      </dl>

      <section aria-labelledby="lesson-read-objectives">
        <h3 id="lesson-read-objectives">Mục tiêu học tập</h3>
        {objectives.length ? <ul>{objectives.map((item, index) => <li key={index}>{item}</li>)}</ul> : <p className="tw-sub">Chưa có mục tiêu.</p>}
      </section>

      <section aria-labelledby="lesson-read-steps">
        <h3 id="lesson-read-steps">Các bước hướng dẫn vẽ</h3>
        {steps.length ? <ol>{steps.map((item, index) => <li key={index}>{item}</li>)}</ol> : <p className="tw-sub">Chưa có bước vẽ.</p>}
      </section>

      <section aria-labelledby="lesson-read-notes">
        <h3 id="lesson-read-notes">Ghi chú</h3>
        <dl className="teacher-lesson-read-blocks">
          <Block label="Ghi chú kiến thức" text={content.subject_learning_notes} />
          <Block label="Định hướng kịch bản" text={content.script_direction} />
        </dl>
        {!content.subject_learning_notes.trim() && !content.script_direction?.trim() && <p className="tw-sub">Chưa có ghi chú.</p>}
      </section>

      <section aria-labelledby="lesson-read-activities">
        <h3 id="lesson-read-activities">Hoạt động thực hành</h3>
        {content.activities.length === 0 && <p className="tw-sub">Chưa có hoạt động.</p>}
        {content.activities.map((activity, index) => (
          <div key={index} className="teacher-lesson-read-activity">
            <h4>
              {index + 1}. {activity.title || "Hoạt động"}
              <span className="tp-value-chip">{KIND_LABEL[activity.activity_kind] ?? activity.activity_kind}</span>
            </h4>
            <dl className="teacher-lesson-read-blocks">
              <Block label="Mục tiêu" text={activity.objective} />
              <Block label="Hướng dẫn" text={activity.instructions_text} />
              <Block label="An toàn" text={activity.safety_notes} />
              <Block label="Vật liệu" text={activity.materials_text} />
              <Block label="Chuẩn bị" text={activity.preparation_text} />
              <Block label="Lưu ý quan sát" text={activity.observation_notes} />
            </dl>
          </div>
        ))}
      </section>
    </article>
  );
}
