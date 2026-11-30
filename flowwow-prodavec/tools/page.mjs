#!/usr/bin/env node
// Открыть страницу в управляемом Chrome (CDP 9224) и прочитать содержимое.
// Только чтение: навигация + сбор текста и ссылок. Ничего не публикует.
//
//   node tools/page.mjs <url> [--wait=9000] [--text=2000] [--links] [--cards]
//
// --links  — все ссылки страницы
// --cards  — текст карточек товаров (ссылки вида /<slug> с ценой)

const CDP = process.env.CDP_URL || "http://127.0.0.1:9224";
const url = process.argv[2];
const arg = (name, def) => {
  const a = process.argv.find((x) => x.startsWith(`--${name}=`));
  return a ? a.split("=")[1] : def;
};
const wait = Number(arg("wait", 9000));
const textLen = Number(arg("text", 2000));
const wantLinks = process.argv.includes("--links");
const wantCards = process.argv.includes("--cards");

if (!url) {
  console.error("нужен URL: node tools/page.mjs <url> [--wait=9000] [--text=2000] [--links] [--cards]");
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

const rule = (p) => (p + "=").repeat(60);

try {
  await send("Page.enable");
  await send("Page.navigate", { url });
  await new Promise((r) => setTimeout(r, wait));

  const info = JSON.parse(
    await evaluate(
      `JSON.stringify({url:location.href,title:document.title,text:document.body.innerText})`
    )
  );
  console.log(rule("="));
  console.log("URL:", info.url);
  console.log("TITLE:", info.title);
  console.log(rule("-"));
  console.log(info.text.slice(0, textLen));

  if (wantLinks) {
    const links = JSON.parse(
      await evaluate(`JSON.stringify([...document.querySelectorAll("a[href]")].map(a=>a.getAttribute("href")))`)
    );
    const uniq = [...new Set(links)];
    console.log(rule("-"));
    console.log(`ССЫЛКИ (${uniq.length}):`);
    for (const l of uniq.slice(0, 120)) console.log(l);
  }

  if (wantCards) {
    const cards = JSON.parse(
      await evaluate(`JSON.stringify([...document.querySelectorAll('a[href]')]
        .map(a=>{const t=(a.innerText||"").trim();return {href:a.getAttribute("href"),text:t};})
        .filter(x=>x.text.length>10 && /\\d/.test(x.text) && !x.href.startsWith("http"))
        .slice(0,60))`)
    );
    console.log(rule("-"));
    console.log(`КАРТОЧКИ (${cards.length}):`);
    for (const c of cards) console.log(JSON.stringify(c));
  }
} catch (e) {
  console.error("ошибка:", e.message);
  process.exitCode = 1;
} finally {
  ws.close();
}
