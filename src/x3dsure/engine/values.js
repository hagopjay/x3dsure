// The value types that X3D Scripts use, with the methods that ISO/IEC 19777-1 gives them.
class Tuple {
  static from(list) { const v = new this(); this.parts.forEach((p, i) => { v[p] = Number(list[i] ?? 0); }); return v; }
  constructor(...given) {
    const parts = new.target.parts;
    parts.forEach((p, i) => Object.defineProperty(this, p, { value: given.length ? Number(given[i] ?? 0) : new.target.rest[i], writable: true, enumerable: true }));
  }
  list() { return this.constructor.parts.map(p => this[p]); }
  _map(f) { return this.constructor.from(this.list().map(f)); }
  toString() { return this.list().join(" "); }
}
for (let i = 0; i < 4; i++) Object.defineProperty(Tuple.prototype, i, {
  get() { return this[this.constructor.parts[i]]; }, set(v) { this[this.constructor.parts[i]] = Number(v); }, configurable: true });
class Vector extends Tuple {
  add(o) { return this._map((x, i) => x + o.list()[i]); }
  subtract(o) { return this._map((x, i) => x - o.list()[i]); }
  multiply(s) { return this._map(x => x * s); }
  divide(s) { return this._map(x => x / s); }
  negate() { return this._map(x => -x); }
  dot(o) { return this.list().reduce((a, x, i) => a + x * o.list()[i], 0); }
  length() { return Math.hypot(...this.list()); }
  normalize() { const n = this.length() || 1; return this.divide(n); }
  distance(o) { return this.subtract(o).length(); }
  lerp(o, t) { return this._map((x, i) => x + (o.list()[i] - x) * t); }
  cross(o) { return new this.constructor(this.y * o.z - this.z * o.y, this.z * o.x - this.x * o.z, this.x * o.y - this.y * o.x); }
}
const tuple = (parts, rest, base = Vector) => { const c = class extends base {}; c.parts = parts; c.rest = rest; return c; };
const SFVec2f = tuple(["x", "y"], [0, 0]), SFVec3f = tuple(["x", "y", "z"], [0, 0, 0]), SFVec4f = tuple(["x", "y", "z", "w"], [0, 0, 0, 1]);
const SFVec2d = SFVec2f, SFVec3d = SFVec3f, SFVec4d = SFVec4f;
class Colour extends Tuple {
  setHSV(h, s, v) { const f = n => { const k = (n + h / (Math.PI / 3)) % 6; return v - v * s * Math.max(0, Math.min(k, 4 - k, 1)); }; [this.r, this.g, this.b] = [f(5), f(3), f(1)]; }
  getHSV() { const { r, g, b } = this, v = Math.max(r, g, b), c = v - Math.min(r, g, b);
    const h = !c ? 0 : v === r ? (g - b) / c : v === g ? 2 + (b - r) / c : 4 + (r - g) / c; return [((h + 6) % 6) * Math.PI / 3, v && c / v, v]; }
}
const SFColor = tuple(["r", "g", "b"], [0, 0, 0], Colour), SFColorRGBA = tuple(["r", "g", "b", "a"], [0, 0, 0, 1], Colour);
class SFRotation extends Tuple {
  constructor(...a) {
    if (a.length === 2 && a[0] instanceof Tuple && a[1] instanceof Tuple) {
      const p = a[0].normalize(), q = a[1].normalize(), c = p.cross(q);
      a = c.length() > 1e-9 ? [...c.normalize().list(), Math.acos(Math.max(-1, Math.min(1, p.dot(q))))] : [0, 0, 1, 0];
    } else if (a.length === 2 && a[0] instanceof Tuple) a = [...a[0].list(), a[1]];
    super(...a);
  }
  _q() { const n = Math.hypot(this.x, this.y, this.z) || 1, s = Math.sin(this.angle / 2) / n; return [this.x * s, this.y * s, this.z * s, Math.cos(this.angle / 2)]; }
  static _of([x, y, z, w]) { const n = Math.hypot(x, y, z, w) || 1; x /= n; y /= n; z /= n; w /= n; const s = Math.hypot(x, y, z);
    return s < 1e-9 ? new SFRotation(0, 0, 1, 0) : new SFRotation(x / s, y / s, z / s, 2 * Math.atan2(s, w)); }
  multiply(o) { const [ax, ay, az, aw] = o._q(), [bx, by, bz, bw] = this._q();
    return SFRotation._of([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz]); }
  multVec(v) { const [x, y, z, w] = this._q(), q = new SFVec3f(x, y, z), t = q.cross(v).multiply(2); return v.add(t.multiply(w)).add(q.cross(t)); }
  inverse() { return new SFRotation(this.x, this.y, this.z, -this.angle); }
  getAxis() { return new SFVec3f(this.x, this.y, this.z); }
  setAxis(v) { [this.x, this.y, this.z] = v.list(); }
  slerp(o, t) { let a = this._q(), b = o._q(), d = a.reduce((s, x, i) => s + x * b[i], 0); if (d < 0) { b = b.map(x => -x); d = -d; }
    if (d > 0.99999) return SFRotation._of(a.map((x, i) => x + (b[i] - x) * t));
    const h = Math.acos(d), s = Math.sin(h); return SFRotation._of(a.map((x, i) => (x * Math.sin((1 - t) * h) + b[i] * Math.sin(t * h)) / s)); }
}
SFRotation.parts = ["x", "y", "z", "angle"]; SFRotation.rest = [0, 0, 1, 0];
const ONE = { SFVec2f, SFVec3f, SFVec4f, SFVec2d, SFVec3d, SFVec4d, SFColor, SFColorRGBA, SFRotation };
const many = one => class extends Array {
  constructor(...given) { super(); for (const g of given) this.push(g); }
  static get [Symbol.species]() { return Array; }
  toString() { return this.join(" "); }
};
const MANY = {};
for (const k of ["Bool", "Int32", "Float", "Double", "Time", "String", "Node", "Color", "ColorRGBA", "Rotation", "Vec2f", "Vec3f", "Vec4f", "Vec2d", "Vec3d", "Vec4d"]) MANY["MF" + k] = many(ONE["SF" + k]);

// From the flat JSON to values, and back to plain lists.
function wrap(kind, raw) {
  if (kind in ONE) return raw && raw.length ? ONE[kind].from(raw) : new ONE[kind]();
  if (kind in MANY) {
    const one = ONE["SF" + kind.slice(2)], out = new MANY[kind](); raw = raw || [];
    if (!one) for (const r of raw) out.push(r);
    else for (let i = 0; i + one.parts.length <= raw.length; i += one.parts.length) out.push(one.from(raw.slice(i, i + one.parts.length)));
    return out;
  }
  if (kind === "SFBool") return raw === true || raw === "true";
  if (kind === "SFString") return raw ?? "";
  if (kind === "SFNode") return raw ?? null;
  return Number(raw ?? 0);
}
function readDefault(kind, text) {
  if (kind === "SFNode" || kind === "MFNode") return wrap(kind, null);
  if (text === null || text === undefined || text === "NULL") return wrap(kind, null);
  if (kind === "SFString") return text;
  if (kind === "MFString") return wrap(kind, [...text.matchAll(/"([^"]*)"/g)].map(m => m[1]));
  const words = text.trim().split(/[\s,]+/).filter(Boolean);
  if (kind.endsWith("Bool")) return kind === "SFBool" ? words[0] === "true" : wrap(kind, words.map(w => w === "true"));
  const n = words.map(Number); return kind.startsWith("MF") || kind in ONE ? wrap(kind, n) : n[0] ?? 0;
}
function plain(v) {
  if (v instanceof Tuple) return v.list();
  if (Array.isArray(v)) return v.map(plain);
  if (v && v.node_) return "node:" + v.node_.name;
  if (v && v.spec) return "node:" + v.name;
  return v === undefined ? "undefined" : typeof v === "number" && !Number.isFinite(v) ? String(v) : v;
}
const text = v => JSON.stringify(plain(v), (k, x) => typeof x === "number" ? Math.round(x * 1e4) / 1e4 + 0 : x);
