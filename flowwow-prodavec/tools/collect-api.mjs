#!/usr/bin/env node
// Сбор товаров СПб через публичный каталог Flowwow (products/search) из контекста страницы.
// Только чтение. Пауза между запросами — 1,5 с, как при обычном просмотре.
//
//   node tools/collect-api.mjs --groups="1:20,5:5,3:2" --out=results/konkurenty/api-vyborka.json
//
// groups: "<rangeGroupId>:<сколько страниц по 50>" через запятую.
// Город: 2 = Санкт-Петербург. Сортировка — как в каталоге: «Популярные» (f_shop.rating_up).

const CDP = process.env.CDP_URL || "http://127.0.0.1:9224";
const arg = (name, def) => {
  const a = process.argv.find((x) => x.startsWith(`--${name}=`));
  return a ? a.split("=").slice(1).join("=") : def;
};
const groups = (arg("groups", "1:20") || "").split(",").map((s) => s.split(":").map(Number));
const out = arg("out", "results/konkurenty/api-vyborka.json");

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

const FIELDS = [
  "id", "name", "shopName", "link", "price", "oldPrice", "discount", "reviewRating",
  "ratesCount", "ratesCountNum", "rangeGroupAlias", "rangeTypeAlias", "available_quantity",
  "isLast", "isSuperShop", "isDeliveryCurrier",
];

const page = async (group, pageNo) => {
  const prop = { range_group_ids: [group], city: 2, currency: "RUB" };
  const url =
    "https://clientweb.flowwow.com/apiuser/products/search/?property=" +
    encodeURIComponent(JSON.stringify(prop)) +
    "&filters=%7B%7D&limit=50&lang=ru&sort=f_shop.rating_up&currency=RUB&page=" +
    pageNo;
  const raw = await evaluate(`(async()=>{
    const r=await fetch(${JSON.stringify(url)},{credentials:"include"});
    if(!r.ok) return JSON.stringify({error:r.status});
    const j=await r.json();
    return JSON.stringify({total:j?.data?.total, items:j?.data?.items||[]});
  })()`);
  const data = JSON.parse(raw);
  if (data.error) throw new Error(`HTTP ${data.error} на группе ${group}, стр. ${pageNo}`);
  return {
    total: data.total,
    items: data.items.map((p) => Object.fromEntries(FIELDS.map((f) => [f, p[f] ?? null]))),
  };
};

const all = [];
try {
  for (const [group, pages] of groups) {
    let total = null;
    for (let p = 1; p <= pages; p++) {
      const { total: t, items } = await page(group, p);
      total = t;
      all.push(...items);
      console.log(`группа ${group}, стр. ${p}: ${items.length} товаров (всего в группе ${t})`);
      await new Promise((r) => setTimeout(r, 1500));
    }
    console.log(`--- группа ${group}: собрано, всего в группе ${total}`);
  }

  const fs = await import("node:fs");
  const path = await import("node:path");
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(
    out,
    JSON.stringify({ collectedAt: new Date().toISOString(), city: "Санкт-Петербург (city=2)", groups, count: all.length, items: all }, null, 1)
  );
  console.log(`\nвсего ${all.length} товаров → ${out}`);
} catch (e) {
  console.error("ошибка:", e.message);
  process.exitCode = 1;
} finally {
  ws.close();
}
