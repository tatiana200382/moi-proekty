#!/usr/bin/env node
// Сборка наглядных карточек: HTML → PNG через управляемый Chrome.
// Только чтение каталога и локальная отрисовка; ничего не публикует.
//
//   node tools/kartochki-render.mjs
//
// На выходе: results/kartochki/*.png — карточки по одной + два листа (новые и убыточные).

import fs from "node:fs";
import path from "node:path";
import os from "node:os";

const CDP = process.env.CDP_URL || "http://127.0.0.1:9224";
const OUT = "results/kartochki";
fs.mkdirSync(OUT, { recursive: true });

const payout = (p) => Math.round(p * 0.7432 - 336);
const cost55 = (p) => Math.round(p * 0.55);

const NEW = [
  {
    n: "Букет из 15 роз 50 см — классика в крафте",
    price: 3490,
    comp: "роза 50 см — 15 шт., эвкалипт — 2 ветки, крафт, атласная лента",
    size: "35×55 см",
    weight: "",
    stock: "5 шт.",
    cat: "Монобукеты",
    photo: "https://content2.flowwow-images.com/data/flowers/524x524/34/1795685539_33756834.jpg",
    ref: "референс рынка: FLOVERY, 3 990 ₽",
  },
  {
    n: "Гортензия в крафте — объёмный букет, 60 см",
    price: 4900,
    comp: "гортензия — 1 шт. (соцветие 20–25 см), эвкалипт — 3 ветки",
    size: "35×60 см",
    weight: "",
    stock: "4 шт.",
    cat: "Монобукеты",
    photo: "https://content2.flowwow-images.com/data/flowers/524x524/91/1793220879_85727691.jpg",
    ref: "референс рынка: Чувства, 4 998 ₽ (с хризантемой)",
  },
  {
    n: "Букет из 15 веток эустомы — нежный и стойкий",
    price: 5900,
    comp: "эустома — 15 веток (по 2–3 бутона), эвкалипт — 3 ветки",
    size: "40×60 см",
    weight: "",
    stock: "3 шт.",
    cat: "Монобукеты",
    photo: "https://content2.flowwow-images.com/data/flowers/524x524/95/1795899929_66383695.jpg",
    ref: "референс рынка: Чувства, 8 050 ₽ (с хризантемой)",
  },
  {
    n: "Цветы в шляпной коробке — микс, 25×25 см",
    price: 3990,
    comp: "хризантема кустовая — 3 ветки, эустома — 3 ветки, гортензия — 1 шт., эвкалипт — 2 ветки",
    size: "25×25×20 см",
    weight: "",
    stock: "6 шт.",
    cat: "Цветы в коробке",
    photo: "https://content2.flowwow-images.com/data/flowers/524x524/77/1795946011_10033677.jpg",
    ref: "референс рынка: ВОфлора, 4 465 ₽",
  },
  {
    n: "Стабилизированная роза в стекле — подарок без ухода",
    price: 5900,
    comp: "роза стабилизированная — 1 шт., стеклянная колба с крышкой, подставка",
    size: "12×22 см",
    weight: "",
    stock: "3 шт.",
    cat: "Сухоцветы и стабилизированные",
    photo: "https://content2.flowwow-images.com/data/flowers/524x524/81/1771578069_54128581.jpg",
    ref: "референс рынка: «Букеты из неувядающих цветов», 6 800 ₽",
  },
];

const LOSS = [
  { n: "Мягкая игрушка, Мишка розовый", price: 1500, photo: "https://content2.flowwow-images.com/data/flowers/524x524/99/1787726919_73309499.jpg" },
  { n: "Мягкая игрушка, Овечка", price: 1500, photo: "https://content2.flowwow-images.com/data/flowers/524x524/72/1793092091_21060172.jpg" },
  { n: "Белая керамическая ваза", price: 1550, photo: "https://content2.flowwow-images.com/data/flowers/524x524/05/1776413120_53790805.jpg" },
  { n: "Аглаонема", price: 1600, photo: "https://content2.flowwow-images.com/data/flowers/524x524/41/1794473799_99948541.jpg" },
  { n: "Стильная ваза для цветов", price: 1700, photo: "https://content2.flowwow-images.com/data/flowers/524x524/25/1770190993_81322525.jpg" },
];

const DESC = {
  "Букет из 15 роз 50 см — классика в крафте":
    "Пятнадцать роз — это уже не маленький знак внимания, а букет, который держат двумя руками. Повод искать не нужно: день рождения, пятница, «просто потому что». Состав: роза 50 см — 15 шт., эвкалипт — 2 ветки, крафт и атласная лента. Размер с упаковкой: 35×55 см. В каждый заказ кладём открытку с вашим текстом, памятку по уходу и удобрение для цветов. Перед отправкой присылаем фото букета. Доставляем по Санкт-Петербургу в день заказа, самовывоз — улица Белышева, 5/6. Закажите — соберём и привезём к нужному времени.",
  "Гортензия в крафте — объёмный букет, 60 см":
    "Одна крупная гортензия держит внимание лучше десяти роз: плотные соцветия размером с ладонь, мягкий объём, никакого пафоса. Такой букет выбирают, когда хотят удивить не количеством, а вкусом. Состав: гортензия — 1 шт., соцветие 20–25 см; эвкалипт — 3 ветки; крафт и лента. Размер с упаковкой: 35×60 см. Гортензия пьёт много воды — в памятке рассказываем, как продлить ей жизнь. Открытка с вашим текстом и фото букета до отправки — в каждом заказе. Доставка по Санкт-Петербургу в день заказа, самовывоз — улица Белышева, 5/6. Выберите время — привезём букет к нему.",
  "Букет из 15 веток эустомы — нежный и стойкий":
    "Эустома выглядит как роза, но стоит в вазе заметно дольше и не осыпается на скатерть. Пятнадцать веток дают пышный объём — букет кажется вдвое больше, чем стоит. Состав: эустома — 15 веток, в каждой 2–3 бутона; эвкалипт — 3 ветки; крафт и лента. Размер с упаковкой: 40×60 см. К букету — открытка с вашим текстом, памятка по уходу и удобрение. Фото перед отправкой присылаем в чат заказа. Доставляем по Санкт-Петербургу в день заказа, самовывоз — улица Белышева, 5/6. Оформите заказ — соберём в течение часа.",
  "Цветы в шляпной коробке — микс, 25×25 см":
    "Коробку не нужно ставить в вазу: приоткрыли крышку — и букет уже стоит. Такой формат выбирают, когда цветы дарят в офисе или на празднике, где нет времени искать воду. Состав: хризантема кустовая — 3 ветки, эустома — 3 ветки, гортензия — 1 шт., эвкалипт — 2 ветки, шляпная коробка 25 см. Размер: 25×25×20 см, цветы держатся на флористической губке. К коробке — открытка с вашим текстом и памятка: как подливать воду и держать цветы свежими. Фото перед отправкой присылаем. Доставка по Санкт-Петербургу в день заказа, самовывоз — улица Белышева, 5/6. Закажите — привезём к нужному часу.",
  "Стабилизированная роза в стекле — подарок без ухода":
    "Роза в стекле не требует воды и не вянет: она стоит месяцами и выглядит как в день покупки. Хороший вариант, когда цветы дарят далеко или надолго — например, на работе или в другом городе. Состав: стабилизированная роза — 1 шт., стеклянная колба с крышкой, декоративная подставка. Размер: 12×22 см. Стабилизация — это настоящий цветок, обработанный раствором: он сохраняет форму и цвет, но не любит прямое солнце и влажность. Памятка — в коробке. Доставка по Санкт-Петербургу в день заказа, самовывоз — улица Белышева, 5/6. Выберите цвет розы — соберём и привезём.",
};

const rub = (n) => n.toLocaleString("ru-RU") + " ₽";
const CSS = `
  *{box-sizing:border-box;margin:0;padding:0}
  body{font-family:-apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif;background:#fff;color:#111;
       -webkit-font-smoothing:antialiased}
  .page{width:100%;background:#fff}
  .photo{position:relative;overflow:hidden;background:#f3f3f3;border-radius:20px}
  .photo img{width:100%;height:100%;object-fit:cover;display:block}
  .badge{position:absolute;left:16px;top:16px;background:rgba(17,17,17,.82);color:#fff;font-size:18px;
         font-weight:600;letter-spacing:.04em;padding:8px 14px;border-radius:10px}
  .name{font-weight:700;line-height:1.22}
  .price{font-weight:800;letter-spacing:-.02em;white-space:nowrap}
  .muted{color:#7a7a7a}
  .chip{display:inline-block;font-weight:600;border-radius:12px;padding:8px 14px}
  .chip.good{background:#e8f6ec;color:#186b34}
  .chip.bad{background:#fdeaea;color:#a01616}
  .divider{height:1px;background:#ececec}
`;

function oneCard(c, i) {
  const m = payout(c.price) - cost55(c.price);
  return `<div style="width:1200px;padding:50px;background:#fff">
    <div class="photo" style="width:1100px;height:1100px">
      <img src="${c.photo}" alt="">
      <div class="badge">ЧЕРНОВИК · не опубликовано</div>
    </div>
    <div class="name" style="font-size:44px;margin-top:30px;max-width:1100px">${c.n}</div>
    <div style="display:flex;align-items:baseline;gap:24px;margin-top:22px">
      <div class="price" style="font-size:76px">${rub(c.price)}</div>
      <div class="chip good" style="font-size:26px">маржа +${m} ₽</div>
      <div class="muted" style="font-size:24px;margin-left:auto">№ ${i + 1} из 5</div>
    </div>
    <div class="divider" style="margin:30px 0"></div>
    <table style="width:100%;font-size:26px;line-height:1.5">
      <tr><td class="muted" style="width:230px;padding:8px 0">Состав</td><td>${c.comp}</td></tr>
      <tr><td class="muted" style="padding:8px 0">Размер</td><td>${c.size}</td></tr>
      <tr><td class="muted" style="padding:8px 0">Вес</td><td>${c.weight} <span class="muted">данных нет — замерить на весах</span></td></tr>
      <tr><td class="muted" style="padding:8px 0">Остаток</td><td>${c.stock}</td></tr>
      <tr><td class="muted" style="padding:8px 0">Категория</td><td>${c.cat}</td></tr>
      <tr><td class="muted" style="padding:8px 0">Экономика</td><td>выплата ${rub(payout(c.price))} · себестоимость ${rub(cost55(c.price))} (55%)</td></tr>
    </table>
    <div style="margin-top:26px;padding:26px 28px;background:#fafafa;border-radius:16px">
      <div style="font-size:20px;font-weight:700;letter-spacing:.06em;color:#8a8a8a">ОПИСАНИЕ ДЛЯ FLOWWOW</div>
      <div style="font-size:26px;line-height:1.5;margin-top:12px">${DESC[c.n]}</div>
      <div style="font-size:20px;color:#9a9a9a;margin-top:14px">${DESC[c.n].length} знаков · норма 400–700</div>
    </div>
    <div style="margin-top:24px;font-size:22px;color:#8a8a8a">Фото: ${c.ref}. Для публикации нужен свой кадр 1:1, 1200×1200, без водяного знака.</div>
  </div>`;
}

function sheetNew() {
  const cols = NEW.map((c, i) => {
    const m = payout(c.price) - cost55(c.price);
    return `<div style="width:430px">
      <div class="photo" style="width:430px;height:430px;border-radius:16px"><img src="${c.photo}" alt=""></div>
      <div class="name" style="font-size:26px;margin-top:16px;height:96px;overflow:hidden">${c.n}</div>
      <div style="display:flex;align-items:baseline;gap:12px;margin-top:10px">
        <div class="price" style="font-size:38px">${rub(c.price)}</div>
        <div class="chip good" style="font-size:20px;padding:6px 10px">+${m} ₽</div>
      </div>
      <div class="muted" style="font-size:19px;margin-top:8px">${c.size} · остаток ${c.stock}</div>
    </div>`;
  });
  return `<div class="page" style="width:2400px;padding:60px 50px 40px">
    <div style="font-size:46px;font-weight:800">Пять карточек под матрицу</div>
    <div class="muted" style="font-size:24px;margin-top:10px">Черновик 30.11.2026 · фото — референсы рынка, нужны свои кадры · маржа при себестоимости 55% и тарифе «Полный»</div>
    <div style="display:flex;gap:28px;margin-top:40px">${cols.join("")}</div>
    <div class="divider" style="margin:40px 0 20px"></div>
    <div class="muted" style="font-size:21px">Цены взяты из медиан СПб: розы 4 350 ₽, гортензия 5 040 ₽, эустома 6 150 ₽, шляпная коробка 4 465 ₽, стабилизированные композиции 5 650–13 585 ₽.</div>
  </div>`;
}

function sheetLoss() {
  const cols = LOSS.map((c) => {
    const p = payout(c.price);
    const k = cost55(c.price);
    return `<div style="width:430px">
      <div class="photo" style="width:430px;height:430px;border-radius:16px"><img src="${c.photo}" alt=""></div>
      <div class="name" style="font-size:26px;margin-top:16px;height:70px;overflow:hidden">${c.n}</div>
      <div style="display:flex;align-items:baseline;gap:12px;margin-top:8px">
        <div class="price" style="font-size:38px">${rub(c.price)}</div>
        <div class="chip bad" style="font-size:22px;padding:6px 12px">${p - k} ₽</div>
      </div>
      <div class="muted" style="font-size:19px;margin-top:8px;line-height:1.45">выплата ${rub(p)}<br>закупка ${rub(k)} (55%)</div>
    </div>`;
  });
  return `<div class="page" style="width:2400px;padding:60px 50px 40px">
    <div style="font-size:46px;font-weight:800">В минус: пять карточек из 66</div>
    <div class="muted" style="font-size:24px;margin-top:10px">Пакет доставки 336 ₽ — фиксированный: на букете за 4 000 ₽ это 8%, на игрушке за 1 500 ₽ — 22%</div>
    <div style="display:flex;gap:28px;margin-top:40px">${cols.join("")}</div>
    <div class="divider" style="margin:40px 0 20px"></div>
    <div class="muted" style="font-size:21px">Выплата = цена × 0,7432 − 336 ₽. Закупка игрушек, ваз и растений мне неизвестна — принята 55%, как ориентир для цветов.</div>
  </div>`;
}

fs.writeFileSync(path.join(OUT, "card-1.html"), `<html><head><meta charset="utf-8"><style>${CSS}</style></head><body>${NEW.map(oneCard).join("")}</body></html>`);
for (let i = 0; i < NEW.length; i++) {
  fs.writeFileSync(path.join(OUT, `card-${i + 1}.html`), `<html><head><meta charset="utf-8"><style>${CSS}</style></head><body>${oneCard(NEW[i], i)}</body></html>`);
}
fs.writeFileSync(path.join(OUT, "sheet-new.html"), `<html><head><meta charset="utf-8"><style>${CSS}</style></head><body>${sheetNew()}</body></html>`);
fs.writeFileSync(path.join(OUT, "sheet-loss.html"), `<html><head><meta charset="utf-8"><style>${CSS}</style></head><body>${sheetLoss()}</body></html>`);

async function render(htmlFile, width, height, outFile) {
  const abs = "file://" + path.resolve(htmlFile);
  const r = await fetch(`${CDP}/json/new?${encodeURIComponent(abs)}`, { method: "PUT" });
  const tab = await r.json();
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
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) {
      const { res, rej } = pending.get(m.id);
      pending.delete(m.id);
      m.error ? rej(new Error(m.error.message)) : res(m.result);
    }
  };
  try {
    await send("Page.enable");
    await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
    await new Promise((res) => setTimeout(res, 2500));
    // ждём загрузку картинок
    for (let i = 0; i < 20; i++) {
      const st = await send("Runtime.evaluate", {
        expression: `JSON.stringify({done:[...document.images].every(i=>i.complete&&i.naturalWidth>0)})`,
        returnByValue: true,
      });
      if (JSON.parse(st.result.value).done) break;
      await new Promise((res) => setTimeout(res, 500));
    }
    await new Promise((res) => setTimeout(res, 600));
    const shot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true });
    fs.writeFileSync(outFile, Buffer.from(shot.data, "base64"));
    console.log("готово:", outFile);
  } finally {
    ws.close();
    await fetch(`${CDP}/json/close/${tab.id}`);
  }
}

await render(path.join(OUT, "sheet-new.html"), 2400, 1000, path.join(OUT, "sheet-new.png"));
await render(path.join(OUT, "sheet-loss.html"), 2400, 950, path.join(OUT, "sheet-loss.png"));
for (let i = 0; i < NEW.length; i++) {
  await render(path.join(OUT, `card-${i + 1}.html`), 1200, 1700, path.join(OUT, `card-${i + 1}.png`));
}
console.log(`смотреть: ${OUT}/sheet-new.png, ${OUT}/sheet-loss.png`);
