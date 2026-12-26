import { readFileSync } from 'node:fs';
import { describe, expect, it, vi } from 'vitest';

vi.mock('../../../src/parent/infrastructure/config', () => ({ parentConfig: { apiBaseUrl: 'https://api.example.test' } }));

import { ParentApi } from '../../../src/parent/infrastructure/http/ParentApi';
import { parseSceneStills } from '../../../src/parent/domain/sceneStills';

const RUN = '11111111-1111-4111-8111-111111111111';
const REVISION = '22222222-2222-4222-8222-222222222222';

const answer = (stills: unknown[], revision = REVISION) => ({
  contract: 'ParentSceneStillsV1',
  request_id: RUN,
  story_revision_id: revision,
  stills,
});
const still = (scene_index: unknown, image_base64: unknown = 'aGVsbG8=', media_type = 'image/jpeg') =>
  ({ scene_index, media_type, image_base64 });

describe('scene pictures of a learning script (FEAT-099)', () => {
  it('turns each picture into something an image can show, by scene', () => {
    expect(parseSceneStills(answer([still(1), still(3, 'd29ybGQ=')]), REVISION)).toEqual({
      1: 'data:image/jpeg;base64,aGVsbG8=',
      3: 'data:image/jpeg;base64,d29ybGQ=',
    });
  });

  it('shows nothing for another revision or anything that is not a picture', () => {
    expect(parseSceneStills(answer([still(1)], RUN), REVISION)).toEqual({});
    expect(parseSceneStills(answer([still(0)]), REVISION)).toEqual({});
    expect(parseSceneStills(answer([still(1, 'not base64!')]), REVISION)).toEqual({});
    expect(parseSceneStills(answer([still(1, 'aGVsbG8=', 'text/html')]), REVISION)).toEqual({});
    expect(parseSceneStills(null, REVISION)).toEqual({});
  });

  it('asks the server for the pictures of exactly this revision', async () => {
    const urls: string[] = [];
    const fetcher = (async (url: string) => {
      urls.push(url);
      return { ok: true, status: 200, headers: new Headers(), json: async () => answer([still(1)]) };
    }) as unknown as typeof fetch;
    const api = new ParentApi({ getIdToken: async () => 'token' } as never, fetcher, 'https://api.example.test');

    await api.getSceneStillsV1(RUN, REVISION);

    expect(urls).toEqual([
      `https://api.example.test/api/parent/v1/ai/story-runs/${RUN}/scene-stills?story_revision_id=${REVISION}`,
    ]);
  });

  it('puts each picture above its sentence on the script the adult confirms', () => {
    const screen = readFileSync(new URL('../../../src/parent/presentation/screens/StoryScreen.tsx', import.meta.url), 'utf8');
    const app = readFileSync(new URL('../../../src/parent/presentation/ParentExpoApp.tsx', import.meta.url), 'utf8');

    expect(screen).toContain('stills[scene.scene_index]');
    expect(app).toContain('application.learning.getSceneStillsV1(');
  });
});
