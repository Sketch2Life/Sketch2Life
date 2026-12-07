import path from 'node:path';
import {spawn} from 'node:child_process';
import {appRoot, clientEnvironment, clientProblems, expoEnvironment} from './mobile-environment.mjs';

const config = clientEnvironment();
const problems = clientProblems(config);
if (problems.length) { console.error(problems.join('\n')); process.exit(1); }
const args = process.argv.slice(2);
const child = spawn(process.execPath, [path.join(appRoot, 'node_modules/expo/bin/cli'), ...args], {
  cwd: appRoot, env: expoEnvironment(config, args[0] === 'export' ? 'production' : 'development'), stdio: 'inherit',
});
child.on('error', error => { console.error(error.message); process.exitCode = 1; });
child.on('exit', code => { process.exitCode = code ?? 1; });
