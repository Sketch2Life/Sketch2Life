import { useEffect, useRef, useState } from 'react'
import { parseProgressiveDrawing, type ProgressiveDrawing, type TeacherSketchDeck } from '../components/TeacherDeckPresentation'
import { aiWorkflowService } from './aiWorkflowService'

/**
 * One slide item per line, as on the lesson page itself. A ";" stays inside its sentence, so a
 * drawing step or a note is never cut in two. Numbered markers on one line ("1. ... 2. ...") still
 * start new items.
 */
export function splitPreviewNotes(value: string): string[] {
  return value.split(/\r?\n/)
    .flatMap((line) => line.split(/(?<!\S)(?=\d+[.)]\s+)/))
    .map((item) => item.trim())
    .filter((item) => item && !/^\d+[.)]$/.test(item))
    .map((item) => item.replace(/^(?:\d+[.)]\s+|[-*\u2022\u2023\u25E6]\s*)/, '').trim())
    .filter(Boolean)
}

const sameWords = (left: string, right: string) => {
  const fold = (value: string) => value.normalize('NFC').toLowerCase().replace(/[\s.,;:!?]+/g, ' ').trim()
  return fold(left) === fold(right)
}

/**
 * A recipe drawing brings its own words for each stage. In a lesson the Teacher's step text is
 * what the slide shows, so the recipe words stay only when they say the same as the lesson steps;
 * otherwise they are dropped and the figure is marked as a reference picture.
 */
export function lessonStepDrawings(drawings: ProgressiveDrawing[], instructions: string[]): ProgressiveDrawing[] {
  const agree = drawings.every((drawing, index) => !drawing.caption || sameWords(drawing.caption, instructions[index] ?? ''))
  if (agree) return drawings
  return drawings.map((drawing) => {
    const withoutCaption = { ...drawing }
    delete withoutCaption.caption
    return withoutCaption
  })
}

type PreviewActivity = {
  activity_ref: string | null
  title: string
  goal: string
  materials: string
  preparation: string
  instructions: string
  safety_notes: string
  observation_notes?: string
  activity_kind_label?: string
}

export type PreviewValues = {
  topic: string
  ageMonths: number
  ageLabel?: string
  title: string
  drawingSubject: string
  objectives: string[]
  actions: string[]
  placements: string[]
  knowledge: string
  activities: PreviewActivity[]
  showDrawingSubject?: boolean
}

export function useTeacherLessonPreview(values: PreviewValues) {
  const [open, setOpen] = useState(false)
  const [drawings, setDrawings] = useState<ProgressiveDrawing[] | null>(null)
  const request = useRef(0)
  const buttonRef = useRef<HTMLButtonElement>(null)
  useEffect(() => () => { request.current += 1 }, [])

  const deck: TeacherSketchDeck = { topic: values.topic.trim(), ageMonths: values.ageMonths, ageLabel: values.ageLabel, slides: [] }
  const addSlide = (slide: Omit<TeacherSketchDeck['slides'][number], 'slideIndex'>) => {
    deck.slides.push({ ...slide, slideIndex: deck.slides.length + 1 })
  }
  const empty = { activityRef: null, bullets: [], steps: [], goal: [], materials: [], preparation: [], instructions: [], safetyNotes: [] }
  const objectives = values.objectives.map((item) => item.trim()).filter(Boolean)
  if (values.topic.trim() || values.title.trim() || objectives.length || (values.showDrawingSubject && values.drawingSubject.trim())) {
    addSlide({ ...empty, kind: 'orientation', title: values.title.trim() || values.topic.trim() || 'Mở đầu', bullets: objectives, ...(values.showDrawingSubject ? { drawingSubject: values.drawingSubject.trim() } : {}) })
  }
  const steps = values.actions.map((action, index) => ({ instruction: action.trim(), placement: (values.placements[index] ?? '').trim() }))
    .filter((step) => step.instruction || step.placement)
    .map((step, index) => ({ ...step, stepIndex: index + 1, ...(drawings ? { drawing: drawings[index] } : {}) }))
  if (steps.length) addSlide({ ...empty, kind: 'drawing_guide', title: 'Các bước vẽ', steps })
  const notes = splitPreviewNotes(values.knowledge)
  if (notes.length) addSlide({ ...empty, kind: 'subject_exploration', title: 'Kiến thức', bullets: notes })
  for (const activity of values.activities) {
    const goal = splitPreviewNotes(activity.goal)
    const materials = splitPreviewNotes(activity.materials)
    const preparation = splitPreviewNotes(activity.preparation)
    const instructions = splitPreviewNotes(activity.instructions)
    const safetyNotes = splitPreviewNotes(activity.safety_notes)
    const observationNotes = splitPreviewNotes(activity.observation_notes ?? '')
    if (activity.title.trim() || goal.length || materials.length || preparation.length || instructions.length || safetyNotes.length || observationNotes.length) {
      addSlide({ ...empty, kind: 'approved_activity', title: activity.title.trim() || 'Hoạt động', activityRef: activity.activity_ref, goal, materials, preparation, instructions, safetyNotes, observationNotes, activityKindLabel: activity.activity_kind_label })
    }
  }

  function openPreview() {
    setOpen(true)
    setDrawings(null)
    const current = ++request.current
    if (values.drawingSubject.trim() && steps.length >= 4 && steps.length <= 8) {
      void aiWorkflowService.previewDrawing(values.drawingSubject.trim(), steps.length).then((response) => {
        if (current !== request.current || !Array.isArray(response.drawings) || response.drawings.length !== steps.length) return
        const parsed = response.drawings.map(parseProgressiveDrawing)
        const first = parsed[0]
        if (first && parsed.every((item) => item && item.sha256 === first.sha256 && item.source === first.source && item.viewbox.every ( (value, index) => value === first.viewbox[index])) && parsed.some((item) => item && item.strokes.length > 0)) {
          setDrawings(lessonStepDrawings(parsed as ProgressiveDrawing[], steps.map((step) => step.instruction)))
        }
      }).catch(() => {})
    }
  }
  function closePreview() {
    request.current += 1
    setOpen(false)
    setDrawings(null)
    buttonRef.current?.focus()
  }
  return { deck, open, openPreview, closePreview, buttonRef }
}
