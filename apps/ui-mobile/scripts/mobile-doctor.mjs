import {clientEnvironment, clientProblems, androidEnvironment} from './mobile-environment.mjs';

const config = clientEnvironment();
const problems = clientProblems(config);
const tools = androidEnvironment();
console.log('Sketch2Life Parent — kiểm tra cấu hình');
console.log(`API: ${config.SKETCH2LIFE_MOBILE_API_BASE_URL}`);
console.log(`Firebase: ${problems.length ? 'cần kiểm tra' : 'đã cấu hình (giá trị được ẩn)'}`);
console.log(`JDK 17: ${tools.java ? 'OK' : 'chưa tìm thấy'}`);
console.log(`Android SDK: ${tools.sdk ?? 'chưa tìm thấy'}`);
for (const [name, ready] of Object.entries(tools.tools)) console.log(`${name}: ${ready ? 'OK' : 'thiếu'}`);
if (problems.length) console.error(problems.join('\n'));
if (process.argv.includes('--check-api') && !problems.length) {
  for (const [route, expected] of [['/health', 200], ['/api/auth/v1/me', 401]]) {
    try {
      const result = await fetch(config.SKETCH2LIFE_MOBILE_API_BASE_URL.replace(/\/$/, '') + route, {signal: AbortSignal.timeout(10_000)});
      console.log(`${route}: ${result.status} (${result.status === expected ? 'OK' : 'cần kiểm tra'})`);
      if (result.status !== expected) process.exitCode = 1;
    } catch { console.error(`${route}: không kết nối được`); process.exitCode = 1; }
  }
}
console.log('Máy mới: copy config/mobile.env.example tới .env.mobile ở gốc repo, điền Firebase PUBLIC cùng dự án web.');
console.log('Mở máy ảo, chạy pnpm --dir apps/ui-mobile android:dev. Dùng tài khoản thử nghiệm đúng role.');
if (problems.length || !tools.java || !tools.sdk || Object.values(tools.tools).some(value => !value)) process.exitCode = 1;
