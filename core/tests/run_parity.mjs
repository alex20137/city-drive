// Runs trace.mjs | parity for many lessons in parallel and sums up. Nothing is written to disk.
// node run_parity.mjs <build folder> <node|ship> [--lessons=b1,b2|bucuresti|milano|all] [--levels=1,3,5] [--seeds=11,22] [--drivers=auto]
//   [--seconds=260] [--jobs=8] [--exact] [--max-pos=0.001] [--stats] [--verbose]
// "node" compares the build whose maths matches Node on Apple silicon; "ship" compares the real library.
import { spawn } from 'child_process'; import path from 'path'; import { fileURLToPath } from 'url'; import os from 'os';
import { LESSONS } from '../../../js/lessons.js';
const here = path.dirname(fileURLToPath(import.meta.url)), [, , build, flavour, ...rest] = process.argv, opt = Object.fromEntries(rest.map(a => { const [k, v] = a.replace(/^--/, '').split('='); return [k, v ?? true]; }));
const list = (k, d) => String(opt[k] ?? d).split(','), ids = c => LESSONS[c].map(l => l.id);
const lessons = list('lessons', 'all').flatMap(q => q === 'all' ? [...ids('bucuresti'), ...ids('milano')] : LESSONS[q] ? ids(q) : [q]);
const jobs = []; for (const l of lessons) for (const lv of list('levels', '1,3,5')) for (const sd of list('seeds', '11')) for (const dr of list('drivers', 'auto')) jobs.push([l, lv, sd, dr, String(opt.seconds ?? 260)]);
const run = args => new Promise(done => {
  const a = spawn(process.execPath, [path.join(here, 'trace.mjs'), ...args], { stdio: ['ignore', 'pipe', 'inherit'] });
  const b = spawn(path.join(build, flavour === 'node' ? 'parity_node' : 'parity'), [path.join(here, '../../../data')], { stdio: [a.stdout, 'pipe', 'inherit'] }); a.stdout.destroy?.();
  let text = ''; b.stdout.on('data', d => text += d); b.on('close', code => done(code ? null : Object.fromEntries(text.trim().split(' ').map(p => p.split(/=(.*)/s).slice(0, 2)))));
});
const results = [], t0 = Date.now(); let next = 0, failed = 0;
await Promise.all(Array.from({ length: +(opt.jobs ?? Math.max(2, Math.min(8, os.cpus().length - 4))) }, async () => { while (next < jobs.length) { const j = jobs[next++], r = await run(j); if (!r) { failed++; console.log('FAILED TO RUN', j.join(' ')); continue; } results.push(r); if (opt.verbose) console.log(Object.entries(r).map(e => e.join('=')).join(' ')); } }));
const exact = results.filter(r => r.exact === '1'), worst = results.reduce((a, r) => +r.maxPos > +a.maxPos ? r : a, { maxPos: -1 }), steps = results.reduce((a, r) => a + +r.steps.split('/')[0], 0);
console.log(`${flavour}: ${results.length} runs, ${steps} steps, ${exact.length} bit-identical (state every step and event log), largest gap between learner positions ${(+worst.maxPos).toExponential(2)} m (${worst.lesson} level ${worst.level} seed ${worst.seed} ${worst.driver}), ${((Date.now() - t0) / 1000).toFixed(0)} s`);
if (opt.stats) for (const lv of new Set(results.map(r => r.level))) {
  const sum = {}, R = results.filter(r => r.level === lv); let same = 0, all = 0, t = [0, 0], arrived = [0, 0];
  for (const r of R) { for (const e of r.events.split(',').filter(Boolean)) { const [k, a, b] = e.match(/^(.*):(\d+)\/(\d+)$/).slice(1); const q = sum[k] ??= [0, 0]; q[0] += +a; q[1] += +b; } const f = [r.firstPlayer, r.firstCars, r.firstStreet].map(Number).filter(x => x >= 0); same += f.length ? Math.min(...f) : +r.steps.split('/')[0]; all += +r.steps.split('/')[0]; r.steps.split('/').forEach((x, i) => t[i] += +x / 60); r.done.split('/').forEach((x, i) => arrived[i] += +x); }
  console.log(`level ${lv}: ${R.length} runs, minutes driven js ${(t[0] / 60).toFixed(1)} / c++ ${(t[1] / 60).toFixed(1)}, arrived ${arrived.join('/')}, every bit equal for ${(100 * same / all).toFixed(1)}% of steps`);
  console.log('  events js/c++: ' + Object.entries(sum).sort().map(([k, v]) => `${k} ${v.join('/')}`).join(', '));
}
const bad = failed || (opt.exact && exact.length !== results.length) || (opt['max-pos'] && !(+worst.maxPos <= +opt['max-pos']));
if (opt.exact) for (const r of results) if (r.exact !== '1') console.log('DIFFERS', JSON.stringify(r));
console.log(bad ? 'FAIL' : 'OK'); process.exit(bad ? 1 : 0);
