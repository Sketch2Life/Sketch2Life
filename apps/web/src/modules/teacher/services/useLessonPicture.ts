import { useEffect, useState } from 'react'
import { teacherLessonIllustrationApi } from '../../../shared/api/teacherLessonIllustrationApi'

/** The lesson picture as the slide preview needs it. A picture that cannot be read is simply absent. */
export type LessonPicture = { status: 'loading' } | { status: 'ready'; url: string }

type Input = {
  organizationId: string
  lessonId: string | null
  /** Upload reference of the lesson's picture; null or undefined when the lesson has none. */
  imageRef: string | null | undefined
  /** The file the Teacher has just chosen for this reference, when the lesson is not saved yet. */
  localFile?: File
  /** Read the picture only while the preview is open. */
  enabled: boolean
}

/**
 * Reads the picture a Teacher uploaded to a lesson (FEAT-116 revision 3, item 12) so that the slide
 * preview can show it. Returns null when there is no picture, when it was removed, or when it
 * cannot be read: the slide then keeps its normal layout.
 */
export function useLessonPicture({ organizationId, lessonId, imageRef, localFile, enabled }: Input): LessonPicture | null {
  const [loaded, setLoaded] = useState<{ ref: string; url: string | null } | null>(null)
  const wanted = enabled && imageRef && lessonId && organizationId ? imageRef : null

  useEffect(() => {
    if (!wanted || !lessonId) return undefined
    const controller = new AbortController()
    let created: string | null = null
    const source: Promise<Blob> = localFile
      ? Promise.resolve(localFile)
      : teacherLessonIllustrationApi.image(organizationId, lessonId, wanted, controller.signal)
    source
      .then((blob) => {
        if (controller.signal.aborted) return
        created = URL.createObjectURL(blob)
        setLoaded({ ref: wanted, url: created })
      })
      .catch(() => { if (!controller.signal.aborted) setLoaded({ ref: wanted, url: null }) })
    return () => { controller.abort(); if (created) URL.revokeObjectURL(created) }
  }, [organizationId, lessonId, wanted, localFile])

  if (!wanted) return null
  if (loaded?.ref !== wanted) return { status: 'loading' }
  return loaded.url ? { status: 'ready', url: loaded.url } : null
}
