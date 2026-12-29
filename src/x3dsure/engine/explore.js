// Try everything a visitor can do, in one fixed order of play, and then play it again with one thing changed:
// another order of wires, of clocks, another frame time, or one control left alone.

const NOW = Symbol("now");
function pointable(world, n) {
  // A pointing sensor senses the shapes below its parent, unless a sensor nearer to the shape takes them.
  const parent = n.up[0], blocked = new Set(); if (!parent) return true;
  const has = k => { if (!k || !k.spec || blocked.has(k)) return false; if (k.type === "Shape") return true;
    const kids = k.type === "Switch" ? [world.kids(k)[k.v.whichChoice]] : world.kids(k); if (k !== parent && kids.some(c => c && POINTING.has(c.type) && c.v.enabled)) return false; return kids.some(has); };
  return has(parent);
}
function gestures(world, words) {
  const list = [], add = (name, node, steps, extra = {}) => list.push({ name, node, steps, ...extra });
  const at = world.eye;
  for (const n of world.nodes) {
    const T = n.type, can = w => w.nodes[n.id].v.enabled !== false, send = (f, v) => w => { const m = w.nodes[n.id]; if (m.v.enabled !== false) { w.begin(); w.emit(m, f, v === NOW ? w.now : v); w.drain(); w.settleClocks(); } };
    const touch = f => (w => { if (pointable(w, w.nodes[n.id])) f(w); });
    if (T === "TouchSensor") {
      const over = [0, touch(send("isOver", true))], out = [0.4, touch(send("isOver", false))], hit = [0, touch(send("hitPoint", new SFVec3f(0, 0, 0)))];
      add(`click ${n.name}`, n.id, [over, hit, [0.1, touch(send("isActive", true))], [0.3, touch(send("touchTime", NOW))], [0.3, touch(send("isActive", false))], out], { can });
      add(`pass over ${n.name}`, n.id, [over, out], { can, hover: true });
    }
    if (T === "PlaneSensor" || T === "SphereSensor" || T === "CylinderSensor") {
      const spot = k => { const v = n.v, lim = (x, a, b) => a <= b ? Math.max(a, Math.min(b, x)) : x;
        if (T === "PlaneSensor") return ["translation", new SFVec3f(lim(k, v.minPosition.x, v.maxPosition.x), lim(k / 2, v.minPosition.y, v.maxPosition.y), 0)];
        if (T === "CylinderSensor") return ["rotation", new SFRotation(0, 1, 0, lim(k, v.minAngle, v.maxAngle))]; return ["rotation", new SFRotation(0.6, 0.8, 0, k)]; };
      add(`drag ${n.name}`, n.id, [[0, touch(send("isOver", true))], [0.1, touch(send("isActive", true))], ...[0.3, 0.9, 1.6].map((k, i) => [0.2 + i / 10, touch(send(...spot(k)))]), [0.6, touch(send("isActive", false))], [0.7, touch(send("isOver", false))]], { can });
    }
    if (T === "KeySensor") {
      const keys = [...words.letters].slice(0, 8);
      for (const [name, code] of [["up", 17], ["down", 18], ["left", 19], ["right", 20]]) add(`hold key ${name} at ${n.name}`, n.id, [[0, send("isActive", true)], [0, send("actionKeyPress", code)], [0.6, send("actionKeyRelease", code)], [0.6, send("isActive", false)]], { can, family: `the arrow keys at ${n.name}` });
      for (const k of keys) add(`press key ${k} at ${n.name}`, n.id, [[0, send("isActive", true)], [0, send("keyPress", k)], [0.2, send("keyRelease", k)], [0.2, send("isActive", false)]], { can, family: `the letter keys at ${n.name}` });
    }
    if (T === "StringSensor") for (const w of [...words.texts].slice(0, 5).concat("zz", "yyy")) {
      const steps = [[0, send("isActive", true)]]; for (let i = 1; i <= w.length && i < 8; i++) steps.push([i / 10, send("enteredText", w.slice(0, i))]);
      add(`type "${w}" at ${n.name}`, n.id, [...steps, [0.8, send("finalText", w)], [0.8, send("isActive", false)]], { can, family: `typing at ${n.name}` });
    }
    if (T === "ProximitySensor" && n.v.size.x > 0 && n.v.size.y > 0 && n.v.size.z > 0) { const c = world.place(n, n.v.center);
      add(`walk into ${n.name}`, n.id, [[0, w => { w.eye = c; }]], { walk: true, can: () => true }); add(`walk out of ${n.name}`, n.id, [[0, w => { w.eye = c.add(new SFVec3f(n.v.size.x + 5, n.v.size.y + 5, n.v.size.z + 5)); }]], { walk: true, can: () => true }); }
    if (T === "ProximitySensor" && !(n.v.size.x > 0 && n.v.size.y > 0 && n.v.size.z > 0)) add(`walk into ${n.name}`, n.id, [[0, () => {}]], { walk: true, can: () => true });
    if (T === "LOD" && n.v.range.length) { const c = world.place(n, n.v.center), r = [...n.v.range].sort((a, b) => a - b), spots = [r[0] / 2, ...r.slice(1).map((x, i) => (x + r[i]) / 2), r[r.length - 1] * 1.5];
      spots.forEach(d => add(`stand ${d.toFixed(1)} m from ${n.name}`, n.id, [[0, w => { w.eye = c.add(new SFVec3f(0, 0, d)); }]], { walk: true, can: () => true, family: `distance to ${n.name}` })); }
    if (/^(VisibilitySensor|CollisionSensor|TransformSensor|LoadSensor|LinePickSensor|PointPickSensor|PrimitivePickSensor|VolumePickSensor|Collision)$/.test(T)) add(`${n.name} fires`, n.id, [[0, send("isActive", true)], [0.5, send("isActive", false)]], { can: () => true, outside: true });
    if (T === "RigidBody" && !n.v.fixed) add(`${n.name} moves`, n.id, [0, 1, 2].map(i => [i / 10, w => { const m = w.nodes[n.id], p = m.v.position; w.begin(); w.emit(m, "position", new SFVec3f(p.x, p.y - 0.3, p.z)); w.drain(); }]), { can: () => true, outside: true });
  }
  return list;
}

function play(flat, table, plan, how, step, budget) {
  // plan: [{ steps, wait }]. Returns the state after each entry and what was noticed on the way.
  const w = new World(flat, table, how); w.load(); const after = [], trace = [], used = [], deadline = budget.until;
  const run = seconds => { const n = Math.max(1, Math.round(seconds / step)); for (let i = 0; i < n; i++) { w.frame(step); if ((i & 31) === 0 && Date.now() > deadline) { budget.cut = true; return; } } };
  for (const p of plan) {
    const from = w.moves.length, clock = w.now; let t = 0;
    if (p.go) for (const [when, act] of p.go.steps) { if (when > t) { run(when - t); t = when; } w.instant++; act(w); w.look(); }
    let spent = 0; w.idle = !p.go;
    if (p.wait === undefined) { const cap = p.cap; do { run(0.2); spent += 0.2; } while (w.busy && spent < cap && !budget.cut); run(0.2); spent += 0.2; used.push(spent); } else { run(p.wait); used.push(p.wait); }
    after.push(w.state()); trace.push(tally(w, from)); p.moves = [from, w.moves.length, clock];
    if (budget.cut) break;
  }
  return { w, after, trace, used };
}
// What moved on the way, for motions that end where they began.
function tally(w, from) { let s = w.live.size; for (let i = from; i < w.moves.length; i++) { const m = w.moves[i]; const t = typeof m.value === "object" ? m.value.join() : String(m.value); for (let k = 0; k < t.length; k++) s = (s * 31 + t.charCodeAt(k)) % 1000000007; } return s; }
function dice(seed) { let s = seed; return n => { s = (s * 1103515245 + 12345) % 2147483648; return Math.floor(s / 2147483648 * n); }; }
const parsed = s => { try { return JSON.parse(s); } catch { return s; } };
function alike(a, b, slack) {
  const keys = new Set([...Object.keys(a), ...Object.keys(b)]), out = [];
  for (const k of keys) { if (a[k] === b[k]) continue; const p = parsed(a[k] ?? "null"), q = parsed(b[k] ?? "null");
    if (slack && a[k] !== undefined && b[k] !== undefined) { const x = [p].flat(9), y = [q].flat(9); if (x.length === y.length && x.every((v, i) => typeof v === "number" && typeof y[i] === "number" ? Math.abs(v - y[i]) <= slack * Math.max(1, Math.abs(v)) : v === y[i])) continue; }
    out.push(k); }
  return out;
}
const label = (w, k) => { const l = w.live.get(k); return l ? `${l.node}.${l.field}` : k; };

function explore(flat, table, words, limits) {
  const budget = { until: Date.now() + limits.seconds * 1000, cut: false }, first = new World(flat, table, {}); first.load();
  const acts = gestures(first, words), roll = dice(7), longest = Math.max(1, ...first.clocks.filter(c => !c.v.loop).map(c => c.v.cycleInterval)), circle = Math.max(1, ...first.clocks.filter(c => c.v.loop).map(c => c.v.cycleInterval));
  const cap = Math.min(limits.wait, longest * 2.2 + 3), idle = Math.min(limits.wait, Math.max(5, circle * 1.3)), step = 0.1, report = { gestures: acts.map(a => a.name), quiet: [], order: [], pace: [], dead: [], tired: [], hover: [], runs: 0 };
  const order = [null]; const real = acts.filter(a => !a.hover);
  for (const a of real) order.push(a); for (const a of real) order.push(a, a);
  const extra = Math.min(limits.random, 12 + 8 * real.length); for (let i = 0; i < extra && real.length; i++) order.push(real[roll(real.length)]);
  const calm = 1 + 3 * real.length, plan = order.map((go, i) => ({ go, cap, wait: !go ? idle : i > calm && i % 4 === 0 ? 0.3 : undefined }));
  const main = play(flat, table, plan, {}, step, budget); report.runs++;
  const w = main.w, done = main.after.length;
  Object.assign(report, { throws: w.throws, odd: w.odd, notModelled: [...w.notModelled], tooMany: w.tooMany, cut: budget.cut, events: w.events });
  report.deafClocks = [...w.deafClocks.values()];
  report.contests = [...w.contests.values()].map(c => ({ node: c.node, field: c.field, sources: [...c.sources], times: c.instants.size }));
  report.comebacks = [...w.comebacks].map(([wire, times]) => ({ wire, times }));
  report.wires = flat.routes.length; report.unusedWires = flat.routes.filter((r, i) => !w.usedWires.has(i)).map(r => ({ text: r.text, from: flat.nodes[r.from].type, name: flat.nodes[r.from].name }));
  report.frozen = [...w.live.values()].filter(l => !l.changed && l.wired && !l.still && !/^RigidBody/.test((w.nodes.find(n => n.name === l.node) || {}).type) && !flat.routes.some(r => flat.nodes[r.to].name === l.node && bare(r.into) === l.field && /^(Touch|Proximity|GeoTouch|GeoProximity|Transform|Visibility)Sensor$/.test(flat.nodes[r.from].type)) && l.field !== "bind" && l.field !== "whichChoice").map(l => ({ node: l.node, field: l.field, value: l.first }));
  report.neverShown = w.nodes.filter(n => n.type === "Switch" && w.shown.get(n.id) && w.shown.get(n.id).size > 1).map(n => ({ node: n.name, missing: w.kids(n).map((_, i) => i).filter(i => !w.shown.get(n.id).has(i)), of: w.kids(n).length })).filter(x => x.missing.length);
  const target = r => flat.nodes[r.to], bindWires = flat.routes.filter(r => bare(r.into) === "bind" && BINDABLE.has(target(r).type));
  report.neverBound = [...new Set(bindWires.map(r => r.to))].filter(i => !w.wasBound.has(i)).map(i => flat.nodes[i].name);
  report.oneValue = [...w.told.values()].filter(t => t.times >= limits.sameValue && t.values.size === 1 && (t.bool || [...t.values][0] !== t.first)).map(t => ({ node: t.node, field: t.field, value: [...t.values][0], times: t.times, sources: [...t.sources] }));
  report.loadedClocks = w.clocks.filter(c => c.fromLoad && c.v.loop).map(c => c.name);
  report.jumps = jumps(w, plan.slice(0, calm + 1));
  if (budget.cut || !done) return report;
  // From here on every run repeats the same play: same gestures, same waits.
  const fixed = plan.slice(0, done).map((p, i) => ({ go: p.go, wait: main.used[i] }));
  const compare = (how, dt, slack, list, by) => { const other = play(flat, table, fixed, how, dt, budget); report.runs++; if (budget.cut) return;
    for (let i = 0; i < done; i++) { const d = alike(main.after[i], other.after[i], slack); if (d.length) { list.push({ by, after: fixed[i].go ? fixed[i].go.name : "loading", step: i, fields: d.slice(0, 4).map(k => ({ what: label(w, k), one: String(main.after[i][k]).slice(0, 60), other: String(other.after[i][k]).slice(0, 60) })) }); return; } } };
  compare({ wires: "last" }, step, 0, report.order, "ROUTEs are taken in the opposite order");
  const numbers = (r, i, k) => [parsed(r.after[i]?.[k] ?? "null")].flat(9).map(Number);
  const apart = (a, b, i, k) => { const p = numbers(a, i, k), q = numbers(b, i, k); return p.length === q.length ? Math.hypot(...p.map((v, j) => v - q[j])) : NaN; };
  const shrinks = (i, a, b, c, d) => budget.cut || !alike(a.after[i], b.after[i], limits.paceSlack).some(k => !(apart(c, d, i, k) < 0.6 * apart(a, b, i, k)));
  const again = (i, how, dt) => { report.runs++; return play(flat, table, fixed.slice(0, i + 1), how, dt, budget); };
  const before = report.order.length; compare({ clocks: "last" }, step, 0, report.order, "clocks are taken in the opposite order");
  if (report.order.length > before) { // A difference that shrinks with the step is only a start that comes one frame later.
    const i = report.order[before].step; if (shrinks(i, again(i, {}, step), again(i, { clocks: "last" }, step), again(i, {}, step / 4), again(i, { clocks: "last" }, step / 4))) report.order.length = before;
  }
  compare({ walk: "deep" }, step, 0, report.order, "each chain of events is followed to its end before the next");
  compare({}, step / 2, limits.paceSlack, report.pace, "twice as many frames a second");
  if (report.pace.length) {
    const i = report.pace[0].step, followers = w.nodes.some(n => /(Chaser|Damper)$/.test(n.type)); // a follower is only approximated between frames
    if (followers || shrinks(i, main, again(i, {}, step / 2), again(i, {}, step / 4), again(i, {}, step / 8))) report.pace = [];
  }
  // Leave one control alone. If nothing ever differs, the control does nothing.
  const groups = new Map(); for (const a of real) { const g = a.family || a.name; if (!groups.has(g)) groups.set(g, new Set()); groups.get(g).add(a); }
  if (groups.size <= limits.controls) for (const [g, set] of groups) {
    if (budget.cut) break;
    const uses = fixed.map((p, i) => set.has(p.go) ? i : -1).filter(i => i >= 0), without = which => play(flat, table, fixed.map((p, i) => which.has(i) ? { go: { steps: p.go.steps.map(([t]) => [t, () => {}]) }, wait: p.wait } : p), {}, step, budget);
    const effect = other => other.after.findIndex((s, i) => main.trace[i] !== other.trace[i] || alike(main.after[i], s, 0).length); report.runs++;
    const none = without(new Set(uses)); if (budget.cut) break;
    const any = [...set][0]; if (effect(none) < 0) { report.dead.push({ control: g, tries: uses.length, outside: !!any.outside, walk: !!any.walk, node: w.nodes[any.node].name }); continue; }
    const late = uses.slice(-Math.max(5, Math.ceil(uses.length / 2))); if (uses.length < 8 || any.outside || any.walk) continue;
    if (!late.some(i => any.can(w))) continue;
    const lateRun = without(new Set(late)); report.runs++; if (!budget.cut && effect(lateRun) < 0) report.tired.push({ control: g, worked: uses.length - late.length, silent: late.length });
  }
  // One control that reaches its limit is normal. A scene in which every control has gone silent is not.
  const working = [...groups.keys()].filter(g => !report.dead.some(d => d.control === g) && ![...groups.get(g)].some(a => a.outside || a.walk));
  if (report.tired.length < working.length) report.tired = [];
  for (const a of acts.filter(a => a.hover).slice(0, limits.controls)) { if (budget.cut) break;
    const once = { go: a, wait: cap }, p = [{ go: null, wait: 0.5 }, once, once], q = [p[0], once, { go: { steps: a.steps.map(([t]) => [t, () => {}]) }, wait: cap }], x = play(flat, table, p, {}, step, budget), y = play(flat, table, q, {}, step, budget); report.runs += 2; if (budget.cut) break;
    const d = alike(x.after[2], y.after[2], 0); if (d.length) report.hover.push({ control: a.name, fields: d.slice(0, 3).map(k => label(x.w, k) || k) }); }
  report.cut = budget.cut; return report;
}

function jumps(w, plan) {
  // A motion that jumps away first and then comes to where the thing already stood was written backwards.
  const out = [], seen = new Set(), begun = new Set();
  for (const p of plan) { if (!p.moves) continue;
    const by = new Map(); for (let i = p.moves[0]; i < p.moves[1]; i++) { const m = w.moves[i]; if (!by.has(m.key)) by.set(m.key, []); by.get(m.key).push(m); }
    for (const [key, all] of by) { const list = all.filter(m => /Interpolator/.test(m.by)); if (!list.length) continue; const first = !begun.has(key + list[0].from); for (const m of list) begun.add(key + m.from);
      if (!p.go || list.length < 5 || !first) continue; // a motion that is simply played again starts over
      const head = list[0], run = list.filter(m => m.from === head.from), helped = all.some(m => m.instant === head.instant && m.from !== head.from);
      const far = (a, b) => { a = [a].flat(); b = [b].flat(); if (a.length === 4) { const q = SFRotation.from(a).inverse().multiply(SFRotation.from(b)); let t = Math.abs(q.angle) % (2 * Math.PI); return Math.min(t, 2 * Math.PI - t); } return Math.hypot(...a.map((x, i) => x - b[i])); };
      const way = w.nodes.find(n => n.name === head.from), ends = way.v.keyValue, atEnd = [ends[0], ends[ends.length - 1]].some(e => far(plain(e), head.value) < 1e-3);
      const steps = run.slice(1).map((m, i) => far(run[i].value, m.value)), reach = Math.max(...run.map(m => far(run[0].value, m.value))), leap = far(head.was, head.value), back = far(run[run.length - 1].value, head.was);
      if (atEnd && !helped && reach > 1e-3 && back < 0.1 * reach && leap > 3 * Math.max(...steps)) { seen.add(key + head.from); out.push({ node: head.node, field: head.field, by: head.from, from: head.was, to: head.value, after: p.go.name }); } } }
  return out;
}
