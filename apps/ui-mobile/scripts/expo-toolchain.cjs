// Expo 52 must not load Metro from the sibling React Native application.
const Module = require('node:module');
const path = require('node:path');
const http = require('node:http');
const original = Module._resolveFilename;
const metroPackage = require.resolve('metro/package.json', { paths: [path.join(__dirname, '..')] });
if (require(metroPackage).version !== '0.81.5') throw new Error('Run pnpm install: Expo 52 requires Metro 0.81.5.');
const anchor = new Module(metroPackage);
anchor.filename = metroPackage;
anchor.paths = Module._nodeModulePaths(path.dirname(metroPackage));
Module._resolveFilename = function(request, parent, ...rest) {
  const name = request.split('/')[0];
  let result = original.call(this, request, name === 'metro' || name.startsWith('metro-') ? anchor : parent, ...rest);
  const source = process.env.S2L_ANDROID_SOURCE_ROOT;
  const alias = process.env.S2L_ANDROID_WORKSPACE;
  if (source && alias && typeof result === 'string' && (result === source || result.startsWith(source + path.sep))) result = alias + result.slice(source.length);
  return result;
};
// Expo's diagnostic Windows path header cannot contain Vietnamese Unicode.
const setHeader = http.ServerResponse.prototype.setHeader;
http.ServerResponse.prototype.setHeader = function(name, value) {
  if (name.toLowerCase() === 'x-react-native-project-root' && typeof value === 'string' && /[^\x00-\xff]/.test(value)) value = encodeURI(value);
  return setHeader.call(this, name, value);
};
