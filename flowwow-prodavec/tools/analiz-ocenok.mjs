#!/usr/bin/env node
// Анализ собранных оценок: топ товаров и агрегаты по архетипам.
//
//   node tools/analiz-ocenok.mjs --in=results/konkurenty/ocenki-tovarov.json \
//        --out=results/konkurenty/analiz-ocenok.json

import fs from "node:fs";

const arg = (name, def) => {
  const a = process.argv.find((x) => x.startsWith(`--${name}=`));
  return a ? a.split("=").slice(1).join("=") : def;
};
const inFile = arg("in", "results/konkurenty/ocenki-tovarov.json");
const outFile = arg("out", "results/konkurenty/analiz-ocenok.json");

const data = JSON.parse(fs.readFileSync(inFile, "utf8"));
const items = data.items || [];

const K = [
  [/(бенто)/i, "бенто-торт"],
  [/(клубник)[а-я]* в шоколад/i, "клубника в шоколаде"],
  [/(шляпн)[а-я]* коробк/i, "коробка-шляпа"],
  [/(корзин)/i, "корзина"],
  [/(коробк|бокс|ящик)/i, "коробка/бокс"],
  [/(свадебн)/i, "свадебный букет"],
  [/(сухоцвет|стабилизир)/i, "сухоцветы"],
  [/(пион)/i, "пионы"],
  [/(гортенз)/i, "гортензия"],
  [/(тюльпан)/i, "тюльпаны"],
  [/(эустом)/i, "эустома"],
  [/(альстромер)/i, "альстромерии"],
  [/(хризантем)/i, "хризантемы"],
  [/(орхиде)/i, "орхидеи"],
  [/(лили)/i, "лилии"],
  [/(гвоздик)/i, "гвоздики"],
  [/(роз)/i, "розы"],
  [/(набор|подарочн)/i, "подарочный набор"],
  [/(игрушк|мишк)/i, "букет с игрушкой"],
];
const arch = (n) => {
  for (const [re, a] of K) if (re.test(n || "")) return a;
  return "смешанный авторский";
};

const rated = items.filter((x) => typeof x.ratings === "number" && x.ratings > 0);
const withCollections = items.filter((x) => typeof x.collections === "number" && x.collections > 0);

const top = [...rated].sort((a, b) => b.ratings - a.ratings);

const byArch = {};
for (const x of rated) {
  const a = arch(x.name || x.title);
  (byArch[a] ||= { arch: a, products: 0, ratings: 0, prices: [], examples: [] });
  byArch[a].products++;
  byArch[a].ratings += x.ratings;
  if (x.price) byArch[a].prices.push(x.price);
  byArch[a].examples.push({ name: x.name, ratings: x.ratings, price: x.price, shop: x.shop });
}
const archRows = Object.values(byArch)
  .map((a) => {
    const ps = a.prices.sort((x, y) => x - y);
    return {
      arch: a.arch,
      products: a.products,
      ratings: a.ratings,
      avg: Math.round(a.ratings / a.products),
      median: ps[Math.floor(ps.length / 2)] || null,
      p25: ps[Math.floor(ps.length * 0.25)] || null,
      p75: ps[Math.floor(ps.length * 0.75)] || null,
      best: a.examples.sort((x, y) => y.ratings - x.ratings)[0],
    };
  })
  .sort((a, b) => b.ratings - a.ratings);

const out = {
  collectedAt: data.collectedAt,
  scanned: items.length,
  rated: rated.length,
  shareRated: items.length ? +(rated.length / items.length).toFixed(3) : 0,
  top30: top.slice(0, 30).map((x) => ({
    name: x.name,
    shop: x.shop,
    price: x.price,
    ratings: x.ratings,
    collections: x.collections ?? null,
    arch: arch(x.name || x.title),
  })),
  archetypes: archRows,
  collectionsTop: withCollections.sort((a, b) => b.collections - a.collections).slice(0, 10).map((x) => ({
    name: x.name,
    shop: x.shop,
    price: x.price,
    collections: x.collections,
    ratings: x.ratings ?? null,
  })),
};
fs.writeFileSync(outFile, JSON.stringify(out, null, 1));

console.log(`просканировано ${out.scanned}, с оценками ${out.rated} (${Math.round(out.shareRated * 100)}%)`);
console.log("\nТОП-15 товаров по оценкам:");
for (const t of out.top30.slice(0, 15)) console.log(String(t.ratings).padStart(4), String(t.price).padStart(6), "₽ |", t.arch.padEnd(22), "|", (t.shop || "").slice(0, 16).padEnd(16), "|", t.name.slice(0, 44));
console.log("\nАрхетипы по сумме оценок:");
for (const a of archRows.slice(0, 12)) console.log(a.arch.padEnd(24), "товаров", String(a.products).padStart(3), "| оценок", String(a.ratings).padStart(5), "| медиана", String(a.median).padStart(6));
