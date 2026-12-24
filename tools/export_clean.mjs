// Writes the square as plain geometry for Blender/Unreal, using OpenStreetMap and driver reports only.
// Nothing taken from Google or Esri imagery goes in: the condition survey is dropped except entries marked as our own.
// Usage: node export_clean.mjs out.json
import fs from 'fs'; import { City, wayPoints } from '../../js/city.js';
const D = JSON.parse(fs.readFileSync(new URL('../../data/bucuresti.json', import.meta.url))), S = D.survey;
D.survey = { notes: S.notes.filter(n => n.src === 'driver' || n.src === 'osm'), guides: S.guides, fills: S.fills };
for (const w of D.ways) { w.wear = 0.3; w.thr = /^Pia/.test(w.name) ? 1 : 0; } for (const c of D.cross) c.wear = 0.3;
const city = new City(D), Q = []; // Q: marking quads [x, y, heading, length, width, wear, kind]
const quad = (x, y, h, l, w, wear = 0.3, k = 'white') => Q.push([x, y, h, l, w, wear, k]);
const line = (e, off, on, gap, s0, s1, wd, wear) => { for (let s = s0; s < s1 - 0.3; s += on + gap) { const l = Math.min(on, s1 - s), n = Math.max(1, Math.ceil(l / 2)); for (let i = 0; i < n; i++) { const q = e.at(s + l * (i + 0.5) / n, off); quad(q.x, q.y, q.h, l / n + (gap ? 0 : 0.04), wd, wear); } } };
const A = []; const arrow = (kind, x, y, h) => A.push([kind, x, y, h]);
const deg = new Map(); for (const e of city.edges) for (const n of [e.from, e.to]) { if (!deg.has(n)) deg.set(n, new Set()); deg.get(n).add(e.way.id); }
const busy = n => deg.get(n)?.size > 2, guided = id => S.guides.some(g => g.way === id);
for (const e of city.edges) {
  const w = e.way, end = e.sigs.length && !w.thr ? e.sigs[e.sigs.length - 1].s - 0.4 : w.thr ? e.len : e.len - (busy(e.to) ? 6 : 0), s0 = w.thr ? 0 : busy(e.from) ? 5 : 0;
  if (w.surf !== 'sett' && w.c > 0 && end - s0 > 2 && !guided(w.id)) {
    if (!e.one && e.dir > 0) line(e, e.shift, 3, 0, s0, end, 0.13, 0.25);
    const on = w.thr ? 1.6 : 3, gap = w.thr ? 1.7 : 4.2, sol = e.sigs.length && !w.thr ? Math.max(s0, end - 18) : end;
    for (let i = 1; i < e.lanes; i++) { const o = e.laneOff(i) + w.lw / 2; line(e, o, on, gap, s0, sol, 0.14, w.thr ? 0.45 : 0.25); if (sol < end) line(e, o, 3, 0, sol, end, 0.14, 0.25); }
  }
  const across = s => { const a = e.one ? -e.w / 2 + 0.25 : e.shift + 0.1, b = e.w / 2 - 0.2, q = e.at(s, (a + b) / 2); quad(q.x, q.y, q.h, 0.45, b - a, 0.3); };
  for (const g of e.sigs) across(g.s - 0.2);
  for (const y of e.yields) if (y.k === 'stop') across(y.s); else for (let o = -e.w / 2 + 0.6; o < e.w / 2 - 0.4; o += 0.95) { const q = e.at(y.s, o); Q.push([q.x, q.y, q.h, 0.7, 0.6, 0.3, 'tooth']); }
  if (w.turn && !guided(w.id) && e.len > 16 && (e.dir > 0 || !e.one)) { const t = w.turn.split('|'); if (t.length === e.lanes) for (const back of [12, 34, 58]) if (e.len > back + 7) t.forEach((k, j) => { const q = e.at(e.len - back - (e.sigs.length ? 4 : 0), e.laneOff(e.lanes - 1 - j)); arrow(k, q.x, q.y, q.h); }); }
}
for (const f of city.fills()) for (const o of [-0.16, 0.16]) quad(f.x - Math.sin(f.h) * o, f.y + Math.cos(f.h) * o, f.h, 1.04, 0.13, 0.15);
for (const g of S.guides) {
  const es = city.edges.filter(e => e.way.id === g.way), a = es[es.length - 1], b = city.edges.find(e => e.way.id === g.into && e.from === a.to), stop = a.len - 7.8;
  for (const e of es) for (let i = 1; i < e.lanes; i++) line(e, e.laneOff(i) + e.way.lw / 2, 3, 0, e === es[0] ? 5 : 0, e === a ? stop : e.len, 0.15, 0.2);
  for (let i = 0; i < a.lanes; i++) { const z = a.at(stop - 5.5, a.laneOff(i)); arrow('right', z.x, z.y, z.h); }
  const q = a.at(stop + 0.25, 0); quad(q.x, q.y, q.h, 0.5, a.w, 0.2);
  for (const [o0, s, o1] of g.dash) { const p = a.at(stop + 1, o0), z = b.at(s, o1), k = Math.hypot(z.x - p.x, z.y - p.y) * 0.4, X = [p.x, p.x + Math.cos(p.h) * k, z.x - Math.cos(z.h) * k, z.x], Y = [p.y, p.y + Math.sin(p.h) * k, z.y - Math.sin(z.h) * k, z.y], f = (P, t) => (1 - t) ** 3 * P[0] + 3 * t * (1 - t) ** 2 * P[1] + 3 * t * t * (1 - t) * P[2] + t ** 3 * P[3], n = Math.max(3, Math.round(k / 0.4 / 2.1)); for (let i = 0; i < n; i++) { const t = (i + 0.3) / n, u = (i + 0.75) / n, x0 = f(X, t), y0 = f(Y, t), x1 = f(X, u), y1 = f(Y, u); quad((x0 + x1) / 2, (y0 + y1) / 2, Math.atan2(y1 - y0, x1 - x0), Math.hypot(x1 - x0, y1 - y0), 0.16, 0.2); } }
}
for (const c of D.cross) { const n = Math.floor((c.w - 0.4) / 1.0); for (let i = 0; i < n; i++) { const o = (i - (n - 1) / 2); quad(c.x + Math.sin(c.h) * o, c.y - Math.cos(c.h) * o, c.h, 4, 0.5, 0.25); } }
const gx = city.edges.find(e => e.way.id === 241212475), extra = []; for (let s = 0; s < gx.len + 8; s++) { const q = gx.at(Math.min(s, gx.len), -gx.w / 2 - 3.2), k = Math.max(0, s - gx.len); extra.push({ x: q.x + Math.cos(q.h) * k, y: q.y + Math.sin(q.h) * k, h: q.h, w: 6.4 }); }
const ch = city.edges.filter(e => e.way.id === 119238384).pop(), eyes = { inside: ch.at(ch.len - 19, ch.laneOff(2)), middle: ch.at(ch.len - 19, ch.laneOff(1)) };
const N = D.nodes, roads = D.ways.map(w => ({ id: w.id, name: w.name, w: w.w, surf: w.surf, p: wayPoints(w, N) }));
const fix = JSON.parse(fs.readFileSync(new URL('../data/map_fixes.json', import.meta.url)));
const out = { source: 'Map data (c) OpenStreetMap contributors, ODbL 1.0', origin: [44.4466, 26.0975], units: 'metres, x east, y north', roads, eyes, fills: [...city.fills(), ...extra], quads: Q, arrows: A, buildings: [...D.buildings.map(b => ({ id: b.id, p: b.p, h: fix.heights[b.id]?.h ?? b.h, nm: b.nm })), ...fix.add.map(({ id, p, h, nm }) => ({ id, p, h, nm }))], metro: fix.metro, signals: D.sig.map(({ x, y, h, w, one }) => ({ x, y, h, w, one })), yields: D.yield_, trees: D.trees, green: D.green, notes: D.survey.notes };
fs.writeFileSync(process.argv[2], JSON.stringify(out)); console.log('roads', roads.length, 'quads', Q.length, 'arrows', A.length, 'buildings', out.buildings.length, 'google/esri mentions', (JSON.stringify(out).match(/google|esri|_sv_|_gm_|_air/gi) || []).length);
