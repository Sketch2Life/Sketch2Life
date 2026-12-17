import type { LessonContent } from '../../../shared/api/backendApi'
import { TEACHER_AGE_BANDS, teacherAgeBandLabel } from './ageBands'
import { parseLessonDrawingStep } from './lessonDrawingSteps'
import { splitPreviewNotes, type PreviewValues } from './useTeacherLessonPreview'

const ACTIVITY_KIND_LABEL = { outdoor: 'Ngoài trời', indoor: 'Trong lớp', mixed: 'Kết hợp' } as const

/**
 * The slide preview input for one lesson. The Teacher lesson page and the Manager review page
 * (FEAT-116 item 18) build the same deck from the same lesson content.
 */
export function lessonPreviewValues(content: LessonContent): PreviewValues {
  const ageBand = TEACHER_AGE_BANDS.find((band) => band.ref === content.target_age_band_ref && band.version === content.target_age_band_version)
  const drawingLines = splitPreviewNotes(content.drawing_steps_text).map(parseLessonDrawingStep)
  return {
    topic: content.topic,
    ageMonths: ageBand ? Number(ageBand.ref.match(/^age-(\d+)-/)?.[1]) || 0 : 0,
    ageLabel: content.target_age_band_ref ? teacherAgeBandLabel(content.target_age_band_ref) : undefined,
    title: content.title,
    drawingSubject: content.drawing_subject,
    showDrawingSubject: true,
    objectives: content.objectives,
    actions: drawingLines.map((step) => step.action),
    placements: drawingLines.map((step) => step.placement),
    knowledge: content.subject_learning_notes,
    activities: content.activities.map((activity) => ({
      activity_ref: null,
      title: activity.title,
      goal: activity.objective,
      materials: activity.materials_text,
      preparation: activity.preparation_text,
      instructions: activity.instructions_text,
      safety_notes: activity.safety_notes,
      observation_notes: activity.observation_notes,
      activity_kind_label: ACTIVITY_KIND_LABEL[activity.activity_kind],
    })),
  }
}
