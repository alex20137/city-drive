// Runs the JavaScript simulation, unmodified, and writes a trace to standard output for parity.cpp to compare with.
// node trace.mjs <lesson> <level> <seed> [driver=auto] [seconds=260]
import fs from 'fs';
const root = new URL('../../../', import.meta.url);
const { City, rng, wrap } = await import(new URL('js/city.js', root)); const { Sim } = await import(new URL('js/sim.js', root)); const { LESSONS } = await import(new URL('js/lessons.js', root));
const [, , id, level, seed, driver = 'auto', seconds = '260'] = process.argv;
const cityName = Object.keys(LESSONS).find(c => LESSONS[c].some(l => l.id === id)), L = LESSONS[cityName].find(l => l.id === id);
const city = new City(JSON.parse(fs.readFileSync(new URL('data/' + cityName + '.json', root))));

const buf = new Float64Array(1), w = new Uint32Array(buf.buffer);
class Hash { h = 0x811c9dc5 | 0; add(x) { buf[0] = x + 0; for (let i = 0; i < 2; i++) { this.h = Math.imul(this.h ^ w[i], 16777619); this.h ^= this.h >>> 13; } return this; } get v() { return this.h >>> 0; } }
const KINDS = ['player', 'car', 'taxi', 'van', 'bus', 'scooter', 'bike', 'tram', 'siren', 'parked'], STATE = { wait: 0, walk: 1, done: 2 };

const digest = new Hash(); // the whole street network, including lane joins, signals and turn restrictions
for (const g of city.data.sig) digest.add(g.x).add(g.y).add(g.ax).add(city.clusters.indexOf(g.c));
for (const list of [city.edges, city.tram]) for (const e of list) {
  digest.add(e.len).add(e.from).add(e.to).add(e.lanes).add(e.w).add(e.shift).add(e.lim).add(e.hd[0]);
  for (const q of e.sigs) digest.add(q.s).add(q.g.i); for (const q of e.yields) digest.add(q.s).add(q.k === 'stop' ? 1 : 0); for (const q of e.cross) digest.add(q.s).add(q.c.i); for (const q of e.stops) digest.add(q.s);
  for (const n of city.next(e)) { digest.add(n.i); if (!e.tram) digest.add(Sim.prototype.laneShift.call(null, e, n)); }
}

const sim = new Sim(city, { start: L.start, dest: L.dest, level: +level, seed: +seed, auto: driver === 'auto' }), P = sim.p;
// Drivers other than "auto": the robot with one bad habit, or somebody pressing things at random. parity.cpp has the same list.
const R = rng(+seed + 1000), hand = { steer: 0, thr: 0, brk: 0 }; let halt = false, flipped = false, n = 0;
const habit = {
  random() { if (n % 30 === 0) { hand.steer = (R() - 0.5) * 0.7; const a = R(); hand.thr = a < 0.65 ? 0.2 + R() * 0.8 : 0; hand.brk = a > 0.85 ? R() : 0; const b = R(); if (b < 0.1) P.ind = -1; else if (b < 0.2) P.ind = 1; else if (b < 0.3) P.ind = 0; P.horn = R() < 0.1; const c = R(); if (c < 0.12 && Math.abs(P.v) < 0.8) P.rev = !P.rev; } P.steer = hand.steer; P.thr = hand.thr; P.brk = hand.brk; },
  red() { if (P.sigAhead && P.sigAhead.s === 'r') { P.brk = 0; P.thr = 0.5; } }, amber() { if (P.sigAhead && P.sigAhead.s !== 'g') { P.brk = 0; P.thr = 0.5; } },
  stop() { if (P.v < 3) { P.brk = 0; P.thr = 0.5; } }, fast() { if (P.v < 16.4) { P.thr = 0.6; P.brk = 0; } }, faster() { if (P.v < 21) { P.thr = 1; P.brk = 0; } }, signal() { P.ind = 0; },
  ped() { P.brk = 0; P.thr = P.v < 8 ? 0.6 : 0; }, follow() { if (sim.lead && sim.lead.gap > 2.5 && P.v < sim.lead.o.v + 1) { P.thr = 0.7; P.brk = 0; } }, horn() { P.horn = sim.t % 6 < 0.4; },
  kerb() { if (sim.t > 5) P.steer = 0.5; }, crash() { P.brk = 0; P.thr = 0.6; }, wrong() { if (!flipped) { P.h = wrap(P.h + Math.PI); flipped = true; } P.steer = 0; P.thr = 0.3; P.brk = 0; },
  dawdle() { if (P.v < 0.4 && P.sigAhead && P.sigAhead.s === 'g' && P.sigAhead.left > 14) { P.brk = 1; P.thr = 0; } },
  block() { const m = city.clusters.find(c => c.mid); if (Math.hypot(P.x - m.x, P.y - m.y) < 20 && !(P.sigAhead && P.sigAhead.f < 16)) halt = true; if (halt) { P.brk = 1; P.thr = 0; } },
};
if (driver !== 'auto' && !habit[driver]) { console.error('unknown driver', driver); process.exit(2); }

const max = Math.round(+seconds * 60), out = Buffer.alloc(max * 48); const t0 = process.hrtime.bigint(); let used = 0;
for (; n < max && !sim.done; n++) {
  if (driver !== 'auto') { if (driver !== 'random') sim.autopilot(1 / 60); habit[driver](); }
  const a = process.hrtime.bigint(); sim.step(1 / 60); used += Number(process.hrtime.bigint() - a);
  const hp = new Hash(), hc = new Hash(), hs = new Hash();
  hp.add(P.x).add(P.y).add(P.h).add(P.v).add(P.wheel).add(P.steer).add(P.thr).add(P.brk).add(P.ind).add(P.s).add(P.lat || 0).add(P.edge.i).add(P.dist).add(P.off).add(P.calm).add(P.sigAhead ? P.sigAhead.f : -1).add(sim.ri).add(sim.aLane ?? 0).add(sim.log.length).add(sim.lead ? sim.lead.gap : -1).add(sim.waitGreen);
  for (const q of P.samples) hp.add(q.x).add(q.y);
  for (const c of sim.cars) hc.add(c.id).add(KINDS.indexOf(c.kind)).add(c.x).add(c.y).add(c.h).add(c.v).add(c.s).add(c.off).add(c.lane).add(c.edge.i).add(c.acc).add(c.ind).add(c.brake).add(c.stopT).add(c.ghost).add(c.wait).add(c.tick).add(c.samples.length).add(c.trail.length).add(c.col).add(c.ag);
  for (const q of sim.peds) hs.add(q.id).add(q.x).add(q.y).add(q.h).add(q.u).add(STATE[q.st]).add(q.w); for (const o of sim.statics) hs.add(o.id).add(o.x).add(o.y).add(o.h); hs.add(sim.parked.length).add(sim.evq.length); for (const o of sim.parked) if (o.open) hs.add(o.id);
  const o = n * 48; out.writeDoubleLE(P.x, o); out.writeDoubleLE(P.y, o + 8); out.writeDoubleLE(P.h, o + 16); out.writeDoubleLE(P.v, o + 24); out.writeUInt32LE(hp.v, o + 32); out.writeUInt32LE(hc.v, o + 36); out.writeUInt32LE(hs.v, o + 40); out.writeUInt16LE(sim.cars.length, o + 44); out.writeUInt16LE(sim.peds.length, o + 46);
}
const log = sim.log.map(e => [e.t, e.k, e.code, e.x, e.y, e.v, e.over ?? 0, e.lim ?? 0, e.d ?? '-', e.note ? city.data.survey.notes.indexOf(e.note) : -1].join(' '));
fs.writeSync(1, `CITYDRIVE-TRACE-1 ${cityName} ${id} ${level} ${seed} ${driver} ${n} ${log.length} ${digest.v} ${sim.done ? 1 : 0} ${max} ${(used / 1000 / Math.max(1, n)).toFixed(2)}\n`);
const all = Buffer.concat([out.subarray(0, n * 48), Buffer.from(log.map(l => l + '\n').join(''))]); let at = 0; while (at < all.length) { try { at += fs.writeSync(1, all, at); } catch (e) { if (e.code !== 'EAGAIN') throw e; } }
