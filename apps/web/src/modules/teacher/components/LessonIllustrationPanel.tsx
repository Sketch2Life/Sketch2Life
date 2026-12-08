import { useEffect, useId, useRef, useState } from "react";
import { backendMessage, type LessonIllustration } from "../../../shared/api/backendApi";
import { teacherLessonIllustrationApi } from "../../../shared/api/teacherLessonIllustrationApi";
import { getSvgCatalogAsset, listSvgCatalogAssets, type SvgCatalogAssetResponseV1 } from "../../../shared/api/teacherSvgCatalogApi";
import { SvgDrawing, SvgThumbnail } from "../../../shared/components/SvgDrawing";
import { Button } from "../../../shared/ui";
import { lessonPictureProblem, NO_ILLUSTRATION } from "../services/lessonIllustration";
import { findLessonSvg } from "../services/lessonSvgMatch";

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

type SvgState = { key: string; asset: SvgCatalogAssetResponseV1 | null };

/**
 * Illustrations of one lesson (FEAT-114 revision 6): the catalog drawing that fits the topic, and
 * one picture the Teacher uploads. Nothing here calls an AI model.
 */
export function LessonIllustrationPanel({ organizationId, lessonId, subject, topic, illustration, editing, disabled = false, onChange, onLocalPicture }: Props) {
  const current = illustration ?? NO_ILLUSTRATION;
  const pickedId = current.svg_hidden ? null : current.svg_catalog_entry_id;
  const headingId = useId();
  const searchId = useId();
  const fileInput = useRef<HTMLInputElement>(null);

  // The drawing: the Teacher's pick, or the best catalog match for the subject and topic.
  const svgKey = current.svg_hidden ? "hidden" : pickedId ? `pick:${pickedId}` : `match:${subject.trim()}|${topic.trim()}`;
  const [svg, setSvg] = useState<SvgState | null>(null);
  const askedOnce = useRef(false);
  useEffect(() => {
    if (!organizationId || svgKey === "hidden") return undefined;
    const controller = new AbortController();
    const wait = askedOnce.current && editing && !pickedId ? 500 : 0;
    askedOnce.current = true;
    // Typing in the form changes the words; wait for a pause before asking the catalog.
    const timer = window.setTimeout(() => {
      const load = async () => {
        if (pickedId) return getSvgCatalogAsset(organizationId, pickedId, controller.signal);
        const match = await findLessonSvg(organizationId, subject, topic, controller.signal);
        return match ? getSvgCatalogAsset(organizationId, match.catalog_entry_id, controller.signal) : null;
      };
      load()
        .then((asset) => { if (!controller.signal.aborted) setSvg({ key: svgKey, asset: asset?.document ? asset : null }); })
        .catch(() => { if (!controller.signal.aborted) setSvg({ key: svgKey, asset: null }); });
    }, wait);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [organizationId, svgKey, pickedId, editing, subject, topic]);
  const svgAsset = svg?.key === svgKey ? svg.asset : null;
  const svgLoading = svgKey !== "hidden" && svg?.key !== svgKey;

  // Catalog search, opened by "Đổi hình vẽ".
  const [choosing, setChoosing] = useState(false);
  const [searchText, setSearchText] = useState("");
  const [results, setResults] = useState<{ query: string; items: SvgCatalogAssetResponseV1[]; failed: boolean } | null>(null);
  useEffect(() => {
    if (!choosing || !organizationId) return undefined;
    const controller = new AbortController();
    const query = searchText.trim();
    const timer = window.setTimeout(() => {
      listSvgCatalogAssets(organizationId, { query: query || undefined, reviewState: "APPROVED", limit: 12, signal: controller.signal })
        .then((page) => { if (!controller.signal.aborted) setResults({ query, items: page.items, failed: false }); })
        .catch(() => { if (!controller.signal.aborted) setResults({ query, items: [], failed: true }); });
    }, 300);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [choosing, organizationId, searchText]);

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

  if (!editing && !svgAsset && !imageRef) {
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
        {(editing || svgAsset) && (
          <div className="teacher-lesson-illustration-box">
            <h4>Hình vẽ mẫu</h4>
            {svgAsset?.document ? (
              <figure>
                <div className="s2l-svg-detail-preview teacher-lesson-illustration-svg">
                  <SvgDrawing document={svgAsset.document} label={"Hình vẽ mẫu: " + svgAsset.title_vi} />
                </div>
                <figcaption>{svgAsset.title_vi}{!pickedId && <span className="tw-sub"> · gợi ý theo chủ đề</span>}</figcaption>
              </figure>
            ) : (
              <p className="tw-sub">
                {current.svg_hidden ? "Đã bỏ hình vẽ mẫu khỏi giáo án này." : svgLoading ? "Đang tìm hình vẽ mẫu…" : "Chưa có hình vẽ mẫu phù hợp với chủ đề."}
              </p>
            )}
            {editing && (
              <div className="teacher-lesson-illustration-actions">
                <Button type="button" variant="secondary" size="sm" disabled={disabled} aria-expanded={choosing} onClick={() => setChoosing((open) => !open)}>
                  {svgAsset ? "Đổi hình vẽ" : "Chọn hình vẽ"}
                </Button>
                {svgAsset && (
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
                <label htmlFor={searchId}>Tìm trong kho hình vẽ</label>
                <input id={searchId} className="cozy-input" type="search" maxLength={100} value={searchText} placeholder="Ví dụ: con cá" onChange={(event) => setSearchText(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") event.preventDefault(); }} />
                {results?.failed && <p className="tw-sub" role="status">Chưa tải được kho hình vẽ. Hãy thử lại.</p>}
                {results && !results.failed && results.items.length === 0 && <p className="tw-sub" role="status">Không có hình vẽ phù hợp.</p>}
                {results && results.items.length > 0 && (
                  <ul>
                    {results.items.map((asset) => (
                      <li key={asset.catalog_entry_id}>
                        <SvgThumbnail cacheKey={asset.catalog_entry_id} title={asset.title_vi} load={() => getSvgCatalogAsset(organizationId, asset.catalog_entry_id)} />
                        <span>{asset.title_vi}</span>
                        <Button type="button" variant="secondary" size="sm" disabled={disabled} aria-label={"Chọn hình " + asset.title_vi}
                          onClick={() => { setChoosing(false); change({ svg_catalog_entry_id: asset.catalog_entry_id, svg_hidden: false }); }}>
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
