import {describe, expect, it} from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {createRequire} from 'node:module';
import {clientProblems} from '../../scripts/mobile-environment.mjs';

const {readRootEnv} = createRequire(import.meta.url)('../../config/rootEnv.js');
function workspace() {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 's2l-mobile-env-'));
  fs.writeFileSync(path.join(directory, 'pnpm-workspace.yaml'), 'packages: []');
  const app = path.join(directory, 'apps/ui-mobile');
  fs.mkdirSync(app, {recursive: true});
  return {directory, app};
}
const configured = {
  SKETCH2LIFE_MOBILE_API_BASE_URL: 'https://shared.example.test',
  VITE_FIREBASE_API_KEY: 'public-test-key',
  VITE_FIREBASE_AUTH_DOMAIN: 'shared.firebaseapp.com',
  VITE_FIREBASE_PROJECT_ID: 'shared',
  VITE_FIREBASE_APP_ID: 'public-app',
};

describe('mobile-only development configuration', () => {
  it('runs with a public mobile file and no backend env, including UTF-8 BOM and quoted values', () => {
    const {directory, app} = workspace();
    fs.writeFileSync(path.join(directory, '.env.mobile'), '\ufeffSKETCH2LIFE_MOBILE_API_BASE_URL="https://shared.example.test"\nexport VITE_FIREBASE_PROJECT_ID=shared\n');
    expect(readRootEnv(app)).toEqual({SKETCH2LIFE_MOBILE_API_BASE_URL: 'https://shared.example.test', VITE_FIREBASE_PROJECT_ID: 'shared'});
  });
  it('overrides public fields only and ignores unknown mobile settings', () => {
    const {directory, app} = workspace();
    fs.writeFileSync(path.join(directory, '.env'), 'VITE_FIREBASE_PROJECT_ID=base\nSERVER_SETTING=base\n');
    fs.writeFileSync(path.join(directory, '.env.mobile'), 'VITE_FIREBASE_PROJECT_ID=mobile\nSERVER_SETTING=override\nUNKNOWN=ignore\n');
    expect(readRootEnv(app)).toEqual({VITE_FIREBASE_PROJECT_ID: 'mobile', SERVER_SETTING: 'base'});
  });
  it('requires configured Firebase but not Google OAuth or server secrets', () => {
    expect(clientProblems(configured)).toEqual([]);
    expect(clientProblems({...configured, VITE_FIREBASE_API_KEY: 'placeholder'})).toContain('Thiếu VITE_FIREBASE_API_KEY trong .env.mobile hoặc .env gốc.');
  });
  it('rejects remote cleartext APIs and URLs with embedded credentials', () => {
    expect(clientProblems({...configured, SKETCH2LIFE_MOBILE_API_BASE_URL: 'http://shared.example.test'})).toContain('Backend từ xa phải dùng HTTPS.');
    expect(clientProblems({...configured, SKETCH2LIFE_MOBILE_API_BASE_URL: 'https://user:pass@shared.example.test'})).toContain('Địa chỉ backend mobile không hợp lệ.');
    expect(clientProblems({...configured, SKETCH2LIFE_MOBILE_API_BASE_URL: 'http://10.0.2.2:8000'})).toEqual([]);
  });
});
