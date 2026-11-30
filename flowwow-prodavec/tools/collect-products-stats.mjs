#!/usr/bin/env node
// Статистика по конкретным товарам Flowwow: число оценок о товаре, добавления в подборки, состав.
// Источник — HTML публичной страницы товара, читается из контекста управляемого Chrome.
// Только чтение, пауза 1,2 с между страницами.
//
//   node tools/collect-products-stats.mjs --in=results/konkurenty/spisok.json --out=results/konkurenty/tovary-stats.json
//
// --in: JSON вида [{ "link": "...", "name": "...", "price": 1234 }]

const CDP = process.env.CDP_URL || "http://127.0.0.1:9224";
const arg = (name, def) => {
  const a = process.argv.find((x) => x.startsWith(`--${name}=`));
  return a ? a.split("=").slice(1).join("=") : def;
};
const inFile = arg("in");
const outFile = arg("out");
const pauseMs = Number(arg("pause", 1200));
if (!inFile || !outFile) {
  console.error("нужно: --in=...json --out=...json [--pause=1200]");
  process.exit(2);
}

const fs = await import("node:fs");
const path = await import("node:path");
const list = JSON.parse(fs.readFileSync(inFile, "utf8"));

const targets = await (await fetch(`${CDP}/json/list`)).json();
const tab = targets.find((t) => t.type === "page" && t.url.includes("flowwow.com")) || targets.find((t) => t.type === "page");
if (!tab) {
  console.error("нет вкладок в Chrome — запусти tools/chrome-open.sh");
  process.exit(1);
}

const ws = new WebSocket(tab.webSocketDebuggerUrl);
let id = 0;
const pending = new Map();
const send = (method, params = {}) =>
  new Promise((res, rej) => {
    const mid = ++id;
    pending.set(mid, { res, rej });
    ws.send(JSON.stringify({ id: mid, method, params }));
  });
await new Promise((res, rej) => {
  ws.onopen = res;
  ws.onerror = rej;
});
ws.onmessage = (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.id && pending.has(msg.id)) {
    const { res, rej } = pending.get(msg.id);
    pending.delete(msg.id);
    msg.error ? rej(new Error(msg.error.message)) : res(msg.result);
  }
};
const evaluate = async (expression) => {
  const r = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.text || "ошибка выполнения");
  return r.result?.value;
};

const EXTRACT_JS = (url) => `(async()=>{
  const r=await fetch(${JSON.stringify(url)},{credentials:"include"});
  const t=await r.text();
  if(!r.ok) return JSON.stringify({status:r.status});
  const num=(re)=>{const m=t.match(re);return m?Number(String(m[1]).replace(/\\s/g,"")):null;};
  const mJson=t.match(/"ratingCount":(\\d+)/);
  const mVis=t.match(/(\\d+)\\s*оцен[а-я]*/i);
  const rates=mJson?Number(mJson[1]):null;
  const ratesSrc=mJson?"JSON-LD ratingCount":"нет";
  const shopReviews=mVis?Number(mVis[1]):null;
  const collections=num(/(\\d+)\\s*человек[а-я]*\\s*добавил/i);
  const title=(t.match(/<h1[^>]*>([\\s\\S]{0,300}?)<\\/h1>/i)||[])[1]?.replace(/<[^>]+>/g," ").replace(/\\s+/g," ").trim()||null;
  let sostav=null;
  const si=t.indexOf("Состав");
  if(si>-1){
    const chunk=t.slice(si, si+3000).replace(/<[^>]+>/g,"\\n").replace(/\\s*\\n\\s*/g,"\\n");
    const items=[...chunk.matchAll(/([А-ЯЁA-Z][А-Яа-яЁёA-Za-z \\-]{2,30})\\s*[-—]\\s*(\\d+)\\s*шт/g)].map(m=>m[1].trim()+" "+m[2]+" шт.");
    if(items.length) sostav=[...new Set(items)].slice(0,12).join("; ");
  }
  return JSON.stringify({status:r.status,rates,ratesSrc,shopReviews,collections,title,sostav});
})()`;

const results = [];
try {
  for (let i = 0; i < list.length; i++) {
    const p = list[i];
    const url = `https://flowwow.com${p.link}`;
    let data;
    try {
      data = JSON.parse(await evaluate(EXTRACT_JS(url)));
    } catch (e) {
      data = { error: e.message };
    }
    results.push({ ...p, ...data });
    if ((i + 1) % 10 === 0) console.log(`обработано ${i + 1} из ${list.length}`);
    await new Promise((r) => setTimeout(r, pauseMs));
  }
  fs.mkdirSync(path.dirname(outFile), { recursive: true });
  fs.writeFileSync(outFile, JSON.stringify({ collectedAt: new Date().toISOString(), count: results.length, items: results }, null, 1));
  console.log(`готово: ${results.length} товаров → ${outFile}`);
} catch (e) {
  console.error("ошибка:", e.message);
  process.exitCode = 1;
} finally {
  ws.close();
}
