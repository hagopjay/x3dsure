// A small X3D event engine. It exists to ask "what if": the same scene can be run with its wires taken
// in another order, its clocks taken in another order, or other frame times. It draws nothing.
const QUIET = new Set(["Script", "TimeSensor", "BooleanFilter", "BooleanToggle", "BooleanTrigger", "IntegerTrigger", "TimeTrigger", "BooleanSequencer", "IntegerSequencer"]);
const isMotion = t => /(Interpolator|Interpolator2D|Chaser|Damper|InEaseOut)$/.test(t);
const isSensor = t => /Sensor$/.test(t) && t !== "TimeSensor";
const POINTING = new Set(["TouchSensor", "PlaneSensor", "SphereSensor", "CylinderSensor"]);
const BINDABLE = new Set(["Viewpoint", "OrthoViewpoint", "NavigationInfo", "Background", "TextureBackground", "Fog"]);
const EVENT_ONLY = new Set([...QUIET]);
const INTERPOLATES = /^(Scalar|Position|Position2D|PositionInterpolator2D|Orientation|Color|Normal|Coordinate|CoordinateInterpolator2D)(Interpolator)?(2D)?$/;
const bare = f => f.replace(/^set_/, "").replace(/_changed$/, "");
class NotModelled extends Error {}

class World {
  constructor(flat, table, how = {}) {
    this.how = { wires: "first", clocks: "first", walk: "wide", ...how };
    this.table = table; this.now = 1.8e9; this.instant = 0; this.cascade = 0; this.queue = [];
    this.throws = []; this.odd = []; this.contests = new Map(); this.comebacks = new Map(); this.deafClocks = new Map(); this.events = 0;
    this.notModelled = new Set(); this.live = new Map(); this.moves = []; this.tooMany = false; this.bound = {}; this.shown = new Map(); this.usedWires = new Set(); this.wasBound = new Set(); this.told = new Map();
    this.nodes = flat.nodes.map(r => this.build(r));
    flat.nodes.forEach((r, i) => this.fill(this.nodes[i], r));
    this.roots = flat.roots.map(i => this.nodes[i]);
    this.wires = new Map();
    flat.routes.forEach((r, i) => {
      const key = r.from + "." + this.nameOn(this.nodes[r.from], r.out);
      if (!this.wires.has(key)) this.wires.set(key, []);
      this.wires.get(key).push({ ...r, id: i, last: -1 });
    });
    if (this.how.wires === "last") for (const w of this.wires.values()) w.reverse();
    this.clocks = this.nodes.filter(n => n.type === "TimeSensor");
    if (this.how.clocks === "last") this.clocks.reverse();
    this.followers = this.nodes.filter(n => /(Chaser|Damper)$/.test(n.type));
    this.markDrawn(); this.scripts = this.nodes.filter(n => n.script);
    this.eye = new SFVec3f(0, 0, 10);
  }

  // building ----------------------------------------------------------------------------------------
  build(r) {
    const spec = this.table[r.type].fields, n = { id: r.id, type: r.type, name: r.name, spec: {}, v: {}, up: [], proxy: null };
    for (const [f, [kind, access, rest]] of Object.entries(spec)) n.spec[bare(f)] = { kind, access, field: f, rest };
    if (r.script) for (const [f, d] of Object.entries(r.script.fields)) n.spec[f] = { kind: d.type, access: { inputOnly: "in", outputOnly: "out", inputOutput: "inout", initializeOnly: "init" }[d.access], field: f, own: true, raw: d.value };
    return n;
  }
  fill(n, r) {
    for (const [f, s] of Object.entries(n.spec)) {
      const raw = s.own ? s.raw : r.fields[s.field];
      n.v[f] = s.own || raw !== undefined && raw !== null ? wrap(s.kind, raw) : readDefault(s.kind, s.rest);
    }
    for (const [f, ids] of Object.entries(r.kids)) {
      const kids = ids.map(i => this.nodes[i]), s = n.spec[this.nameOn(n, f)];
      for (const k of kids) if (!r.script) k.up.push(n);
      if (s && s.kind === "SFNode") n.v[this.nameOn(n, f)] = kids[0] ?? null; else n.v[this.nameOn(n, f)] = kids;
    }
    if (r.script) n.script = { code: r.script.code };
    if (/Interpolator|Sequencer|InEaseOut/.test(n.type)) n.at = -1;
    if (/(Chaser|Damper)$/.test(n.type)) { const one = x => Array.isArray(x) ? x[0] : x; n.value = one(n.v.initialValue); n.goal = one(n.v.initialDestination); n.start = n.value; n.since = this.now; n.running = text(n.value) !== text(n.goal); }
  }
  markDrawn() {
    const seen = new Set(), walk = n => { if (!n || seen.has(n)) return; seen.add(n);
      for (const v of Object.values(n.v)) if (Array.isArray(v)) { if (v[0] && v[0].spec) v.forEach(walk); } else if (v && v.spec) walk(v); };
    this.roots.forEach(walk);
    for (const n of this.nodes) n.drawn = seen.has(n) && !QUIET.has(n.type) && !isMotion(n.type) && !isSensor(n.type);
  }

  // events ------------------------------------------------------------------------------------------
  // A Script's own fields are called exactly what the author called them; the others drop set_ and _changed.
  nameOn(n, field) { return field in n.spec ? field : bare(field); }
  emit(n, field, value) {
    field = this.nameOn(n, field);
    const s = n.spec[field]; if (s && s.access !== "init") n.v[field] = value;
    const wires = this.wires.get(n.id + "." + field); if (!wires) return;
    const out = [];
    for (const w of wires) {
      if (w.last === this.cascade) { const to = this.nodes[w.to]; if (text(value) !== w.sent || to.type === "BooleanToggle" && value) this.comebacks.set(w.text, (this.comebacks.get(w.text) || 0) + 1); continue; }
      w.last = this.cascade; w.sent = text(value); this.usedWires.add(w.id); out.push({ wire: w, from: n, to: this.nodes[w.to], field: this.nameOn(this.nodes[w.to], w.into), value });
    }
    if (this.how.walk === "deep") this.queue.unshift(...out); else this.queue.push(...out);
  }
  drain() {
    let guard = 0;
    while (this.queue.length) {
      if (++guard > 5000) { this.tooMany = true; this.queue.length = 0; break; }
      const e = this.queue.shift(); this.receive(e.to, e.field, e.value, e.from, e.wire);
    }
  }
  begin() { this.cascade++; }
  noteWrite(n, field, value, from, wire) {
    const key = n.id + "." + field, t = text(value), kind = n.spec[field] && n.spec[field].kind;
    if (!EVENT_ONLY.has(n.type) && !n.script && kind !== "MFNode" && kind !== "SFNode" && !/^(bind|children)$/.test(field)) {
      const w = n.writes && n.writes.instant === this.instant ? n.writes : (n.writes = { instant: this.instant, by: {} });
      const before = w.by[field];
      if (before && before.from !== from && before.t !== t && from && before.from) {
        const c = this.contests.get(key) || { node: n.name, type: n.type, field, sources: new Set(), instants: new Set(), last: "" };
        c.sources.add(before.from.name); c.sources.add(from.name); c.instants.add(this.instant); this.contests.set(key, c);
      }
      w.by[field] = { from, t };
    }
    if (wire && (kind === "SFBool" ? n.spec[field].access === "inout" && !EVENT_ONLY.has(n.type) || n.type === "TimeSensor" : n.drawn && (kind === "SFColor" || kind === "SFInt32" || kind === "MFString"))) {
      const told = this.told.get(key) || { node: n.name, field, first: text(n.v[field]), bool: kind === "SFBool", values: new Set(), sources: new Set(), times: 0 };
      told.values.add(t); if (this.started && (told.bool || this.idle)) told.times++; if (from) told.sources.add(from.name); this.told.set(key, told);
    }
    if (n.drawn) {
      const l = this.live.get(key) || { node: n.name, type: n.type, field, first: text(n.v[field]), changed: false, wired: !!wire };
      if (l.first !== t) l.changed = true; if (from && /Interpolator/.test(from.type) && new Set(from.v.keyValue.map(text)).size === 1) l.still = true; l.now = t; this.live.set(key, l); this.lookOdd(n, field, value, from);
      if (/^SF/.test(kind) || kind === "MFString") this.moves.push({ key, node: n.name, field, instant: this.instant, t: this.now, value: plain(value), was: plain(n.v[field]), from: from ? from.name : "", by: from ? from.type : "" });
    }
  }
  lookOdd(n, field, value, from) {
    if (n.spec[field].kind === "SFTime") return;
    const p = plain(value), flat = Array.isArray(p) ? p.flat() : [p];
    const say = what => { if (this.odd.length < 40 && !this.odd.some(o => o.node === n.name && o.field === field)) this.odd.push({ node: n.name, field, what, from: from ? from.name : "", value: String(text(value)).slice(0, 80) }); };
    if (flat.some(x => x === "NaN" || x === "undefined" || x === "Infinity" || x === "-Infinity")) return say("no number at all");
    if (n.spec[field].kind === "MFString" && flat.some(x => typeof x === "string" && /\b(NaN|undefined|null|Infinity|\[object)\b/.test(x))) return say("a broken text");
    if (/olor$/.test(field) && n.spec[field].kind === "SFColor" && flat.some(x => x < -1e-6 || x > 1 + 1e-6)) return say("a colour outside 0 to 1");
    if (n.type === "Switch" && field === "whichChoice" && (value >= this.kids(n).length || value < -1)) return say(`a choice that does not exist (there are ${this.kids(n).length}, counted from 0)`);
    if (flat.some(x => typeof x === "number" && Math.abs(x) > 1e6)) return say("an enormous number");
    if (/^(radius|height|bottomRadius|intensity)$/.test(field) && value < 0) return say("a negative size or strength");
  }
  kids(n) { return n.v.children || []; }

  receive(n, field, value, from, wire) {
    this.events++;
    const s = n.spec[field]; if (!s) return;
    if (n.script) { this.toScript(n, field, value, from); return; }
    if (n.type === "TimeSensor" && n.active && (field === "startTime" || field === "cycleInterval")) return;
    this.noteWrite(n, field, value, from, wire);
    const T = n.type;
    if (field === "addChildren" || field === "removeChildren") {
      const list = [].concat(value).map(x => x && x.node_ || x).filter(Boolean);
      n.v.children = field === "addChildren" ? [...this.kids(n), ...list.filter(k => !this.kids(n).includes(k))] : this.kids(n).filter(k => !list.includes(k));
      for (const k of list) if (!k.up.includes(n)) k.up.push(n); this.markDrawn(); this.live.set(n.id + ".children", { node: n.name, field: "children", first: "", changed: true, now: String(n.v.children.length) + ":" + n.v.children.map(c => this.describe(c)).join() }); return;
    }
    if (s.access === "inout") { n.v[field] = value; this.emit(n, field, value); }
    if (/Interpolator/.test(T) && field === "fraction") return this.interpolate(n, value);
    if (/Sequencer$/.test(T)) {
      const key = n.v.key, last = n.v.keyValue.length - 1;
      if (field === "fraction") { let i = 0; while (i + 1 < key.length && key[i + 1] <= value) i++; if (i !== n.at) { n.at = i; if (i <= last) this.emit(n, "value", n.v.keyValue[i]); } }
      if ((field === "next" || field === "previous") && value) { n.at = (Math.max(n.at, 0) + (field === "next" ? 1 : last)) % (last + 1); this.emit(n, "value", n.v.keyValue[n.at]); }
      return;
    }
    if (T === "BooleanFilter" && field === "boolean") { this.emit(n, value ? "inputTrue" : "inputFalse", value); this.emit(n, "inputNegate", !value); return; }
    if (T === "BooleanToggle" && field === "boolean") { if (value) { this.emit(n, "toggle", !n.v.toggle); } return; }
    if (T === "BooleanTrigger" && field === "triggerTime") return this.emit(n, "triggerTrue", true);
    if (T === "IntegerTrigger" && field === "boolean") { if (value) this.emit(n, "triggerValue", n.v.integerKey); return; }
    if (T === "TimeTrigger" && field === "boolean") return this.emit(n, "triggerTime", this.now);
    if (T === "TimeSensor" && field === "startTime") { n.asked = this.instant; n.askedBy = from ? from.name : ""; }
    if (/(Chaser|Damper)$/.test(T)) {
      if (field === "destination") { n.goal = value; n.start = n.value; n.since = this.now; if (!n.running) { n.running = true; this.emit(n, "isActive", true); } }
      if (field === "value") { n.value = value; n.start = value; n.since = this.now; n.running = true; this.emit(n, "value", value); }
      return;
    }
    if (BINDABLE.has(T) && field === "bind") return this.bind(n, value);
    if (T === "Switch" && field === "whichChoice") this.show(n);
    if (isSensor(T) && field === "enabled" && !value) for (const f of ["isActive", "isOver"]) if (n.v[f]) this.emit(n, f, false);
  }
  describe(n) { return n.type + "(" + Object.entries(n.v).filter(([f]) => /translation|children|appearance|material|diffuseColor|geometry|radius/.test(f)).map(([f, v]) => f + "=" + (Array.isArray(v) && v[0] && v[0].spec ? v.map(k => this.describe(k)) : v && v.spec ? this.describe(v) : text(v))).join() + ")"; }
  show(n) { const s = this.shown.get(n.id) || new Set(); s.add(n.v.whichChoice); this.shown.set(n.id, s); }
  bind(n, on) {
    const family = n.type.replace(/^(Ortho|Texture)/, ""), stack = this.bound[family] || (this.bound[family] = []), before = stack[0];
    const i = stack.indexOf(n); if (i >= 0) stack.splice(i, 1);
    if (on) stack.unshift(n);
    if (stack[0] !== before) { if (before) { this.emit(before, "isBound", false); } if (stack[0]) { this.emit(stack[0], "isBound", true); this.emit(stack[0], "bindTime", this.now); } }
    if (family === "Viewpoint" && stack[0]) this.eye = this.place(stack[0], stack[0].v.position);
  }
  interpolate(n, f) {
    const key = n.v.key, all = n.v.keyValue; if (!key.length || !all.length) return;
    if (!INTERPOLATES.test(n.type)) { this.notModelled.add(n.type); return; }
    const wide = Math.floor(all.length / key.length); if (!wide) return;
    const at = i => all.slice(i * wide, (i + 1) * wide);
    let i = 0; while (i < key.length && key[i] <= f) i++;
    let a, b, t = 0;
    if (i === 0) a = b = at(0); else if (i >= key.length) a = b = at(key.length - 1); else { a = at(i - 1); b = at(i); t = key[i] === key[i - 1] ? 1 : (f - key[i - 1]) / (key[i] - key[i - 1]); }
    const mix = (p, q) => typeof p === "number" ? p + (q - p) * t : p instanceof SFRotation ? p.slerp(q, t) : p._map((x, k) => x + (q.list()[k] - x) * t);
    const out = a.map((p, k) => mix(p, b[k])), kind = n.spec.value && n.spec.value.kind || "SFFloat";
    this.emit(n, "value", kind.startsWith("MF") ? new MANY[kind](...out) : out[0]);
  }

  // clocks ------------------------------------------------------------------------------------------
  turnClock(c) {
    const v = c.v, now = this.now, stopped = v.stopTime > v.startTime && now >= v.stopTime;
    if (!c.active) {
      const due = v.enabled && v.startTime <= now && !stopped && v.cycleInterval > 0 && (v.loop || now < v.startTime + v.cycleInterval);
      if (!due) { if (c.asked === this.instant && v.enabled && v.startTime < now && !stopped && !this.deafClocks.has(c.name)) this.deafClocks.set(c.name, { clock: c.name, by: c.askedBy, late: now - v.startTime, interval: v.cycleInterval }); c.asked = -1; return false; }
      c.active = true; c.cycle = v.startTime + Math.floor((now - v.startTime) / v.cycleInterval) * v.cycleInterval; c.seen = now; c.asked = -1;
      if (!this.started) c.fromLoad = true;
      this.begin(); this.emit(c, "isActive", true); this.emit(c, "cycleTime", now); this.emit(c, "fraction", (now - c.cycle) / v.cycleInterval); this.emit(c, "time", now); this.drain(); return true;
    }
    if (!v.enabled || stopped) { c.active = false; this.begin(); this.emit(c, "isActive", false); this.drain(); return true; }
    if (c.paused) { if (v.resumeTime > v.pauseTime && now >= v.resumeTime) { c.paused = false; c.cycle += now - c.seen; this.begin(); this.emit(c, "isPaused", false); this.drain(); } return false; }
    if (v.pauseTime > v.startTime && v.pauseTime > v.resumeTime && now >= v.pauseTime) { c.paused = true; c.seen = now; this.begin(); this.emit(c, "isPaused", true); this.drain(); return false; }
    if (c.seen === now) return false;
    c.seen = now; this.begin();
    if (now >= c.cycle + v.cycleInterval - 1e-6) {
      if (!v.loop) { this.emit(c, "fraction", 1); this.emit(c, "time", now); this.drain(); this.begin(); c.active = false; this.emit(c, "isActive", false); this.drain(); return true; }
      c.cycle += Math.floor((now - c.cycle) / v.cycleInterval + 1e-6) * v.cycleInterval; this.emit(c, "cycleTime", now);
      const f = (now - c.cycle) / v.cycleInterval; this.emit(c, "fraction", f < 1e-6 ? 1 : f);
    } else this.emit(c, "fraction", (now - c.cycle) / v.cycleInterval);
    this.emit(c, "elapsedTime", now - v.startTime); this.emit(c, "time", now); this.drain(); return false;
  }
  settleClocks() {
    for (let k = 0, again = true; again; k++) {
      if (k > 12) { this.tooMany = true; return; }
      again = false; for (const c of this.clocks) again = this.turnClock(c) || again;
    }
  }
  turnFollowers(dt) {
    for (const f of this.followers) {
      if (!f.running) continue;
      const parts = v => typeof v === "number" ? [v] : v && v.list ? v.list() : null, a = parts(f.value), g = parts(f.goal); if (!a || !g || !a.length || a.length !== g.length) { f.running = false; continue; }
      const chaser = /Chaser$/.test(f.type); const slow = chaser ? f.v.duration / 3 : f.v.tau, t = slow > 0 ? 1 - Math.exp(-dt / slow) : 1; // close enough: a chaser also eases in
      const from = f.value, p = parts(from);
      let next = f.value instanceof SFRotation ? from.slerp(f.goal, t) : typeof f.value === "number" ? p[0] + (g[0] - p[0]) * t : f.value.constructor.from(p.map((x, i) => x + (g[i] - x) * t));
      const near = chaser ? this.now - f.since >= f.v.duration : parts(next).every((x, i) => Math.abs(x - g[i]) < 1e-3); if (near) { next = f.goal; f.running = false; }
      f.value = next; this.begin(); this.emit(f, "value", next); if (near) this.emit(f, "isActive", false); this.drain();
    }
  }
  frame(dt) {
    this.now += dt; this.instant++; this.started = true;
    for (const s of this.scripts) if (s.script.prepareEvents) this.call(s, s.script.prepareEvents, []);
    this.drain(); this.settleClocks(); this.turnFollowers(dt); this.look();
    for (const s of Object.values(this.bound)) if (s[0]) this.wasBound.add(s[0].id);
  }
  get busy() { return this.clocks.some(c => c.active && !c.v.loop && !c.paused || !c.active && c.v.enabled && c.v.startTime > this.now) || this.followers.some(f => f.running); }

  // where things are, for zones and levels of detail --------------------------------------------------
  place(n, point) {
    let p = point;
    for (let k = n.up[0], i = 0; k && i < 60; k = k.up[0], i++) if (k.type === "Transform") {
      const v = k.v, s = p.subtract(v.center); p = v.rotation.multVec(new SFVec3f(s.x * v.scale.x, s.y * v.scale.y, s.z * v.scale.z)).add(v.center).add(v.translation); }
    return p;
  }
  look() {
    for (const n of this.nodes) {
      if (n.type === "ProximitySensor" && n.v.enabled) {
        const c = this.place(n, n.v.center), s = n.v.size, d = this.eye.subtract(c), inside = s.x > 0 && s.y > 0 && s.z > 0 && Math.abs(d.x) <= s.x / 2 && Math.abs(d.y) <= s.y / 2 && Math.abs(d.z) <= s.z / 2;
        if (inside !== n.v.isActive) { this.begin(); this.emit(n, "isActive", inside); this.emit(n, inside ? "enterTime" : "exitTime", this.now); if (inside) { this.emit(n, "position", d); this.emit(n, "orientation", new SFRotation()); } this.drain(); this.settleClocks(); }
      }
      if (n.type === "LOD" && n.v.range.length) {
        const d = this.eye.distance(this.place(n, n.v.center)); let i = 0; while (i < n.v.range.length && d >= n.v.range[i]) i++;
        if (i !== n.level) { n.level = i; this.live.set(n.id + ".level", { node: n.name, field: "level", first: "", changed: true, now: String(i) }); this.begin(); this.emit(n, "level", i); this.drain(); this.settleClocks(); }
      }
    }
  }

  // Scripts -----------------------------------------------------------------------------------------
  proxy(n) {
    if (!n) return null; const world = this;
    return n.proxy ??= new Proxy({ node_: n }, {
      get(t, k) { if (k === "node_") return n; if (typeof k !== "string") return undefined; if (k === "getNodeTypeName" || k === "getNodeName") return () => k === "getNodeName" ? n.name : n.type;
        if (k === "toString") return () => n.type; if (k === "addRoute" || k === "getField") throw new NotModelled(k);
        const f = bare(k), s = n.spec[f]; if (!s) return undefined; const v = n.v[f];
        if (s.kind === "SFNode") return world.proxy(v && v.node_ || v);
        if (s.kind === "MFNode") return world.nodeList(n, f);
        return v; },
      set(t, k, value) { const f = bare(k), s = n.spec[f]; if (!s) return true; world.outside(n, f, value); return true; },
      has: () => true });
  }
  nodeList(n, f) {
    const world = this, list = new MANY.MFNode(...(n.v[f] || []).map(k => world.proxy(k)));
    const commit = () => world.outside(n, f, list);
    return new Proxy(list, { set(t, k, v) { t[k] = v; if (k !== "length" || v === t.length) if (/^\d+$/.test(String(k))) commit(); return true; } });
  }
  outside(n, f, value) {
    const s = n.spec[f];
    if (s.kind === "SFNode") { value = value && value.node_ || null; n.v[f] = value; if (value && !value.up.includes(n)) value.up.push(n); this.markDrawn(); return; }
    if (s.kind === "MFNode") { const list = [].concat(...[value]).map(x => x && x.node_ || x).filter(Boolean); if (/^(add|remove)Children$/.test(f)) { this.queue.push({ to: n, field: f, value: list, from: this.speaking, wire: null }); return; }
      n.v[f] = list; for (const k of list) if (!k.up.includes(n)) k.up.push(n); this.markDrawn(); this.live.set(n.id + "." + f, { node: n.name, field: f, first: "", changed: true, now: list.map(c => this.describe(c)).join() }); return; }
    this.directWrites = true; this.queue.push({ to: n, field: f, value: this.fit(s.kind, value, n, f), from: this.speaking, wire: null });
  }
  fit(kind, value, n, f) {
    const wrong = () => { if (this.odd.length < 40) this.odd.push({ node: n.name, field: f, what: `${value === undefined ? "undefined" : typeof value} where ${kind} belongs`, from: n.name, value: String(value) }); };
    if (kind === "SFBool") return Boolean(value);
    if (kind === "SFString") return String(value);
    if (kind === "SFNode" || kind === "MFNode") return value;
    if (kind === "SFInt32") { if (!Number.isFinite(Number(value))) wrong(); return Math.trunc(Number(value)) || 0; }
    if (/^SF(Float|Double|Time)$/.test(kind)) { if (Number.isNaN(Number(value))) wrong(); return Number(value); }
    if (kind in ONE) { if (value instanceof ONE[kind]) return ONE[kind].from(value.list()); wrong(); throw new TypeError(`${f} needs ${kind}`); }
    if (kind in MANY) return Array.isArray(value) ? new MANY[kind](...value) : new MANY[kind](value);
    return value;
  }
  browser() {
    const world = this, scene = {
      createNode(type) { const spec = world.table[type]; if (!spec) throw new Error("no node " + type); const n = world.build({ id: world.nodes.length, type, name: "new " + type, fields: {}, kids: {} }); world.nodes.push(n); world.fill(n, { fields: {}, kids: {} }); return world.proxy(n); },
      getNamedNode(name) { const n = world.nodes.find(x => x.name === name); if (!n) throw new Error("no node named " + name); return world.proxy(n); },
      get rootNodes() { throw new NotModelled("rootNodes"); } };
    const known = { get currentTime() { return world.now; }, getCurrentTime: () => world.now, currentScene: scene, getExecutionContext: () => scene, currentFrameRate: 30, getCurrentFrameRate: () => 30, currentSpeed: 0, getCurrentSpeed: () => 0,
      name: "x3dsure", getName: () => "x3dsure", version: "0", getVersion: () => "0", print() {}, println() {}, setDescription() {}, description: "" };
    return new Proxy(known, { get(t, k) { if (k in t || typeof k !== "string") return t[k]; throw new NotModelled("Browser." + k); }, set: () => true });
  }
  startScripts() {
    const extra = { Browser: this.browser(), print() {}, trace() {}, console: { log() {}, warn() {}, error() {}, info() {} }, TRUE: true, FALSE: false, NULL: null, ...ONE, ...MANY, X3DConstants: {} };
    for (const n of this.scripts) {
      const world = this, s = n.script; s.out = new Map();
      const scope = new Proxy(extra, {
        has: (t, k) => typeof k === "string" && (k in extra || (k in n.spec && n.spec[k].own && n.spec[k].access !== "in") || (k.endsWith("_changed") && bare(k) in n.spec && n.spec[bare(k)].own) || /^(setTimeout|setInterval|XMLHttpRequest|document|window|fetch|SFImage|SFMatrix\w+|VrmlMatrix|X3DJSON|performance)$/.test(k) || k === "directOutput" || k === "mustEvaluate"),
        get(t, k) { if (typeof k !== "string") return undefined; const f = k in n.spec ? k : bare(k); if (f in n.spec && n.spec[f].own) { const p = n.spec[f], v = n.v[f]; return p.kind === "SFNode" ? world.proxy(v && v.node_ || v) : p.kind === "MFNode" ? new MANY.MFNode(...(v || []).map(x => world.proxy(x.node_ || x))) : v; }
          if (k in extra) return extra[k]; throw new NotModelled(k); },
        set(t, k, value) { const f = k in n.spec ? k : bare(k), p = n.spec[f]; if (p && p.own) { const v = world.fit(p.kind, value, n, f); n.v[f] = v; if (p.access !== "init") s.out.set(f, true); return true; } extra[k] = value; return true; } });
      const handlers = Object.entries(n.spec).filter(([, p]) => p.own && (p.access === "in" || p.access === "inout")).map(([f, p]) => [f, p.access === "in" ? [f, "set_" + f] : ["set_" + f, f]]);
      const names = ["initialize", "prepareEvents", "eventsProcessed", ...handlers.flatMap(h => h[1])].filter((x, i, a) => a.indexOf(x) === i && /^[A-Za-z_$][\w$]*$/.test(x));
      this.speaking = n;
      try {
        const got = new Function("scope_", "code_", "with (scope_) { return eval(code_); }").call(this.proxy(n), scope, s.code + "\n;[" + names.map(x => `typeof ${x} === "function" ? ${x} : undefined`).join(",") + "]");
        const by = Object.fromEntries(names.map((x, i) => [x, got[i]]));
        s.handlers = Object.fromEntries(handlers.map(([f, names]) => [f, names.map(x => by[x]).find(Boolean)]));
        s.prepareEvents = by.prepareEvents; s.eventsProcessed = by.eventsProcessed; s.initialize = by.initialize;
      } catch (e) { this.trip(n, "loading", e); s.handlers = {}; }
    }
    for (const n of this.scripts) if (n.script.initialize) { this.begin(); this.call(n, n.script.initialize, [this.now], "initialize"); this.drain(); }
  }
  trip(n, where, e) {
    if (e instanceof NotModelled) { this.notModelled.add(e.message); return; }
    const what = `${e && e.name}: ${e && e.message}`; if (!this.throws.some(t => t.script === n.name && t.where === where && t.what === what)) this.throws.push({ script: n.name, where, what });
  }
  call(n, f, args, where) {
    const s = n.script, before = this.speaking; this.speaking = n; s.out.clear();
    const held = Object.entries(n.spec).filter(([, p]) => p.own && (p.access === "out" || p.access === "inout") && (p.kind in MANY || p.kind in ONE) && p.kind !== "MFNode").map(([k]) => [k, text(n.v[k])]);
    try { const r = f.apply(this.proxy(n), args); if (r && typeof r.then === "function") this.notModelled.add("async handler"); } catch (e) { this.trip(n, where || f.name, e); }
    this.speaking = before;
    for (const [k, t] of held) if (!s.out.has(k) && text(n.v[k]) !== t) s.out.set(k, true);
    for (const k of [...s.out.keys()]) this.emit(n, k, n.v[k]);
    s.out.clear();
  }
  toScript(n, field, value, from) {
    const p = n.spec[field]; if (!p) return;
    if (p.access === "inout") { n.v[field] = value; }
    const f = n.script.handlers && n.script.handlers[field];
    if (f) this.call(n, f, [p.kind === "SFNode" ? this.proxy(value && value.node_ || value) : value, this.now], field);
    if (p.access === "inout") this.emit(n, field, value);
    if (n.script.eventsProcessed) this.call(n, n.script.eventsProcessed, [], "eventsProcessed");
  }

  // what a person would see --------------------------------------------------------------------------
  load() {
    for (const n of this.nodes) { if (BINDABLE.has(n.type)) { const family = n.type.replace(/^(Ortho|Texture)/, ""); if (!this.bound[family]) { this.bound[family] = [n]; n.v.isBound = true; if (family === "Viewpoint") this.eye = this.place(n, n.v.position); } } if (n.type === "Switch") this.show(n); }
    this.startScripts(); this.settleClocks(); this.look();
  }
  state() {
    const out = {}; for (const [k, l] of this.live) if (l.changed) out[k] = l.now;
    for (const [f, s] of Object.entries(this.bound)) out["bound " + f] = s[0] ? s[0].name : "";
    return out;
  }
}
