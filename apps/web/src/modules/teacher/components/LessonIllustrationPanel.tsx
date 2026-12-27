import { useEffect, useId, useRef, useState } from "react";
import { backendMessage, type LessonIllustration } from "../../../shared/api/backendApi";
import { teacherLessonIllustrationApi } from "../../../shared/api/teacherLessonIllustrationApi";
import { guideApi } from "../../../shared/guides/guideApi";
import { SUBJECT_NAMES, subjectName } from "../../../shared/guides/guideEditorLogic";
import { Button } from "../../../shared/ui";
import { lessonPictureProblem, NO_ILLUSTRATION } from "../services/lessonIllustration";
import { foldVietnamese } from "../services/lessonSvgMatch";

interface Props {
  organizationId: string;
  /** Null while the lesson is not saved yet: a picture needs a saved lesson. */
  lessonId: string | null;
  subject: string;
  topic: string;
  illustration: LessonIllustration | null | undefined;
  editing: boolean;
  disabled?: boolean;
  onChange?: (next: LessonIllustration) => void;
  /** Told the file behind a new upload reference, so the slide preview can show it before the lesson is saved. */
  onLocalPicture?: (assetRef: string, file: File) => void;
}

/** The drawing guide a lesson shows is stored as "guide:<subject>" in the same field the old catalogue id used. */
const GUIDE_PREFIX = "guide:";

/** The guide whose name appears in the words of the lesson; the longest name wins. */
export function guideForWords(...words: string[]): string | null {
  const text = ` ${foldVietnamese(words.join(" "))} `;
  let best: string | null = null;
  let bestLength = 0;
  for (const [id, name] of Object.entries(SUBJECT_NAMES)) {
    const folded = foldVietnamese(name);
    if (folded.length > bestLength && text.includes(` ${folded} `)) { best = id; bestLength = folded.length; }
  }
  return best;
}

export function LessonIllustrationPanel({ organizationId, lessonId, subject, topic, illustration, editing, disabled = false, onChange, onLocalPicture }: Props) {
  const current = illustration ?? NO_ILLUSTRATION;
  const pickedGuide = current.svg_catalog_entry_id?.startsWith(GUIDE_PREFIX) ? current.svg_catalog_entry_id.slice(GUIDE_PREFIX.length) : null;
  const pickedId = pickedGuide && SUBJECT_NAMES[pickedGuide] ? current.svg_catalog_entry_id : null;
  const headingId = useId();
  const searchId = useId();
  const fileInput = useRef<HTMLInputElement>(null);

  // The drawing: the Teacher's pick, or the guide that fits the subject and topic.
  const guideId = current.svg_hidden ? null : pickedGuide && SUBJECT_NAMES[pickedGuide] ? pickedGuide : guideForWords(subject, topic);
  const [guidePicture, setGuidePicture] = useState<{ id: string; url: string | null } | null>(null);
  useEffect(() => {
    if (!guideId || !organizationId) return undefined;
    let cancelled = false;
    let created: string | null = null;
    guideApi.photoUrl(`ill_${guideId}`)
      .then((url) => { created = url; if (cancelled) URL.revokeObjectURL(url); else setGuidePicture({ id: guideId, url }); })
      .catch(() => { if (!cancelled) setGuidePicture({ id: guideId, url: null }); });
    return () => { cancelled = true; if (created) URL.revokeObjectURL(created); };
  }, [organizationId, guideId]);
  const shownGuide = guideId && guidePicture?.id === guideId ? guidePicture : null;
  const svgLoading = Boolean(guideId) && !shownGuide;

  // The choice of drawing, opened by "Đổi hình vẽ".
  const [choosing, setChoosing] = useState(false);
  const [searchText, setSearchText] = useState("");
  const wanted = foldVietnamese(searchText);
  const choices = Object.entries(SUBJECT_NAMES).filter(([, name]) => !wanted || foldVietnamese(name).includes(wanted));

  // The uploaded picture, shown from the file the Teacher chose or read back from the backend.
  const imageRef = current.image_asset_ref;
  const [picture, setPicture] = useState<{ ref: string; url: string | null } | null>(null);
  // "sending": bytes go to the backend; "checking": the backend verifies and scans the file, which
  // can take about half a minute when the scanner has to start.
  const [uploadStage, setUploadStage] = useState<"idle" | "sending" | "checking">("idle");
  const uploading = uploadStage !== "idle";
  const [uploadError, setUploadError] = useState<string | null>(null);
  const localUrls = useRef(new Map<string, string>());
  useEffect(() => {
    const urls = localUrls.current;
    return () => { urls.forEach((url) => URL.revokeObjectURL(url)); urls.clear(); };
  }, []);
  useEffect(() => {
    if (!imageRef || !lessonId || !organizationId) return undefined;
    const local = localUrls.current.get(imageRef);
    if (local) { setPicture({ ref: imageRef, url: local }); return undefined; }
    const controller = new AbortController();
    let created: string | null = null;
    teacherLessonIllustrationApi.image(organizationId, lessonId, imageRef, controller.signal)
      .then((blob) => {
        if (controller.signal.aborted) return;
        created = URL.createObjectURL(blob);
        setPicture({ ref: imageRef, url: created });
      })
      .catch(() => { if (!controller.signal.aborted) setPicture({ ref: imageRef, url: null }); });
    return () => { controller.abort(); if (created) URL.revokeObjectURL(created); };
  }, [organizationId, lessonId, imageRef]);
  const pictureState = imageRef && picture?.ref === imageRef ? picture : null;

  const change = (next: Partial<LessonIllustration>) => onChange?.({ ...current, ...next });

  const upload = async (file: File | undefined) => {
    if (!file || !lessonId) return;
    const problem = lessonPictureProblem(file);
    if (problem) {
      setUploadError(problem);
      if (fileInput.current) fileInput.current.value = "";
      return;
    }
    setUploadStage("sending");
    setUploadError(null);
    try {
      const ref = await teacherLessonIllustrationApi.upload(file, lessonId, undefined, (done, total) => {
        if (done >= total) setUploadStage("checking");
      });
      localUrls.current.set(ref, URL.createObjectURL(file));
      onLocalPicture?.(ref, file);
      change({ image_asset_ref: ref });
    } catch (cause) {
      setUploadError(backendMessage(cause));
    } finally {
      setUploadStage("idle");
      if (fileInput.current) fileInput.current.value = "";
    }
  };

  if (!editing && !guideId && !imageRef) {
    return svgLoading ? null : (
      <section className="teacher-lesson-illustration is-empty" aria-labelledby={headingId}>
        <h3 id={headingId}>Hình minh họa</h3>
        <p className="tw-sub">Chưa có hình minh họa cho giáo án này.</p>
      </section>
    );
  }

  return (
    <section className="teacher-lesson-illustration" aria-labelledby={headingId}>
      <h3 id={headingId}>Hình minh họa</h3>
      <div className="teacher-lesson-illustration-grid">
        {(editing || guideId) && (
          <div className="teacher-lesson-illustration-box">
            <h4>Hình vẽ mẫu</h4>
            {guideId && shownGuide?.url ? (
              <figure>
                <img className="teacher-lesson-illustration-picture" src={shownGuide.url} alt={"Hình vẽ mẫu: " + subjectName(guideId)} />
                <figcaption>{subjectName(guideId)}{!pickedId && <span className="tw-sub"> · gợi ý theo chủ đề</span>}</figcaption>
              </figure>
            ) : (
              <p className="tw-sub">
                {current.svg_hidden ? "Đã bỏ hình vẽ mẫu khỏi giáo án này." : svgLoading ? "Đang tìm hình vẽ mẫu…" : guideId ? "Chưa tải được hình vẽ mẫu." : "Chưa có hình vẽ mẫu phù hợp với chủ đề."}
              </p>
            )}
            {editing && (
              <div className="teacher-lesson-illustration-actions">
                <Button type="button" variant="secondary" size="sm" disabled={disabled} aria-expanded={choosing} onClick={() => setChoosing((open) => !open)}>
                  {guideId ? "Đổi hình vẽ" : "Chọn hình vẽ"}
                </Button>
                {guideId && (
                  <Button type="button" variant="ghost" size="sm" disabled={disabled} onClick={() => { setChoosing(false); change({ svg_catalog_entry_id: null, svg_hidden: true }); }}>
                    Bỏ hình vẽ
                  </Button>
                )}
                {(current.svg_hidden || pickedId) && (
                  <Button type="button" variant="ghost" size="sm" disabled={disabled} onClick={() => { setChoosing(false); change({ svg_catalog_entry_id: null, svg_hidden: false }); }}>
                    Dùng gợi ý theo chủ đề
                  </Button>
                )}
              </div>
            )}
            {editing && choosing && (
              <div className="teacher-lesson-illustration-picker">
                <label htmlFor={searchId}>Tìm hình hướng dẫn vẽ</label>
                <input id={searchId} className="cozy-input" type="search" maxLength={100} value={searchText} placeholder="Ví dụ: con cá" onChange={(event) => setSearchText(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") event.preventDefault(); }} />
                {choices.length === 0 && <p className="tw-sub" role="status">Không có hình vẽ phù hợp.</p>}
                {choices.length > 0 && (
                  <ul>
                    {choices.map(([id, name]) => (
                      <li key={id}>
                        <span>{name}</span>
                        <Button type="button" variant="secondary" size="sm" disabled={disabled} aria-label={"Chọn hình " + name}
                          onClick={() => { setChoosing(false); change({ svg_catalog_entry_id: GUIDE_PREFIX + id, svg_hidden: false }); }}>
                          Chọn
                        </Button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </div>
        )}

        {(editing || imageRef) && (
          <div className="teacher-lesson-illustration-box">
            <h4>Tranh minh họa</h4>
            {imageRef ? (
              pictureState?.url
                ? <img className="teacher-lesson-illustration-picture" src={pictureState.url} alt="Tranh minh họa của giáo án" />
                : <p className="tw-sub" role="status">{pictureState ? "Tranh minh họa chưa thể hiển thị. Hãy tải lại giáo án." : "Đang tải tranh minh họa…"}</p>
            ) : (
              <p className="tw-sub">
                {lessonId ? "Chưa có tranh. Tải lên một ảnh JPEG, PNG hoặc WebP, tối đa 20 MiB." : "Lưu giáo án trước, sau đó bấm Chỉnh sửa để thêm tranh minh họa."}
              </p>
            )}
            {editing && lessonId && (
              <div className="teacher-lesson-illustration-actions">
                <input ref={fileInput} type="file" hidden accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp" aria-label="Chọn tệp tranh minh họa"
                  onChange={(event) => void upload(event.target.files?.[0])} />
                <Button type="button" variant="secondary" size="sm" disabled={disabled || uploading} loading={uploading} onClick={() => fileInput.current?.click()}>
                  {uploadStage === "checking" ? "Đang kiểm tra tệp…" : uploading ? "Đang tải lên…" : imageRef ? "Đổi tranh" : "Tải tranh lên"}
                </Button>
                {imageRef && (
                  <Button type="button" variant="ghost" size="sm" disabled={disabled || uploading} onClick={() => change({ image_asset_ref: null })}>
                    Gỡ tranh
                  </Button>
                )}
              </div>
            )}
            {uploadStage === "checking" && <p className="tw-sub" role="status">Ảnh đã tải lên. Hệ thống đang kiểm tra an toàn tệp, có thể mất khoảng nửa phút.</p>}
            {uploadError && <p className="cozy-form-error" role="alert">{uploadError}</p>}
          </div>
        )}
      </div>
    </section>
  );
}
