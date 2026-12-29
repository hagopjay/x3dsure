// Reads the program inside a Script with a real parser (acorn) and looks for logic that cannot mean what it says.
const BUILT_IN = new Set(("Math Number String Boolean Array Object Date JSON RegExp Error TypeError RangeError Map Set WeakMap WeakSet Symbol Promise Proxy Reflect BigInt isNaN isFinite parseInt parseFloat NaN Infinity undefined eval arguments " +
  "Function Int8Array Uint8Array Int16Array Uint16Array Int32Array Uint32Array Float32Array Float64Array ArrayBuffer DataView Intl globalThis encodeURIComponent decodeURIComponent encodeURI decodeURI escape unescape " +
  "Browser print trace TRUE FALSE NULL console window document setTimeout clearTimeout setInterval clearInterval requestAnimationFrame performance fetch alert XMLHttpRequest X3DConstants X3DBrowser X3DScene X3DExecutionContext X3DField X3DFieldDefinition X3DRoute " +
  "SFImage SFMatrix3f SFMatrix3d SFMatrix4f SFMatrix4d SFNode VrmlMatrix MFMatrix3f MFMatrix4f MFImage SFBool SFFloat SFDouble SFTime SFInt32 SFString X3D").split(" ").concat(Object.keys(ONE), Object.keys(MANY)));
const LIFE = new Set(["initialize", "shutdown", "prepareEvents", "eventsProcessed"]);

function children(node) { const out = []; for (const [k, v] of Object.entries(node)) { if (k === "loc") continue; if (Array.isArray(v)) out.push(...v.filter(x => x && x.type)); else if (v && v.type) out.push(v); } return out; }
function visit(node, f, up = []) { if (f(node, up) === false) return; for (const c of children(node)) visit(c, f, [...up, node]); }
function namesIn(pattern) { if (!pattern) return []; if (pattern.type === "Identifier") return [pattern.name]; if (pattern.type === "AssignmentPattern") return namesIn(pattern.left); if (pattern.type === "RestElement") return namesIn(pattern.argument);
  if (pattern.type === "ArrayPattern") return pattern.elements.flatMap(namesIn); if (pattern.type === "ObjectPattern") return pattern.properties.flatMap(p => namesIn(p.value || p.argument)); return []; }
const isFunction = n => /Function/.test(n.type);

// Every use of a name, with the function that declares it (or null for the outside).
function resolve(tree) {
  const uses = [], declare = (scope, name, how) => { if (!scope.names.has(name)) scope.names.set(name, how); };
  const hoist = (body, scope) => visit(body, (n, up) => { if (n !== body && isFunction(n)) { if (n.type === "FunctionDeclaration") declare(scope, n.id.name, n); return false; }
    if (n.type === "VariableDeclaration") for (const d of n.declarations) for (const x of namesIn(d.id)) declare(scope, x, d); if (n.type === "ClassDeclaration") declare(scope, n.id.name, n); if (n.type === "CatchClause") for (const x of namesIn(n.param)) declare(scope, x, n); });
  const walk = (n, scope, up) => {
    if (isFunction(n)) { const inner = { names: new Map(), outer: scope, node: n, params: n.params.flatMap(namesIn) }; for (const p of inner.params) inner.names.set(p, "param"); if (n.id && n.type === "FunctionExpression") inner.names.set(n.id.name, n); hoist(n.body, inner); n.scope = inner; for (const c of [...n.params, n.body]) walk(c, inner, [...up, n]); return; }
    if (n.type === "Identifier") { const parent = up[up.length - 1];
      if (parent && (parent.type === "MemberExpression" && parent.property === n && !parent.computed || parent.type === "Property" && parent.key === n && !parent.computed && !parent.shorthand || /^(LabeledStatement|BreakStatement|ContinueStatement)$/.test(parent.type) || parent.type === "MethodDefinition")) return;
      let s = scope; while (s && !s.names.has(n.name)) s = s.outer; uses.push({ name: n.name, node: n, up, scope, home: s }); return; }
    for (const c of children(n)) walk(c, scope, [...up, n]); };
  const top = { names: new Map(), outer: null, node: tree }; hoist(tree, top); walk(tree, top, []); return { uses, top };
}
const literal = n => n && (n.type === "Literal" ? n.value : n.type === "UnaryExpression" && n.operator === "-" && n.argument.type === "Literal" ? -n.argument.value : undefined);

function logic(script, wiring) {
  // wiring: { fed: {field: [{source, field}]}, sent: [fields with a ROUTE], sole: [outputs that are alone in driving their target] }
  const out = [], fields = script.fields, say = (what, line, wayOut, sure = false) => { if (!out.some(o => o.what === what)) out.push({ what, line, wayOut, sure }); };
  let tree; try { tree = acorn.parse(script.code, { ecmaVersion: 2022, locations: true, allowReturnOutsideFunction: true }); } catch (e) { say(`the script does not parse: ${e.message}`, e.loc ? e.loc.line : 0, "mend the syntax", true); return out; }
  const { uses, top } = resolve(tree), access = f => fields[f] && fields[f].access, line = n => n.loc.start.line, own = n => top.names.get(n);
  const field = u => u.home ? null : u.name in fields ? u.name : u.name.replace(/_changed$/, "") in fields ? u.name.replace(/_changed$/, "") : null;
  const assignment = u => { const p = u.up[u.up.length - 1]; return p && (p.type === "AssignmentExpression" && p.left === u.node || p.type === "UpdateExpression" && p.argument === u.node) ? p : p && p.type === "VariableDeclarator" && p.id === u.node && p.init ? { type: "init", right: p.init, loc: p.loc } : null; };
  const functions = new Map([...top.names].filter(([, d]) => d && d.type === "FunctionDeclaration" || d && d.init && isFunction(d.init)).map(([k, d]) => [k, d.init || d]));

  const guarded = new Set(uses.filter(u => { const p = u.up[u.up.length - 1]; return p.type === "UnaryExpression" && p.operator === "typeof"; }).map(u => u.name));
  const madeUp = new Set(uses.filter(u => !u.home && assignment(u)).map(u => u.name));
  for (const u of uses) {
    if (u.home || field(u) || BUILT_IN.has(u.name) || madeUp.has(u.name)) continue; const p = u.up[u.up.length - 1];
    if (guarded.has(u.name)) continue;
    say(u.name in fields ? "" : `${u.name} is used and declared nowhere, so this line stops the script`, line(u.node), "declare it, or correct its name", true);
  }
  // Handlers.
  for (const [f, sources] of Object.entries(wiring.fed)) {
    if (!fields[f] || !sources.length) continue;
    const names = access(f) === "inputOnly" ? [f] : [`set_${f}`]; const fn = names.map(n => functions.get(n)).find(Boolean);
    if (!fn) { if (access(f) === "inputOnly" && !functions.has("eventsProcessed")) say(`events arrive on ${f}, and no function has that name`, 0, `write function ${f}(value, timestamp)`, true); continue; }
    const both = sources.filter(s => /^(isActive|isOver|isBound|inputNegate|toggle|isPaused)(_changed)?$/.test(s.field));
    if (fields[f].type === "SFBool" && both.length) {
      const p = fn.params[0] && namesIn(fn.params[0])[0], read = p && uses.some(u => u.name === p && u.home === fn.scope && !fn.params.includes(u.node) && !assignment(u));
      const reach = new Set(), follow = g => { if (!g || reach.has(g)) return; reach.add(g); visit(g.body, n => { if (n.type === "CallExpression" && n.callee.type === "Identifier") follow(functions.get(n.callee.name)); }); }; follow(fn);
      const steps = [...reach].some(g => { let s = false; visit(g.body, n => { if (n.type === "UpdateExpression" || n.type === "AssignmentExpression" && (n.operator !== "=" || n.left.type === "Identifier" && uses.some(u => u.name === n.left.name && u.up.includes(n) && u.node !== n.left))) s = true; }); return s; });
      const every = steps && !read; let updateFree = false;
      if (read) { for (const s of fn.body.body || []) if (s.type === "ExpressionStatement" && s.expression.type === "UpdateExpression") updateFree = true; }
      if (every) say(`${f} hears ${both[0].source}.${both[0].field}, which says TRUE and then FALSE, and it never looks which: it acts twice`, line(fn), `start with if (!value) return;`);
      else if (updateFree) say(`${f} counts on TRUE and on FALSE from ${both[0].source}.${both[0].field}, so once in and once out`, line(fn), "count only when the value is TRUE");
    }
  }
  for (const [f, d] of Object.entries(fields)) {
    if (d.access === "inputOnly" && functions.has(f) && !(wiring.fed[f] || []).length && Object.keys(wiring.fed).length) say(`function ${f} waits for events, and no ROUTE brings any`, line(functions.get(f)), `add a ROUTE to ${f}`);
    const set = uses.filter(u => field(u) === f && assignment(u));
    if (d.access === "outputOnly") {
      const sent = wiring.sent.includes(f); if (sent && !set.length && !uses.some(u => field(u) === f)) say(`${f} has a ROUTE, and no line ever sets it`, 0, `assign ${f} in the function that should send it`, true);
      if (!sent && set.length && wiring.sent.length) say(`the script sets ${f}, and no ROUTE takes it anywhere`, line(set[0].node), `add a ROUTE from ${f}`);
    }
    if (/^[SM]FNode$/.test(d.type) && d.given === false && d.access === "initializeOnly" && uses.some(u => field(u) === f) && !set.length) say(`${f} should hold a node, and it is empty`, line(uses.find(u => field(u) === f).node), `put <Node USE='...'/> inside the field`, true);
    // A local name that hides a field.
    for (const u of uses) if (u.home && u.home !== top && u.name === f && !["inputOnly"].includes(d.access)) { const how = u.home.names.get(f); const kept = how !== "param" && how && how.type === "VariableDeclarator"; const again = kept && uses.some(o => o.name === f && o.home === u.home && assignment(o) && assignment(o).type !== "init"), handler = isFunction(u.home.node) && [...functions].some(([k, g]) => g === u.home.node && k in fields);
      if (kept && assignment(u) && handler && (again || d.access !== "initializeOnly")) say(`var ${f} inside the function hides the field ${f}, so the field never changes`, line(u.node), "leave out var", true); }
  }
  for (const [name, how] of top.names) for (const u of uses) if (u.name === name && u.home && u.home !== top && u.home.names.get(name) !== "param" && how.type === "VariableDeclarator" && assignment(u) && assignment(u).type === "init" && !functions.has(name)) say(`var ${name} inside the function hides the outer ${name}, which never changes`, line(u.node), "leave out var");
  visit(tree, (n, up) => {
    if (/^(IfStatement|WhileStatement|ConditionalExpression)$/.test(n.type) && n.test.type === "AssignmentExpression") say("an assignment stands where a comparison is meant", line(n), "write === instead of =", true);
    if (n.type === "AssignmentExpression" && n.operator === "=" && n.right.type === "AssignmentExpression" && n.left.type === "Identifier" && n.right.left.type === "Identifier" && n.left.name === n.right.left.name) say(`${n.left.name} is set to itself being set: a comparison was meant`, line(n), "write === for the second =", true);
    if (n.type === "SwitchCase" && n.consequent.length) { const s = up[up.length - 1], last = n.consequent[n.consequent.length - 1].type === "BlockStatement" ? n.consequent[n.consequent.length - 1].body.slice(-1)[0] : n.consequent[n.consequent.length - 1];
      const others = s.cases.filter(c => c !== n && c.consequent.some(x => /Break|Return/.test(x.type))); if (s.cases.indexOf(n) < s.cases.length - 1 && others.length && last && !/^(Break|Return|Continue|Throw)Statement$/.test(last.type)) say("one case runs on into the next, because it has no break", line(n), "end the case with break"); }
    if (n.type === "ForStatement" && n.test && n.test.type === "BinaryExpression" && n.test.operator === "<=" && n.test.right.type === "MemberExpression" && !n.test.right.computed && n.test.right.property.name === "length" && literal(n.init && n.init.declarations && n.init.declarations[0].init) === 0) say("the loop goes one past the end of the list", line(n), "write < instead of <=");
    if (n.type === "BinaryExpression" && /^[!=]==$/.test(n.operator)) { const kind = x => { if (x.type === "Literal") return typeof x.value; if (x.type === "CallExpression" && x.callee.type === "Identifier" && /^(Number|String|parseInt|parseFloat|Boolean)$/.test(x.callee.name)) return { Number: "number", parseInt: "number", parseFloat: "number", String: "string", Boolean: "boolean" }[x.callee.name];
        if (x.type !== "Identifier") return null; const u = uses.find(y => y.node === x); if (!u) return null; const known = t => ({ SFString: "string", SFInt32: "number", SFFloat: "number", SFDouble: "number", SFTime: "number", SFBool: "boolean" })[t] || null;
        if (field(u)) return known(fields[field(u)].type); if (u.home && u.home.names.get(u.name) === "param") { const h = [...functions].find(([, g]) => g.scope === u.home); if (h && fields[h[0]] && u.home.params[0] === u.name && !uses.some(y => y.name === u.name && y.home === u.home && assignment(y))) return known(fields[h[0]].type); } return null; };
      const a = kind(n.left), b = kind(n.right); if (a && b && a !== b) say(`a ${a} is compared with a ${b}, and === between them is never true`, line(n), "compare two values of one kind", true); }
  });
  // Named states: a variable that only ever holds written-out values.
  const constant = x => { const v = literal(x); if (v !== undefined) return v; if (x && x.type === "Identifier") { const d = own(x.name); if (d && d.type === "VariableDeclarator" && uses.filter(u => u.name === x.name && u.home === top && assignment(u)).length <= 1) return literal(d.init); } return undefined; };
  const holders = [...top.names].filter(([k, d]) => d && d.type === "VariableDeclarator").map(([k]) => k).concat(Object.keys(fields).filter(f => access(f) === "initializeOnly" || access(f) === "inputOutput"));
  for (const v of new Set(holders)) {
    const mine = uses.filter(u => u.name === v && (u.home === top || !u.home)), sets = mine.map(u => [u, assignment(u)]).filter(x => x[1]), tests = [];
    const later = sets.filter(([, a]) => a.type !== "init"); const start = fields[v] ? fields[v].value : (sets.find(([, a]) => a.type === "init") || [])[1] && literal((sets.find(([, a]) => a.type === "init"))[1].right);
    for (const u of mine) { const p = u.up[u.up.length - 1]; if (p.type === "BinaryExpression" && /^[!=]==?$/.test(p.operator)) tests.push(constant(p.left === u.node ? p.right : p.left)); if (p.type === "SwitchStatement") for (const c of p.cases) if (c.test) tests.push(constant(c.test)); }
    const leaves = x => x && x.type === "ConditionalExpression" ? [...leaves(x.consequent), ...leaves(x.alternate)] : [x], given = later.flatMap(([, a]) => a.type === "UpdateExpression" || a.operator !== "=" ? [undefined] : leaves(a.right).map(constant));
    const reads = mine.filter(u => !assignment(u));
    if (later.length && given.every(x => x !== undefined) && tests.length >= 2 && tests.every(x => x !== undefined) && typeof given[0] !== "boolean") {
      for (const t of new Set(tests)) if (t !== start && !given.includes(t)) say(`${v} is compared with ${JSON.stringify(t)}, and nothing ever makes it that`, line(tree), `set ${v} to ${JSON.stringify(t)} somewhere, or correct the word`);
      for (const g of new Set(given)) if (!tests.includes(g) && typeof g === "string") say(`${v} becomes ${JSON.stringify(g)}, and no line knows that state, so there may be no way out of it`, line(later.find(([, a]) => leaves(a.right).map(constant).includes(g))[0].node), `use one of ${[...new Set(tests)].map(x => JSON.stringify(x)).join(", ")}`);
    }
    if (!later.length && typeof start === "boolean" && reads.length && v !== v.toUpperCase() && (!fields[v] || access(v) === "initializeOnly") && !fields[v]) say(`${v} starts as ${start}, is asked about, and never changes`, line(reads[0].node), `set ${v} when the state changes`);
    // A door that locks itself: the guard is set behind it and never cleared.
    if (typeof start === "boolean" && later.length && given.every(x => x === !start) || later.length && typeof start === "boolean" && later.every(([u, a]) => constant(a.right) === !start || a.right && a.right.type === "Identifier" && u.up.some(p => p.type === "IfStatement" && p.test.type === "Identifier" && p.test.name === a.right.name) && !start)) {
      const calls = g => { const r = new Set(), go = h => { if (!h || r.has(h)) return; r.add(h); visit(h.body, n => { if (n.type === "CallExpression" && n.callee.type === "Identifier") go(functions.get(n.callee.name)); }); }; go(g); return r; };
      for (const u of reads) { const test = u.up.find(p => p.type === "IfStatement" && p.test && (p.test === u.node || p.test.type === "UnaryExpression" && p.test.argument === u.node)); const home = u.up.find(isFunction); if (!test || !home) continue; const reach = calls(home);
        if (later.some(([s]) => reach.has(s.up.filter(isFunction)[0]))) say(`once ${v} is ${!start}, nothing makes it ${start} again, and it bars its own way`, line(u.node), `set ${v} back to ${start} when the work is done`); } }
  }
  // Numbers that start as nothing.
  for (const [v, d] of top.names) if (d && d.type === "VariableDeclarator" && !d.init) { const mine = uses.filter(u => u.name === v && u.home === top); const first = mine.find(u => { const p = u.up[u.up.length - 1]; return p.type === "UpdateExpression" || p.type === "AssignmentExpression" && p.left === u.node && p.operator !== "="; });
    if (first && !mine.some(u => { const a = assignment(u); return a && a.operator === "="; })) say(`${v} has no first value, so counting with it gives NaN`, line(d), `write var ${v} = 0`, true); }
  // Writing to other nodes needs directOutput.
  if (!script.directOutput) for (const u of uses) if (field(u) && /^[SM]FNode$/.test(fields[field(u)].type)) { let n = u.node, k = u.up.length - 1; while (k >= 0 && u.up[k].type === "MemberExpression" && u.up[k].object === n) n = u.up[k--]; const p = u.up[k];
    if (n !== u.node && p && (p.type === "AssignmentExpression" && p.left === n || p.type === "UpdateExpression")) say(`it writes into the node that ${u.name} holds, and directOutput is not true: a browser that follows the standard may ignore that`, line(u.node), "write directOutput='true' on the Script"); }
  return out;
}
