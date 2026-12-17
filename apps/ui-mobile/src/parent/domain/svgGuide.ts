type Point = Readonly<{ x: number; y: number }>;

/** Where a child puts the pencil down and which way it goes (FEAT-097). */
export type StrokeStartMarker = Readonly<{ start: Point; arrow: Point; angle: number }>;

/**
 * Reads the absolute M, L, C and Q commands the drawing recipes use. Returns null for a dot (too small to need a
 * direction) and for any path it cannot read.
 */
export function strokeStartMarker(pathData: string, canvasSize: number): StrokeStartMarker | null {
  const tokens = pathData.match(/[MLCQ]|[-+]?(?:\d+(?:\.\d*)?|\.\d+)/g) ?? [];
  if (!tokens.length || tokens.join('') !== pathData.replace(/[\s,]+/g, '')) return null;
  const arity: Record<string, number> = { M: 2, L: 2, C: 6, Q: 4 };
  const points: Point[] = [];
  let index = 0;
  let command = '';
  while (index < tokens.length) {
    if (arity[tokens[index]]) command = tokens[index++];
    const count = arity[command];
    if (!count || index + count > tokens.length) return null;
    const values = tokens.slice(index, index + count).map(Number);
    if (values.some((value) => !Number.isFinite(value))) return null;
    index += count;
    if (command === 'M' || command === 'L') {
      if (command === 'M' && points.length) return null;
      points.push({ x: values[0], y: values[1] });
      command = 'L';
      continue;
    }
    const from = points[points.length - 1];
    if (!from) return null;
    for (let sample = 1; sample <= 16; sample += 1) {
      const t = sample / 16;
      const u = 1 - t;
      const at = (offset: 0 | 1) => {
        const origin = offset === 0 ? from.x : from.y;
        return command === 'C'
          ? u ** 3 * origin + 3 * u * u * t * values[offset] + 3 * u * t * t * values[offset + 2] + t ** 3 * values[offset + 4]
          : u * u * origin + 2 * u * t * values[offset] + t * t * values[offset + 2];
      };
      points.push({ x: at(0), y: at(1) });
    }
  }
  if (points.length < 2) return null;
  const xs = points.map((point) => point.x);
  const ys = points.map((point) => point.y);
  if (Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) < canvasSize * 0.065) return null;

  const lengths = points.slice(1).map((point, i) => Math.hypot(point.x - points[i].x, point.y - points[i].y));
  const total = lengths.reduce((sum, length) => sum + length, 0);
  const target = Math.min(total * 0.45, canvasSize * 0.09);
  let travelled = 0;
  let segment = 0;
  while (segment < lengths.length - 1 && travelled + lengths[segment] < target) {
    travelled += lengths[segment];
    segment += 1;
  }
  const a = points[segment];
  const b = points[segment + 1];
  const ratio = lengths[segment] > 0 ? (target - travelled) / lengths[segment] : 0;
  return {
    start: points[0],
    arrow: { x: a.x + (b.x - a.x) * ratio, y: a.y + (b.y - a.y) * ratio },
    angle: Math.atan2(b.y - a.y, b.x - a.x),
  };
}

/** The start marks of one step. Strokes are numbered only when there are at least two to put in order. */
export function stageStartMarkers(
  paths: ReadonlyArray<Readonly<{ path_id: string; d: string }>>,
  canvasSize: number,
): Array<Readonly<{ pathId: string; marker: StrokeStartMarker; number: number | null }>> {
  const marked = paths.flatMap((path) => {
    const marker = strokeStartMarker(path.d, canvasSize);
    return marker ? [{ pathId: path.path_id, marker }] : [];
  });
  return marked.map((item, index) => ({ ...item, number: marked.length > 1 ? index + 1 : null }));
}

export type SvgPathV1 = Readonly<{
  path_id: string;
  d: string;
  fill: string;
  stroke: string;
  stroke_width: number;
}>;

export type SvgDocumentV1 = Readonly<{
  schema_version: 'SvgDocumentV1';
  view_box: string;
  paths: ReadonlyArray<SvgPathV1>;
}>;

export type SvgReferenceIllustrationPathV1 = Readonly<{
  path_id: string;
  d: string;
  fill: string;
  stroke: string;
  stroke_width: number;
  stroke_linecap: 'butt' | 'round' | 'square';
  stroke_linejoin: 'miter' | 'round' | 'bevel';
  stroke_miterlimit: number;
}>;

export type SvgReferenceIllustrationDocumentV1 = Readonly<{
  schema_version: 'SvgReferenceIllustrationV1';
  view_box: string;
  paths: ReadonlyArray<SvgReferenceIllustrationPathV1>;
}>;

export type SketchStrokeGuideV3 = Readonly<{
  schema_version: 'SketchStrokeGuideV3';
  guide_id: string;
  title_vi: string;
  source_asset_ref: string;
  source_asset_version: number;
  source_sha256: string;
  parts: ReadonlyArray<Readonly<{
    part_id: string;
    label_vi: string;
    path_ids: ReadonlyArray<string>;
    depends_on: ReadonlyArray<string>;
  }>>;
  stages: ReadonlyArray<Readonly<{
    step_index: number;
    instruction_vi: string;
    part_ids: ReadonlyArray<string>;
    new_path_ids: ReadonlyArray<string>;
    animation_order: ReadonlyArray<string>;
  }>>;
}>;

export type SvgTopicStrokeGuideV1 = Readonly<{
  schema_version: 'SvgTopicStrokeGuideV1';
  guide_id: string;
  title_vi: string;
  parts: ReadonlyArray<Readonly<{
    part_id: string;
    label_vi: string;
    path_ids: ReadonlyArray<string>;
    depends_on: ReadonlyArray<string>;
  }>>;
  stages: ReadonlyArray<Readonly<{
    step_index: number;
    instruction_vi: string;
    part_ids: ReadonlyArray<string>;
    new_path_ids: ReadonlyArray<string>;
    animation_order: ReadonlyArray<string>;
  }>>;
}>;

export type ProgressiveStrokeGuideV1 = Pick<SvgTopicStrokeGuideV1, 'guide_id' | 'title_vi' | 'parts' | 'stages'> & Readonly<{
  schema_version: 'SketchStrokeGuideV3' | 'SvgTopicStrokeGuideV1';
}>;

export type SvgTopicStrokeGuideModalDraftV1 = Readonly<{
  contract: 'SvgTopicStrokeGuideDraftV1';
  request_id: string;
  modal_call_id: string;
  topic: string;
  intended_subject?: string | null;
  status: 'DRAFT';
  review_required: true;
  persisted: false;
  model: Readonly<{ id: string; revision: string }>;
  reference_source: SvgReferenceSourceProvenanceV1 | null;
  document: SvgDocumentV1;
  document_sha256: string;
  guide: SvgTopicStrokeGuideV1;
  path_count: number;
  stage_count: number;
  quality_gates_passed: ReadonlyArray<string>;
}>;

export type GuideClipV1 = Readonly<{ clip_id: string; text: string; clauses: ReadonlyArray<string> }>;
export type GuideRegionV1 = Readonly<{ x: number; y: number; w: number; h: number }>;
export type GuidePhotoBoxV1 = Readonly<{ x: number; y: number; w: number; h: number }>;
export type GuidePhotoMarkV1 = GuidePhotoBoxV1 & Readonly<{
  label: string;
  note: string;
  /** The ring colour a teacher chose; absent takes the colour of the part's place in the order. */
  color?: 'orange' | 'blue' | 'green' | 'pink' | 'purple' | 'red' | null;
}>;
export type GuideVideoV1 = Readonly<{
  video_id: string;
  label_vi: string;
  title: string;
  author: string;
  license: string;
  license_url: string;
  source_url: string;
  aspect: number;
  seconds: number;
}>;

export type GuidePhotoV1 = Readonly<{
  photo_id: string; title?: string; author?: string; license?: string; license_url?: string; source_url?: string;
  /** `illustration`: the 2D picture drawn from the recipe; `teacher`: a photo a teacher uploaded; neither carries a credit. */
  origin?: 'illustration' | 'teacher' | 'commons';
  /** Width over height. */
  aspect?: number | null;
  /** Fractions of the photo; the part to zoom into first. */
  focus?: GuidePhotoBoxV1 | null;
  /** Circles drawn on the photo, each with a word and a short explanation. */
  marks?: ReadonlyArray<GuidePhotoMarkV1>;
}>;
/** A video a teacher linked (YouTube or Vimeo), played in a sandboxed player. */
export type GuideEmbedV1 = Readonly<{
  provider: 'youtube' | 'vimeo';
  video_ref: string;
  label_vi: string;
  start: number;
  end: number;
  embed_url: string;
}>;
export type GuideLearningStepV1 = Readonly<{
  step_index: number;
  term_vi: string;
  callout_vi: string;
  /** A rectangle on the 0 to 100 drawing grid. */
  region: GuideRegionV1;
  knowledge: Readonly<{ core_vi: string; more_vi: string; challenge_vi: string; answer_vi?: string; facts_vi?: ReadonlyArray<string> }>;
  voice: Readonly<{ core: GuideClipV1; more: GuideClipV1; challenge?: GuideClipV1 | null; answer?: GuideClipV1 | null }>;
  /** The picture the rings are on: the whole drawing with this step's part circled (an older guide: its single picture). */
  photo?: GuidePhotoV1;
  /** A close-up of this very part with no ring: shown large, the whole drawing small beside it. Older servers do not send it. */
  closeup?: GuidePhotoV1 | null;
  /** Short silent clips of what this part does, shown after the voice has finished. */
  videos?: ReadonlyArray<GuideVideoV1>;
  /** Videos a teacher linked; absent in the built-in guides. */
  embeds?: ReadonlyArray<GuideEmbedV1>;
  /** Each circled part with its own spoken explanation, read one after another. */
  tour?: ReadonlyArray<Readonly<{ label: string; clip: GuideClipV1 }>>;
}>;
/** What each step teaches beside its strokes (FEAT-113). Optional: older servers do not send it. */
export type GuideLearningV1 = Readonly<{
  schema_version: 'sketch2life.guide-learning.v1';
  subject_id: string;
  topic_id: string;
  review_status: 'DRAFT' | 'APPROVED';
  voice_id: string;
  overview: Readonly<{
    what_vi: string; group_vi: string; daily_life_vi: string; safety_vi: string; try_at_home_vi: string;
    intro: GuideClipV1;
  }>;
  steps: ReadonlyArray<GuideLearningStepV1>;
  closing: Readonly<{
    ask_find_vi: string; ask_recall_vi: string; riddle_vi: string; recap_vi: string; say: GuideClipV1;
  }>;
  /** A real photograph of the subject with the credit its licence asks for. */
  photo?: GuidePhotoV1 | null;
}>;

export type SvgTopicStrokeGuideSourceDraftV1 = Readonly<{
  contract: 'SvgTopicStrokeGuideSourceDraftV1';
  request_id: string;
  topic: string;
  intended_subject?: string | null;
  status: 'DRAFT';
  review_required: true;
  persisted: false;
  generation_source: 'CURATED_SOURCE_DERIVATION' | 'QWEN_SOURCE_PATH_DERIVATION';
  model?: Readonly<{ id: string; revision: string }> | null;
  modal_call_id?: string | null;
  derivation: Readonly<{
    engine_id: string;
    engine_revision: string;
    source_guide_uri?: string | null;
    source_guide_sha256?: string | null;
    method: 'MANUAL_HEN_DRAWING_SEQUENCE_V5' | 'REFERENCE_ALIGNED_CHILD_DRAWING_SEQUENCE_V6' | 'EXACT_SOURCE_PATH_SEQUENCE_V7' | 'OPENMOJI_SOURCE_SHAPE_TO_PATH_V1' | 'OPENCLIPART_SOURCE_CONTOUR_TO_DRAW_PATH_V1' | 'QWEN_OPENCLIPART_SOURCE_PATH_SEQUENCE_V1' | 'AUTHORED_SHAPE_RECIPE_V1';
    source_path_count: number;
    path_lineage: ReadonlyArray<Readonly<{
      derived_path_id: string;
      source_path_ids: ReadonlyArray<string>;
      feature_vi: string;
      operation: 'MANUAL_HEN_DRAWING_SEQUENCE_V5' | 'REFERENCE_ALIGNED_CHILD_DRAWING_SEQUENCE_V6' | 'EXACT_SOURCE_PATH_SEQUENCE_V7' | 'OPENMOJI_SOURCE_SHAPE_TO_PATH_V1' | 'OPENCLIPART_SOURCE_CONTOUR_TO_DRAW_PATH_V1' | 'QWEN_OPENCLIPART_SOURCE_PATH_SEQUENCE_V1' | 'AUTHORED_SHAPE_RECIPE_V1';
    }>>;
  }>;
  reference_source: SvgReferenceSourceProvenanceV1;
  reference_illustration: SvgReferenceIllustrationDocumentV1;
  document: SvgDocumentV1;
  document_sha256: string;
  guide: SvgTopicStrokeGuideV1;
  learning?: GuideLearningV1 | null;
  path_count: number;
  stage_count: number;
  quality_gates_passed: ReadonlyArray<string>;
}>;

export type SvgTopicStrokeGuideConstructionDraftV1 = Readonly<{
  contract: 'SvgTopicStrokeGuideConstructionDraftV1';
  request_id: string;
  topic: string;
  intended_subject?: string | null;
  status: 'DRAFT';
  review_required: true;
  persisted: false;
  generation_source: 'QWEN_REFERENCE_CONDITIONED_CONSTRUCTION';
  model: Readonly<{ id: string; revision: string }>;
  modal_call_id: string;
  derivation: Readonly<{
    engine_id: string;
    engine_revision: string;
    method: 'QWEN_REFERENCE_CONDITIONED_CONSTRUCTION_V1';
    source_path_count: number;
    path_lineage: ReadonlyArray<Readonly<{
      derived_path_id: string;
      source_path_ids: ReadonlyArray<string>;
      feature_vi: string;
      role: 'construction' | 'outline' | 'feature';
    }>>;
  }>;
  reference_source: SvgReferenceSourceProvenanceV1;
  reference_illustration: SvgReferenceIllustrationDocumentV1;
  document: SvgDocumentV1;
  document_sha256: string;
  guide: SvgTopicStrokeGuideV1;
  path_count: number;
  stage_count: number;
  quality_gates_passed: ReadonlyArray<string>;
}>;

export type SvgTopicStrokeGuideDraftV1 =
  | SvgTopicStrokeGuideModalDraftV1
  | SvgTopicStrokeGuideSourceDraftV1
  | SvgTopicStrokeGuideConstructionDraftV1;

export type SvgReferenceSourceProvenanceV1 = Readonly<{
  asset_id: string;
  dataset_name: string;
  dataset_revision: string;
  dataset_doi: string | null;
  dataset_uri: string | null;
  source_sha256: string;
  license_id: string;
  license_uri: string;
}>;

export type ParentSvgGuideItemV1 = Readonly<{
  catalog_entry_id: string;
  topic_key: string;
  title_vi: string;
  alt_text_vi: string;
  source_sha256: string;
  guide_sha256: string;
  document: SvgDocumentV1;
  guide: SketchStrokeGuideV3;
}>;

export type ParentSvgGuidePageV1 = Readonly<{
  contract: 'SvgGuideCatalogPageV1';
  items: ReadonlyArray<ParentSvgGuideItemV1>;
}>;

export function orderedVisiblePathIds(guide: ProgressiveStrokeGuideV1, stageIndex: number): string[] {
  return guide.stages.slice(0, stageIndex + 1).flatMap((stage) => stage.animation_order);
}

export function estimateSvgPathLength(pathData: string): number {
  const tokens = pathData.match(/[AaCcHhLlMmQqSsTtVvZz]|[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?/g) ?? [];
  if (!tokens.length || tokens.join('') !== pathData.replace(/[\s,]+/g, '')) return 1;

  let tokenIndex = 0;
  let command = '';
  let x = 0;
  let y = 0;
  let startX = 0;
  let startY = 0;
  let length = 0;
  let cubicControl: Readonly<{ x: number; y: number }> | null = null;
  let quadraticControl: Readonly<{ x: number; y: number }> | null = null;
  let previousCommand = '';

  const distance = (x1: number, y1: number, x2: number, y2: number): number => Math.hypot(x2 - x1, y2 - y1);
  const point = (values: ReadonlyArray<number>, offset: number, relative: boolean) => ({
    x: values[offset] + (relative ? x : 0),
    y: values[offset + 1] + (relative ? y : 0),
  });
  const sampleCurve = (evaluate: (t: number) => Readonly<{ x: number; y: number }>): number => {
    let result = 0;
    let previous = evaluate(0);
    for (let sample = 1; sample <= 16; sample += 1) {
      const next = evaluate(sample / 16);
      result += distance(previous.x, previous.y, next.x, next.y);
      previous = next;
    }
    return result;
  };
  const arcLength = (
    x1: number, y1: number, inputRx: number, inputRy: number,
    rotationDegrees: number, largeArc: number, sweep: number, x2: number, y2: number,
  ): number => {
    let rx = Math.abs(inputRx);
    let ry = Math.abs(inputRy);
    if (rx === 0 || ry === 0 || (x1 === x2 && y1 === y2)) return distance(x1, y1, x2, y2);
    const phi = (rotationDegrees * Math.PI) / 180;
    const cosPhi = Math.cos(phi);
    const sinPhi = Math.sin(phi);
    const halfX = (x1 - x2) / 2;
    const halfY = (y1 - y2) / 2;
    const xPrime = cosPhi * halfX + sinPhi * halfY;
    const yPrime = -sinPhi * halfX + cosPhi * halfY;
    const scale = xPrime ** 2 / rx ** 2 + yPrime ** 2 / ry ** 2;
    if (scale > 1) {
      const multiplier = Math.sqrt(scale);
      rx *= multiplier;
      ry *= multiplier;
    }
    const numerator = Math.max(0, rx ** 2 * ry ** 2 - rx ** 2 * yPrime ** 2 - ry ** 2 * xPrime ** 2);
    const denominator = rx ** 2 * yPrime ** 2 + ry ** 2 * xPrime ** 2;
    const coefficient = denominator === 0
      ? 0
      : (largeArc === sweep ? -1 : 1) * Math.sqrt(numerator / denominator);
    const centerXPrime = coefficient * ((rx * yPrime) / ry);
    const centerYPrime = coefficient * (-(ry * xPrime) / rx);
    const centerX = cosPhi * centerXPrime - sinPhi * centerYPrime + (x1 + x2) / 2;
    const centerY = sinPhi * centerXPrime + cosPhi * centerYPrime + (y1 + y2) / 2;
    const ux = (xPrime - centerXPrime) / rx;
    const uy = (yPrime - centerYPrime) / ry;
    const vx = (-xPrime - centerXPrime) / rx;
    const vy = (-yPrime - centerYPrime) / ry;
    const thetaStart = Math.atan2(uy, ux);
    let thetaDelta = Math.atan2(ux * vy - uy * vx, ux * vx + uy * vy);
    if (!sweep && thetaDelta > 0) thetaDelta -= 2 * Math.PI;
    if (sweep && thetaDelta < 0) thetaDelta += 2 * Math.PI;
    const steps = Math.max(12, Math.ceil(Math.abs(thetaDelta) * 24));
    let result = 0;
    let previous = { x: x1, y: y1 };
    for (let sample = 1; sample <= steps; sample += 1) {
      const theta = thetaStart + (thetaDelta * sample) / steps;
      const ellipseX = rx * Math.cos(theta);
      const ellipseY = ry * Math.sin(theta);
      const next = {
        x: centerX + cosPhi * ellipseX - sinPhi * ellipseY,
        y: centerY + sinPhi * ellipseX + cosPhi * ellipseY,
      };
      result += distance(previous.x, previous.y, next.x, next.y);
      previous = next;
    }
    return result;
  };

  while (tokenIndex < tokens.length) {
    if (/^[A-Za-z]$/.test(tokens[tokenIndex])) command = tokens[tokenIndex++];
    if (!command) return Math.max(length, 1);
    const upper = command.toUpperCase();
    const relative = command !== upper;
    if (upper === 'Z') {
      length += distance(x, y, startX, startY);
      x = startX;
      y = startY;
      command = '';
      previousCommand = 'Z';
      cubicControl = null;
      quadraticControl = null;
      continue;
    }

    const arity: Record<string, number> = { M: 2, L: 2, H: 1, V: 1, C: 6, S: 4, Q: 4, T: 2, A: 7 };
    const count = arity[upper];
    if (!count || tokenIndex + count > tokens.length) return Math.max(length, 1);
    const values: number[] = [];
    for (let offset = 0; offset < count; offset += 1) {
      const value = tokens[tokenIndex + offset];
      if (/^[A-Za-z]$/.test(value)) return Math.max(length, 1);
      values.push(Number(value));
    }
    tokenIndex += count;
    const x0 = x;
    const y0 = y;

    if (upper === 'M' || upper === 'L') {
      const next = point(values, 0, relative);
      if (upper === 'M') {
        x = next.x;
        y = next.y;
        startX = x;
        startY = y;
        command = relative ? 'l' : 'L';
      } else {
        length += distance(x, y, next.x, next.y);
        x = next.x;
        y = next.y;
      }
    } else if (upper === 'H') {
      const nextX = values[0] + (relative ? x : 0);
      length += distance(x, y, nextX, y);
      x = nextX;
    } else if (upper === 'V') {
      const nextY = values[0] + (relative ? y : 0);
      length += distance(x, y, x, nextY);
      y = nextY;
    } else if (upper === 'C') {
      const first = point(values, 0, relative);
      const second = point(values, 2, relative);
      const end = point(values, 4, relative);
      length += sampleCurve((t) => {
        const inverse = 1 - t;
        return {
          x: inverse ** 3 * x0 + 3 * inverse ** 2 * t * first.x + 3 * inverse * t ** 2 * second.x + t ** 3 * end.x,
          y: inverse ** 3 * y0 + 3 * inverse ** 2 * t * first.y + 3 * inverse * t ** 2 * second.y + t ** 3 * end.y,
        };
      });
      x = end.x;
      y = end.y;
      cubicControl = second;
      quadraticControl = null;
    } else if (upper === 'S') {
      const first = previousCommand === 'C' || previousCommand === 'S'
        ? { x: 2 * x0 - (cubicControl?.x ?? x0), y: 2 * y0 - (cubicControl?.y ?? y0) }
        : { x: x0, y: y0 };
      const second = point(values, 0, relative);
      const end = point(values, 2, relative);
      length += sampleCurve((t) => {
        const inverse = 1 - t;
        return {
          x: inverse ** 3 * x0 + 3 * inverse ** 2 * t * first.x + 3 * inverse * t ** 2 * second.x + t ** 3 * end.x,
          y: inverse ** 3 * y0 + 3 * inverse ** 2 * t * first.y + 3 * inverse * t ** 2 * second.y + t ** 3 * end.y,
        };
      });
      x = end.x;
      y = end.y;
      cubicControl = second;
      quadraticControl = null;
    } else if (upper === 'Q') {
      const control = point(values, 0, relative);
      const end = point(values, 2, relative);
      length += sampleCurve((t) => {
        const inverse = 1 - t;
        return {
          x: inverse ** 2 * x0 + 2 * inverse * t * control.x + t ** 2 * end.x,
          y: inverse ** 2 * y0 + 2 * inverse * t * control.y + t ** 2 * end.y,
        };
      });
      x = end.x;
      y = end.y;
      quadraticControl = control;
      cubicControl = null;
    } else if (upper === 'T') {
      const control: Readonly<{ x: number; y: number }> = previousCommand === 'Q' || previousCommand === 'T'
        ? { x: 2 * x0 - (quadraticControl?.x ?? x0), y: 2 * y0 - (quadraticControl?.y ?? y0) }
        : { x: x0, y: y0 };
      const end = point(values, 0, relative);
      length += sampleCurve((t) => {
        const inverse = 1 - t;
        return {
          x: inverse ** 2 * x0 + 2 * inverse * t * control.x + t ** 2 * end.x,
          y: inverse ** 2 * y0 + 2 * inverse * t * control.y + t ** 2 * end.y,
        };
      });
      x = end.x;
      y = end.y;
      quadraticControl = control;
      cubicControl = null;
    } else if (upper === 'A') {
      const end = point(values, 5, relative);
      length += arcLength(x0, y0, values[0], values[1], values[2], values[3], values[4], end.x, end.y);
      x = end.x;
      y = end.y;
      cubicControl = null;
      quadraticControl = null;
    }

    if (upper !== 'C' && upper !== 'S') cubicControl = null;
    if (upper !== 'Q' && upper !== 'T') quadraticControl = null;
    previousCommand = upper;
  }

  return Number.isFinite(length) ? Math.max(length, 1) : 1;
}

/** A drawing guide a teacher or admin shared with parents: a built-in subject with a teacher's words, or a new subject made from a picture. */
export interface SharedGuideItemV1 {
  kind: 'guide' | 'subject';
  id: string;
  subject_id: string;
  name_vi: string;
  step_count: number;
}
