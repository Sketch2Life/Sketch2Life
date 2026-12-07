import fs from 'node:fs';
import path from 'node:path';
import {spawn, spawnSync} from 'node:child_process';
import {appRoot, workspaceRoot, clientEnvironment, clientProblems, androidEnvironment, workspaceAlias, expoEnvironment, run} from './mobile-environment.mjs';

const args = process.argv.slice(2);
const build = args.includes('--build');
const portIndex = args.indexOf('--port');
const port = portIndex < 0 ? 8081 : Number(args[portIndex + 1]);
if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('Cổng Metro không hợp lệ.');
const config = clientEnvironment();
const problems = clientProblems(config);
if (problems.length) throw new Error(problems.join('\n'));
const tools = androidEnvironment();
if (!tools.adb || (build && (!tools.java || Object.values(tools.tools).some(value => !value)))) throw new Error('Chạy mobile:doctor để kiểm tra JDK 17 và Android SDK.');
const devices = spawnSync(tools.adb, ['devices'], {encoding: 'utf8'});
if (devices.status !== 0) throw new Error('Không kết nối được ADB.');
const ready = devices.stdout.split(/\r?\n/).filter(line => /^\S+\s+device\s*$/.test(line)).map(line => line.split(/\s+/)[0]);
const serial = process.env.ANDROID_SERIAL || (ready.length === 1 ? ready[0] : null);
if (!serial || !ready.includes(serial)) throw new Error('Mở một máy ảo/thiết bị Android, hoặc đặt ANDROID_SERIAL nếu có nhiều thiết bị.');
let env = expoEnvironment(config);
if (build) {
  const alias = workspaceAlias();
  const androidRoot = path.join(alias, 'apps/ui-mobile/android');
  env = {...env, JAVA_HOME: path.dirname(path.dirname(tools.java)), ANDROID_HOME: tools.sdk, ANDROID_SDK_ROOT: tools.sdk,
    S2L_ANDROID_SOURCE_ROOT: workspaceRoot, S2L_ANDROID_WORKSPACE: alias};
  // Java writes this option to stdout, which breaks the Android prefab parser.
  if (env.JAVA_TOOL_OPTIONS) {
    env.JAVA_TOOL_OPTIONS = env.JAVA_TOOL_OPTIONS.replace(/(?:^|\s)-Dfile\.encoding=\S+/g, '').trim();
    if (!env.JAVA_TOOL_OPTIONS) delete env.JAVA_TOOL_OPTIONS;
  }
  const local = path.join(androidRoot, 'local.properties');
  const sdkLine = 'sdk.dir=' + tools.sdk.replaceAll('\\', '/');
  let properties = fs.existsSync(local) ? fs.readFileSync(local, 'utf8') : '';
  properties = /^sdk\.dir=.*$/m.test(properties) ? properties.replace(/^sdk\.dir=.*$/m, sdkLine) : properties + '\n' + sdkLine + '\n';
  fs.writeFileSync(local, properties);
  const abi = spawnSync(tools.adb, ['-s', serial, 'shell', 'getprop', 'ro.product.cpu.abi'], {encoding: 'utf8'}).stdout.trim();
  if (!['x86_64', 'x86', 'arm64-v8a', 'armeabi-v7a'].includes(abi)) throw new Error('Không xác định được kiến trúc Android.');
  run(tools.java, ['-classpath', path.join(androidRoot, 'gradle/wrapper/gradle-wrapper.jar'), 'org.gradle.wrapper.GradleWrapperMain',
    ':app:assembleDebug', '--console=plain', `-PreactNativeArchitectures=${abi}`, '-Dfile.encoding=UTF-8',
    '-Dorg.gradle.jvmargs=-Xmx2048m -XX:MaxMetaspaceSize=512m -Dfile.encoding=UTF-8', '--init-script', path.join(alias, 'apps/ui-mobile/scripts/android-workspace.init.gradle')], {cwd: androidRoot, env});
  const installed = spawnSync(tools.adb, ['-s', serial, 'install', '-r', path.join(androidRoot, 'app/build/outputs/apk/debug/app-debug.apk')], {encoding: 'utf8'});
  if (installed.status !== 0) throw new Error('Cài app thất bại. Nếu có APK tester ký bằng khóa khác, cần gỡ bản đó trước (mất dữ liệu cục bộ).\n' + installed.stdout + installed.stderr);
}
// Metro indexes real paths; the ASCII alias is exclusively for native builds.
delete env.S2L_ANDROID_SOURCE_ROOT;
delete env.S2L_ANDROID_WORKSPACE;
run(tools.adb, ['-s', serial, 'reverse', `tcp:${port}`, `tcp:${port}`]);
env = {...env, REACT_NATIVE_PACKAGER_HOSTNAME: '127.0.0.1', EXPO_PACKAGER_PROXY_URL: `http://127.0.0.1:${port}`};
const metro = spawn(process.execPath, [path.join(appRoot, 'node_modules/expo/bin/cli'), 'start', '--dev-client', '--localhost', '--port', String(port)], {cwd: appRoot, env, stdio: 'inherit'});
let exited = false;
metro.on('error', error => { console.error(error.message); exited = true; process.exitCode = 1; });
metro.on('exit', code => { exited = true; process.exitCode = code ?? 1; });
const deadline = Date.now() + 90_000;
let running = false;
while (!exited && Date.now() < deadline) {
  try { const r = await fetch(`http://127.0.0.1:${port}/status`, {signal: AbortSignal.timeout(1000)}); running = r.ok && (await r.text()).includes('packager-status:running'); } catch {}
  if (running) break;
  await new Promise(resolve => setTimeout(resolve, 500));
}
if (!running) { metro.kill(); throw new Error('Metro chưa sẵn sàng; kiểm tra lỗi phía trên.'); }
if (build) run(tools.adb, ['-s', serial, 'shell', 'am', 'force-stop', 'com.sketch2life.parentexpo.dev']);
run(tools.adb, ['-s', serial, 'shell', 'am', 'start', '-a', 'android.intent.action.VIEW', '-d',
  `sketch2life-parent://expo-development-client/?url=${encodeURIComponent(`http://127.0.0.1:${port}`)}`, 'com.sketch2life.parentexpo.dev']);
