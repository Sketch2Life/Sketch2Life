const fs = require('node:fs');
const path = require('node:path');

function findWorkspaceEnvPath(startDirectory) {
  let directory = path.resolve(startDirectory);

  while (true) {
    const workspaceMarker = path.join(directory, 'pnpm-workspace.yaml');
    if (fs.existsSync(workspaceMarker)) {
      const envPath = path.join(directory, '.env');
      if (fs.existsSync(envPath)) return envPath;
    }

    const parent = path.dirname(directory);
    if (parent === directory) return null;
    directory = parent;
  }
}

function readRootEnv(startDirectory) {
  const envPath = findWorkspaceEnvPath(startDirectory);
  const workspace = findWorkspaceRoot(startDirectory);
  const base = readEnvFile(envPath);
  const mobile = readEnvFile(path.join(workspace, '.env.mobile'));
  const publicKeys = new Set(['SKETCH2LIFE_MOBILE_API_BASE_URL', 'VITE_FIREBASE_API_KEY', 'VITE_FIREBASE_AUTH_DOMAIN', 'VITE_FIREBASE_PROJECT_ID', 'VITE_FIREBASE_APP_ID', 'SKETCH2LIFE_GOOGLE_WEB_CLIENT_ID', 'SKETCH2LIFE_GOOGLE_ANDROID_CLIENT_ID']);
  return { ...base, ...Object.fromEntries(Object.entries(mobile).filter(([key]) => publicKeys.has(key))) };
}

function readEnvFile(envPath) {
  const values = {};
  if (!envPath || !fs.existsSync(envPath)) return values;
  for (const line of fs.readFileSync(envPath, 'utf8').replace(/^\uFEFF/, '').split(/\r?\n/)) {
    const match = line.match(/^\s*(?:export\s+)?([A-Z0-9_]+)\s*=\s*(.*?)\s*$/);
    if (!match || match[1].startsWith('#')) continue;

    let value = match[2];
    if ((value.startsWith('"') && value.endsWith('"')) || (value.startsWith("'") && value.endsWith("'"))) {
      value = value.slice(1, -1);
    }
    values[match[1]] = value;
  }
  return values;
}

function findWorkspaceRoot(startDirectory) {
  let directory = path.resolve(startDirectory);
  while (!fs.existsSync(path.join(directory, 'pnpm-workspace.yaml'))) {
    const parent = path.dirname(directory);
    if (parent === directory) throw new Error('Không tìm thấy pnpm-workspace.yaml');
    directory = parent;
  }
  return directory;
}

module.exports = { findWorkspaceEnvPath, findWorkspaceRoot, readRootEnv };
