import type { LessonContent } from "../../../shared/api/backendApi";
import { Button } from "../../../shared/ui";
import { LessonIllustrationPanel } from "../../teacher/components/LessonIllustrationPanel";
import { LessonReadView } from "../../teacher/components/LessonReadView";
import { TeacherDeckPresentation } from "../../teacher/components/TeacherDeckPresentation";
import { lessonPreviewValues } from "../../teacher/services/lessonPreviewValues";
import { useLessonPicture } from "../../teacher/services/useLessonPicture";
import { useTeacherLessonPreview } from "../../teacher/services/useTeacherLessonPreview";
import { MgIcon } from "./MgIcon";

interface Props {
  organizationId: string;
  lessonId: string;
  content: LessonContent;
  approved: boolean;
}

/**
 * The lesson as the Teacher reads it, shown read-only to the School Manager who reviews a public
 * request (FEAT-116 item 18). The backend lets a Manager of the same school read the approved
 * catalog drawing of the lesson and its drawing steps (item 18b); choosing, searching and
 * approving drawings stay with the Teacher and the platform, so no such control is shown here.
 */
export function ManagerLessonReview({ organizationId, lessonId, content, approved }: Props) {
  const preview = useTeacherLessonPreview(lessonPreviewValues(content));
  const picture = useLessonPicture({
    organizationId,
    lessonId,
    imageRef: content.illustration?.image_asset_ref ?? null,
    enabled: preview.open,
  });
  return (
    <div className="manager-lesson-review teacher-lesson-view">
      <div className="manager-lesson-review-actions">
        <Button
          ref={preview.buttonRef}
          type="button"
          variant="secondary"
          disabled={!preview.deck.slides.length}
          iconLeft={<MgIcon name="book" size={17} variant="navigation" />}
          onClick={preview.openPreview}
        >
          Xem trình chiếu
        </Button>
      </div>
      {preview.open && preview.deck.slides.length > 0 && (
        <TeacherDeckPresentation
          deck={preview.deck}
          picture={picture}
          activitiesApproved={approved}
          onClose={preview.closePreview}
          status={{ label: "Chờ duyệt công khai", note: "Quản lý trường xem trước khi quyết định" }}
        />
      )}
      <LessonIllustrationPanel
        key={lessonId}
        organizationId={organizationId}
        lessonId={lessonId}
        subject={content.drawing_subject}
        topic={content.topic}
        illustration={content.illustration}
        editing={false}
      />
      <LessonReadView content={content} />
    </div>
  );
}
