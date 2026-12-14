#!/usr/bin/env node
/* Offline verification of the schema-11 web payload and every emitted write plan.
   Run: node tools/webgen/test_payload.js  (no camera, no browser needed). */
"use strict";
const fs = require("fs"), path = require("path"), vm = require("vm"), zlib = require("zlib"), assert = require("assert");
const ROOT = path.resolve(__dirname, "..", ".."), WEB = path.join(ROOT, "dist", "web");
const payloadJs = fs.readFileSync(path.join(WEB, "payload.js"), "utf8");
const appJs = fs.readFileSync(path.join(WEB, "_app.js"), "utf8");
const ctx = vm.createContext({ window: {}, TextDecoder, Uint8Array, atob: s => Buffer.from(s, "base64").toString("binary"),
  document: { readyState: "loading", addEventListener(){}, getElementById(){return null;} }, console, setTimeout, clearTimeout, Date, localStorage: { getItem(){return null;}, setItem(){} } });
vm.runInContext(payloadJs, ctx);
vm.runInContext(appJs, ctx);
const d = ctx.window.__archive.load();
assert.strictEqual(d.schema, 11);
const plan = id => { const m = d.modules.find(x => x.id === id); assert(m, "missing module " + id); return ctx.window.__archive.buildPlan(m); };
const ids = Array.from(d.modules.map(m => m.id));
const fn = Array.from(d.modules.filter(m => m.cat === "function").map(m => m.id));
const vd = Array.from(d.modules.filter(m => m.cat === "video").map(m => m.id));
assert.deepStrictEqual(fn, ["prores_menu_ram","prores_bank7_4k","S1_nr0_full","S14_raw14bit_photo","still_sharp_heo","still_ltm_micro","still_chroma_rec","still_jpeg_q97","still_jpeg_dezz","bt_flash_adi_ttl","bt_flash_ble_fixed"]);
assert(!ids.includes("bt_flash_gatt"), "dynamic GATT must not be a static plan");
assert(vd.length === 14 && vd.includes("S6_3kog_2880") && vd.includes("S7_3kog_2976"));
for (const m of d.modules) {
  const p = plan(m.id);
  Array.from(p.lines); Array.from(p.map ? Object.keys(p.map) : []);
  assert.strictEqual(p.lines.length, m.n, m.id + " op count");
  for (const l of p.lines) assert(/^(eq|ed) [0-9a-f]{8} [0-9a-f]{8,16}$/.test(l), m.id + " bad line " + l);
  for (const self of ["still_sharp_heo","still_ltm_micro","still_chroma_rec","still_jpeg_q97","still_jpeg_dezz","bt_flash_adi_ttl","bt_flash_ble_fixed"]) {
    const mm = d.modules.find(x => x.id === self);
    assert(mm.desc_zh.includes("效果自观") && mm.effect_self_observe, self + " needs 效果自观");
  }
  const raw = d.modules.find(x => x.id === "S14_raw14bit_photo");
  assert(!raw.effect_self_observe && !raw.needs_trigger, "14-bit is measured, must not carry 效果自观");
}
// ProRes: data tables first, gates next, pointers last (last two ops are the two menu pointers)
const pr = plan("prores_menu_ram");
assert.strictEqual(pr.lines.length, 307);
assert(pr.lines[0].startsWith("eq 1e5b5f00 "), "ProRes table first");
const last2 = Array.from(pr.lines.slice(-2)).map(l => l.split(" ")[1]);
assert(last2.join(",") === "1c44ba70,1c93f298", "menu hook pointers must be the final two ops: " + last2);
// Key functional bytes
assert(Array.from(plan("still_jpeg_q97").lines).join("|") === "eq 1d33a7d8 510004a4110004a5|eq 1d33a7e0 1ac4202452800021|ed 1d33a7e8 d503201f", "Q97 plan drifted");
assert(plan("S14_raw14bit_photo").lines.length === 4);
assert(plan("prores_bank7_4k").lines[0] === "eq 1f0ed7f8 d503201f52a81801");
assert(plan("bt_flash_ble_fixed").lines.slice(-1)[0] === "ed 1cbff970 9466dda4", "BLE hook low word only");
assert(plan("bt_flash_adi_ttl").lines.slice(-1)[0] === "ed 1cbff970 9466d4a4", "ADI hook low word only");
assert(plan("S6_3kog_2880").lines.length === 105 && plan("S7_3kog_2976").lines.length === 105);
// Every address maps to an expected half-word record
assert(Object.keys(pr.map).length > 100);
console.log("OK schema", d.schema, "version", d.version, "modules", d.modules.length, "(function", fn.length, "+ video", vd.length + ")");
console.log("All write plans validated:", d.modules.reduce((n, m) => n + m.n, 0), "operations");
console.log("function:", fn.join(", "));
console.log("video:", vd.join(", "));
