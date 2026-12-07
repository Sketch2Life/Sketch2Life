import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';
import {spawnSync} from 'node:child_process';

const require = createRequire(import.meta.url);
const {readRootEnv, findWorkspaceRoot} = require('../config/rootEnv.js');
export const appRoot = fs.realpathSync(path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'));
export const workspaceRoot = findWorkspaceRoot(appRoot);
export const clientKeys = ['SKETCH2LIFE_MOBILE_API_BASE_URL', 'VITE_FIREBASE_API_KEY', 'VITE_FIREBASE_AUTH_DOMAIN', 'VITE_FIREBASE_PROJECT_ID', 'VITE_FIREBASE_APP_ID', 'SKETCH2LIFE_GOOGLE_WEB_CLIENT_ID', 'SKETCH2LIFE_GOOGLE_ANDROID_CLIENT_ID'];

export function clientEnvironment() {
  const values = readRootEnv(appRoot);
  return Object.fromEntries(clientKeys.map(key => [key, values[key] ?? process.env[key] ?? '']));
}

export function clientProblems(config) {
  const problems = [];
  for (const key of clientKeys.slice(0, 5)) {
    if (!config[key]?.trim() || /^(your[-_]|placeholder$|replace[-_]|change-me$|<)/i.test(config[key])) problems.push(`Thiếu ${key} trong .env.mobile hoặc .env gốc.`);
  }
  try {
    const url = new URL(config.SKETCH2LIFE_MOBILE_API_BASE_URL);
    if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password || url.search || url.hash || /(^|\.)example\.(com|org)$/.test(url.hostname)) throw new Error();
    if (url.protocol !== 'https:' && !['localhost', '127.0.0.1', '10.0.2.2'].includes(url.hostname)) problems.push('Backend từ xa phải dùng HTTPS.');
  } catch { problems.push('Địa chỉ backend mobile không hợp lệ.'); }
  return problems;
}

export function expoEnvironment(config, nodeEnv = 'development') {
  return {...process.env, ...config, EXPO_PUBLIC_API_URL: config.SKETCH2LIFE_MOBILE_API_BASE_URL, EXPO_NO_DOTENV: '1', EXPO_NO_METRO_WORKSPACE_ROOT: '1', NODE_ENV: nodeEnv,
    NODE_OPTIONS: [process.env.NODE_OPTIONS ?? '', `--require=${JSON.stringify(path.join(appRoot, 'scripts/expo-toolchain.cjs'))}`].filter(Boolean).join(' ')};
}

const exists = file => Boolean(file && fs.existsSync(file));
export function androidEnvironment() {
  const exe = process.platform === 'win32' ? '.exe' : '';
  const sdk = [process.env.ANDROID_HOME, process.env.ANDROID_SDK_ROOT, path.join(os.homedir(), 'AppData/Local/Android/Sdk'), path.join(os.homedir(), 'Library/Android/sdk'), path.join(os.homedir(), 'Android/Sdk')].find(dir => dir && exists(path.join(dir, 'platform-tools', `adb${exe}`)));
  const homes = [process.env.JAVA_HOME];
  const javaFolder = path.join(os.homedir(), 'AppData/Local/Programs/Java');
  if (exists(javaFolder)) homes.push(...fs.readdirSync(javaFolder).filter(name => name.startsWith('jdk-17')).map(name => path.join(javaFolder, name)));
  const onPath = spawnSync(process.platform === 'win32' ? 'where.exe' : 'which', [`java${exe}`], {encoding: 'utf8'});
  const candidates = homes.filter(Boolean).map(home => path.join(home, 'bin', `java${exe}`));
  if (onPath.status === 0) candidates.push(...onPath.stdout.trim().split(/\r?\n/).filter(Boolean).map(file => fs.realpathSync(file)));
  const java = candidates.find(file => {
    if (!exists(file)) return false;
    const result = spawnSync(file, ['-version'], {encoding: 'utf8'});
    return result.status === 0 && /version "17[.\"]/.test(result.stderr + result.stdout);
  });
  const tools = sdk ? {
    api35: exists(path.join(sdk, 'platforms/android-35/android.jar')),
    buildTools35: exists(path.join(sdk, 'build-tools/35.0.0')),
    ndk: exists(path.join(sdk, 'ndk/26.1.10909125/source.properties')),
    cmake: exists(path.join(sdk, 'cmake/3.22.1/bin', `cmake${exe}`)),
  } : {};
  return {sdk, java, tools, adb: sdk && path.join(sdk, 'platform-tools', `adb${exe}`)};
}

export function workspaceAlias() {
  if (process.platform !== 'win32' || (/^[\x00-\x7f]+$/.test(workspaceRoot) && workspaceRoot.length < 50)) return workspaceRoot;
  const parent = process.env.S2L_ANDROID_ALIAS_ROOT || path.join(path.parse(workspaceRoot).root, 's2l-a');
  if (!/^[\x00-\x7f]+$/.test(parent) || parent.length > 35) throw new Error('S2L_ANDROID_ALIAS_ROOT phải là đường dẫn ngắn, không dấu.');
  try { fs.mkdirSync(parent, {recursive: true}); }
  catch { throw new Error('Đặt S2L_ANDROID_ALIAS_ROOT tới thư mục ngắn, không dấu mà bạn có quyền ghi.'); }
  const alias = path.join(parent, createHash('sha256').update(workspaceRoot).digest('hex').slice(0, 8));
  if (!exists(alias)) fs.symlinkSync(workspaceRoot, alias, 'junction');
  if (fs.realpathSync(alias) !== workspaceRoot) throw new Error('Android workspace alias trỏ tới repo khác.');
  return alias;
}

export function run(command, args, options = {}) {
  const result = spawnSync(command, args, {stdio: 'inherit', ...options});
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(`Lệnh thất bại: ${path.basename(command)} (${result.status})`);
  return result;
}
