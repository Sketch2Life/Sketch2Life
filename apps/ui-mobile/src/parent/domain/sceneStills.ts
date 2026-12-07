/** FEAT-099: one picture of each scene of a learning script, by scene number, ready for an image. */
export type SceneStills = Readonly<Record<number, string>>;

const BASE64 = /^[A-Za-z0-9+/]+={0,2}$/;

/** Validates untrusted API data; anything doubtful is simply not shown. */
export function parseSceneStills(value: unknown, revisionId: string): SceneStills {
  if (!isRecord(value) || value.contract !== 'ParentSceneStillsV1' || value.story_revision_id !== revisionId) return {};
  if (!Array.isArray(value.stills)) return {};
  const found: Record<number, string> = {};
  for (const item of value.stills) {
    if (!isRecord(item) || item.media_type !== 'image/jpeg') continue;
    const { scene_index: scene, image_base64: data } = item;
    if (typeof scene !== 'number' || !Number.isInteger(scene) || scene < 1) continue;
    if (typeof data !== 'string' || !BASE64.test(data)) continue;
    found[scene] = `data:image/jpeg;base64,${data}`;
  }
  return found;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
