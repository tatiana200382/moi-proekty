#!/usr/bin/env node
// Сбор числа оценок по товарам СПб: страница товара → «N оценок о товаре» + «N человек добавили».
// Только чтение публичных страниц, пауза между запросами — как при обычном просмотре.
//
//   node tools/collect-ratings.mjs --in=results/konkurenty/spisok-1000.json \
//        --out=results/konkurenty/ocenki-tovarov.json --pause=900
//
// Останавливается сам, если площадка начала отдавать не-200.

import fs from "node:fs";
import path from "node:path";

const CDP = process.env.CDP_URL || "http://127.0.0.1:9224";
const arg = (name, def) => {
  const a = process.argv.find((x) => x.startsWith(`--${name}=`));
  return a ? a.split("=").slice(1).join("=") : def;
};
const inFile = arg("in");
const outFile = arg("out");
const pause = Number(arg("pause", 900));
const limit = Number(arg("limit", 0));

if (!inFile || !outFile) {
  console.error("нужно: --in=...json --out=...json [--pause=900]");
  process.exit(2);
}

const input = JSON.parse(fs.readFileSync(inFile, "utf8"));
const list = (limit ? input.slice(0, limit) : input);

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

const FETCH = (url) => `(async()=>{
  const r=await fetch(${JSON.stringify(url)},{credentials:"include"});
  const t=await r.text();
  if(!r.ok) return JSON.stringify({status:r.status});
  if(/^\\s*Forbidden/m.test(t.slice(0,200))) return JSON.stringify({status:403,forbidden:true});
  const num=(re)=>{const m=t.match(re);return m?Number(String(m[1]).replace(/[\\s\\u00a0]/g,"")):null;};
  const ratings=num(/(\\d[\\d\\s\\u00a0]*)\\s*оцен[а-я]*\\s*о товаре/i);
  const reviews=num(/(\\d[\\d\\s\\u00a0]*)\\s*отзыв[а-я]*\\s*о товаре/i);
  const collections=num(/(\\d[\\d\\s\\u00a0]*)\\s*человек[а-я]*\\s*добавил/i);
  const shopReviews=num(/отзывы\\s*\\(\\s*(\\d[\\d\\s\\u00a0]*)\\s*\\)/i);
  const title=(t.match(/<h1[^>]*>([\\s\\S]{0,300}?)<\\/h1>/i)||[])[1]?.replace(/<[^>]+>/g," ").replace(/\\s+/g," ").trim()||null;
  return JSON.stringify({status:r.status,ratings,reviews,collections,shopReviews,title});
})()`;

const results = [];
let stop = false;
try {
  for (let i = 0; i < list.length && !stop; i++) {
    const p = list[i];
    const url = `https://flowwow.com${p.link.startsWith("/") ? p.link : "/flowers/" + p.link + "/"}`;
    let d;
    try {
      d = JSON.parse(await evaluate(FETCH(url)));
    } catch (e) {
      d = { error: e.message };
    }
    if (d.status === 403 || d.forbidden) {
      console.error(`\nБЛОКИРОВКА на ${i + 1}-м товаре — останавливаюсь`);
      stop = true;
      break;
    }
    results.push({ ...p, ...d });
    if ((i + 1) % 50 === 0) {
      const rated = results.filter((r) => typeof r.ratings === "number").length;
      console.log(`${i + 1} из ${list.length} · с оценками: ${rated}`);
    }
    await new Promise((r) => setTimeout(r, pause));
  }

  fs.mkdirSync(path.dirname(outFile), { recursive: true });
  fs.writeFileSync(
    outFile,
    JSON.stringify({ collectedAt: new Date().toISOString(), total: results.length, stopped: stop, items: results }, null, 1)
  );
  const rated = results.filter((r) => typeof r.ratings === "number");
  console.log(`\nготово: ${results.length} страниц, из них с оценками ${rated.length} → ${outFile}`);
  if (rated.length) {
    rated.sort((a, b) => b.ratings - a.ratings);
    for (const r of rated.slice(0, 10)) console.log(` ${String(r.ratings).padStart(4)} | ${String(r.price ?? "").padStart(5)} ₽ | ${(r.name || r.title || "").slice(0, 55)}`);
  }
} catch (e) {
  console.error("ошибка:", e.message);
  process.exitCode = 1;
} finally {
  ws.close();
}
