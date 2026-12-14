#!/usr/bin/env node
/* Headless-Edge CDP smoke test for the bilingual archive page.
   Needs an Edge/Chrome started with --remote-debugging-port=9333 and the page
   served at http://127.0.0.1:8741/. No camera or serial port is touched. */
"use strict";
const assert = require("assert");
const PORT = Number(process.env.CDP_PORT || 9333), URL_ = process.env.S9_URL || "http://127.0.0.1:8741/";
(async () => {
  const list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
  const page = list.find(t => t.type === "page");
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let seq = 0; const pending = new Map(), waiters = [];
  ws.onmessage = ev => { const m = JSON.parse(ev.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } else if (m.method) waiters.filter(w => w.method === m.method).forEach(w => { w.resolve(m.params); waiters.splice(waiters.indexOf(w), 1); }); };
  await new Promise(res => ws.onopen = res);
  const send = (method, params) => new Promise(res => { const id = ++seq; pending.set(id, res); ws.send(JSON.stringify({ id, method, params: params || {} })); });
  const once = (method, ms) => new Promise((resolve, reject) => { const w = { method, resolve }; waiters.push(w); setTimeout(() => reject(new Error("timeout " + method)), ms || 15000); });
  const evalJs = async expr => { const r = await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true }); if (r.result.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails)); return r.result.result.value; };
  await send("Runtime.enable"); await send("Page.enable");
  const loaded = once("Page.loadEventFired");
  await send("Page.navigate", { url: URL_ });
  await loaded; await new Promise(r => setTimeout(r, 600));
  const zh = JSON.parse(await evalJs(`JSON.stringify({h1:document.querySelector('h1').textContent,lang:document.documentElement.lang,mods:document.querySelectorAll('.module').length,fn:[...document.querySelectorAll('.module[data-cat="function"]')].length,vd:[...document.querySelectorAll('.module[data-cat="video"]')].length,btn:document.getElementById('btnLang').textContent,body:document.body.innerText,log:document.querySelectorAll('.log-line').length})`));
  console.log("ZH:", zh.h1, "| lang", zh.lang, "| modules", zh.mods, "fn", zh.fn, "video", zh.vd, "| button", zh.btn);
  assert.strictEqual(zh.mods, 25); assert.strictEqual(zh.fn, 11); assert.strictEqual(zh.vd, 14);
  await evalJs(`document.getElementById('btnLang').click()`); await new Promise(r => setTimeout(r, 300));
  const en = JSON.parse(await evalJs(`JSON.stringify({h1:document.querySelector('h1').textContent,lang:document.documentElement.lang,mods:document.querySelectorAll('.module').length,btn:document.getElementById('btnLang').textContent,body:document.body.innerText})`));
  console.log("EN:", en.h1, "| lang", en.lang, "| modules", en.mods, "| button", en.btn, "| st", JSON.stringify(en.store));
  assert.notStrictEqual(en.h1, zh.h1); assert(en.lang.startsWith("en")); assert.strictEqual(en.mods, 25);
  await evalJs(`document.getElementById('btnLang').click()`); await new Promise(r => setTimeout(r, 300));
  const back = JSON.parse(await evalJs(`JSON.stringify({h1:document.querySelector('h1').textContent,lang:document.documentElement.lang,headings:[...document.querySelectorAll('.module [data-lang]')].slice(0,3).map(e=>e.textContent),hasZh:document.body.innerText.includes('效果自观'),hasRaw:document.body.innerText.includes('14-bit RAW 静态读出')})`));
  console.log("back:", JSON.stringify(back));
  assert.strictEqual(back.lang, "zh-CN"); assert(back.hasZh);
  // open every details element and confirm each install button has a generated plan
  const plans = JSON.parse(await evalJs(`JSON.stringify([...document.querySelectorAll('.module')].map(m=>{const b=m.querySelector('.btnInstall');return [m.dataset.id,!!b,m.querySelectorAll('details tbody tr').length];}))`));
  assert(plans.every(p => p[1] && p[2] > 0), "every module needs an install button and a visible plan");
  console.log("module rows:", plans.map(p => p.join(":")).join(" "));
  console.log("BROWSER OK");
  ws.close(); process.exit(0);
})().catch(e => { console.error("BROWSER FAIL", e.message); process.exit(1); });
