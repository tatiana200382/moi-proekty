#!/usr/bin/env node
// Сбор карточек товаров из каталога Flowwow (город SPD) через управляемый Chrome.
// Только чтение публичных страниц: навигация, прокрутка, разбор DOM.
//
//   node tools/collect-catalog.mjs --url="https://flowwow.com/sankt-peterburg/all-products/" \
//        --out=results/konkurenty/katalog-vse.json --scrolls=6 --pause=3000
//
// Пауза между прокрутками — как у человека (PRAVILA-ANTI-BAN: 3–10 секунд).

import fs from "node:fs";
import path from "node:path";

const CDP = process.env.CDP_URL || "http://127.0.0.1:9224";
const arg = (name, def) => {
  const a = process.argv.find((x) => x.startsWith(`--${name}=`));
  return a ? a.split("=").slice(1).join("=") : def;
};

const url = arg("url");
const out = arg("out");
const scrolls = Number(arg("scrolls", 6));
const pause = Number(arg("pause", 3000));

if (!url || !out) {
  console.error('нужно: --url="https://..." --out=results/konkurenty/file.json [--scrolls=6] [--pause=3000]');
  process.exit(2);
}

const list = await (await fetch(`${CDP}/json/list`)).json();
const tab = list.find((t) => t.type === "page" && t.url.includes("flowwow.com")) || list.find((t) => t.type === "page");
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

const EXTRACT = `JSON.stringify([...document.querySelectorAll("a.product-card")].map(c=>({
  href: c.getAttribute("href"),
  name: (c.querySelector(".name")?.innerText || "").replace(/\\s+/g," ").trim(),
  rating: (c.querySelector(".reviews-rating")?.innerText || "").trim(),
  reviews: (c.querySelector(".reviews-count")?.innerText || "").trim(),
  price: (c.querySelector(".price")?.innerText || "").replace(/\\s+/g," ").trim(),
  oldPrice: (c.querySelector(".old-price")?.innerText || "").replace(/\\s+/g," ").trim(),
  discount: (c.querySelector(".badge-discount-percent-value")?.innerText || "").trim()
})))`;

try {
  await send("Page.enable");
  await send("Page.navigate", { url });
  await new Promise((r) => setTimeout(r, 7000));

  for (let i = 0; i < scrolls; i++) {
    await evaluate("window.scrollTo(0, document.body.scrollHeight)");
    await new Promise((r) => setTimeout(r, pause));
  }
  await evaluate("window.scrollTo(0, 0)");
  await new Promise((r) => setTimeout(r, 1000));

  const cards = JSON.parse(await evaluate(EXTRACT));
  const seen = new Map();
  for (const c of cards) if (c.href && !seen.has(c.href)) seen.set(c.href, c);
  const items = [...seen.values()];

  const dir = path.dirname(out);
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(out, JSON.stringify({ url, collectedAt: new Date().toISOString(), count: items.length, items }, null, 1));

  const parse = (s) => {
    const t = s.replace(/\s|₽/g, "");
    if (/тыс/.test(t)) return Math.round(parseFloat(t) * 1000);
    if (/млн/.test(t)) return Math.round(parseFloat(t) * 1e6);
    const n = parseInt(t.replace(/[^\d]/g, ""), 10);
    return Number.isFinite(n) ? n : 0;
  };
  items.sort((a, b) => parse(b.reviews) - parse(a.reviews));
  console.log(`собрано ${items.length} карточек → ${out}`);
  console.log("топ-10 по отзывам:");
  for (const c of items.slice(0, 10)) {
    console.log(` ${c.reviews.padEnd(8)} ${c.price.padEnd(12)} ${c.name.slice(0, 60)}`);
  }
} catch (e) {
  console.error("ошибка:", e.message);
  process.exitCode = 1;
} finally {
  ws.close();
}
