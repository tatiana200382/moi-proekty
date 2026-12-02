#!/usr/bin/env python3
"""Разбор HTML-выгрузки Telegram Desktop в таблицу клиентов.

Проверяет личные чаты по контексту входящих сообщений:
заказ, оплата, доставка, цветы, повод. Группы, каналы, работа и
поставщики исключаются. Телефон берётся из контактов или из сообщений
клиента; если телефона нет — остаётся никнейм.

Скрипт не печатает переписку и не отправляет данные наружу.
Итог: CSV/XLSX в папке выгрузки (runtime, не в git).
"""
import argparse
import csv
import re
from pathlib import Path

from bs4 import BeautifulSoup
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

MARKERS = {
    "заказ": r"\bзаказ\w*|\bоформ\w*",
    "оплата": r"оплат\w*|перевод\w*|сч[её]т\w*|\bчек\b|квитанц\w*",
    "доставка": r"доставк\w*|самовывоз\w*|курьер\w*|\bадрес\w*",
    "цветы": r"букет\w*|\bроз\w*|\bпион\w*|\bтюльпан\w*|\bцвет\w*|композиц\w*|открытк\w*",
    "повод": r"день рожден\w*|свадьб\w*|выпускн\w*|8 марта|14 февраля|годовщин\w*",
}
WEIGHTS = {"заказ": 3, "оплата": 3, "доставка": 2, "цветы": 1, "повод": 2}
ORDER_INTENT = re.compile(
    r"хочу|хотел|нужен|нужна|нужно|можно|закаж|собер|сколько|достав|адрес|оплат|букет|цвет",
    re.I,
)

WORK_WORDS = (
    "флорист", "7цветов", "цветочный", "ситиграфика", "мастер майнд",
    "школа", "поток", "smm",
)
GROUP_WORDS = ("группа", "чат", "клуб", "школа", "поток", "общение")

PHONE_RE = re.compile(r"\+?\d[\d\s()\-]{8,}\d")
AMOUNT_RE = re.compile(r"(\d[\d\s]{2,})\s*(?:₽|руб(?:\.|лей)?|р\.)", re.I)
HANDLE_RE = re.compile(r"@([A-Za-z0-9_]{4,32})")

CLIENT_COLUMNS = ["client_name", "phone", "telegram_username", "conversation_date"]
CLIENT_HEADERS = {
    "client_name": "Имя",
    "phone": "Телефон",
    "telegram_username": "Никнейм",
    "conversation_date": "Дата переписки",
}
ALL_COLUMNS = [
    "status", "category", "confidence", "client_name", "phone",
    "telegram_username", "conversation_date", "last_order_date",
    "orders_count", "total_amount", "markers", "source_chat", "chat_file", "notes",
]


def text_of(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True) if el else "").strip()


def digits(s):
    d = re.sub(r"\D", "", s or "")
    if len(d) == 11 and d[0] in "78":
        d = d[1:]
    return d if 10 <= len(d) <= 15 else ""


def fmt_date(s):
    m = re.match(r"(\d{2})\.(\d{2})\.(\d{4})", s or "")
    return f"{m.group(1)}.{m.group(2)}.{m.group(3)}" if m else ""


def parse_owner(export):
    path = export / "export_results.html"
    if not path.exists():
        return {"name": "", "phone": "", "username": ""}
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "html.parser")
    txt = text_of(soup)
    name = ""
    m = re.search(r"First name\s+(.+?)\s+Last name\s+(.+?)\s+Phone", txt)
    if m:
        name = f"{m.group(1)} {m.group(2)}".strip()
    phone = ""
    m = re.search(r"Phone number\s+(\+?[\d\s()-]{8,}\d)", txt)
    if m:
        phone = digits(m.group(1))
    username = ""
    m = re.search(r"Username\s+@([A-Za-z0-9_]+)", txt)
    if m:
        username = m.group(1)
    return {"name": name, "phone": phone, "username": username}


def parse_contacts(export):
    path = export / "lists" / "contacts.html"
    if not path.exists():
        return []
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "html.parser")
    out = []
    for e in soup.select("div.entry.clearfix"):
        name = text_of(e.select_one(".name.bold"))
        details = " ".join(text_of(d) for d in e.select(".details_entry.details"))
        phone = ""
        m = PHONE_RE.search(details)
        if m:
            phone = digits(m.group(0))
        handle = ""
        m = HANDLE_RE.search(details)
        if m:
            handle = m.group(1)
        if name:
            out.append({"name": name, "phone": phone, "username": handle})
    return out


def parse_chat(path, owner_name):
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "html.parser")
    title = text_of(soup.select_one(".page_header .text.bold")) or text_of(soup.select_one(".page_header .text"))
    msgs = soup.select("div.message.default")
    senders = set()
    counts = {k: 0 for k in MARKERS}
    inbound_counts = {k: 0 for k in MARKERS}
    outbound_counts = {k: 0 for k in MARKERS}
    dates, order_dates = [], []
    phones, handles, amounts = set(), set(), set()
    phones_by_sender, handles_by_sender = {}, {}
    inbound_intent = 0
    inbound_messages = 0
    current_date = ""
    for m in msgs:
        dt = m.select_one(".date.details") or m.select_one(".date")
        if dt and dt.get("title"):
            current_date = dt.get("title", "")
        if current_date:
            dates.append(current_date)
        fn = m.select_one(".from_name")
        sender = text_of(fn)
        if sender:
            senders.add(sender)
        is_inbound = bool(sender) and bool(owner_name) and sender != owner_name
        if is_inbound:
            inbound_messages += 1
        tx = text_of(m.select_one(".text")).lower()
        if not tx:
            continue
        hit_order = False
        for key, rx in MARKERS.items():
            if re.search(rx, tx):
                counts[key] += 1
                (inbound_counts if is_inbound else outbound_counts)[key] += 1
                if key in ("заказ", "оплата", "доставка"):
                    hit_order = True
        if is_inbound and ORDER_INTENT.search(tx):
            inbound_intent += 1
        if hit_order and current_date:
            order_dates.append(current_date)
        for pm in PHONE_RE.findall(tx):
            d = digits(pm)
            if d:
                phones.add(d)
                if sender:
                    phones_by_sender.setdefault(sender, set()).add(d)
        for hm in HANDLE_RE.findall(tx):
            handles.add(hm)
            if sender:
                handles_by_sender.setdefault(sender, set()).add(hm)
        for am in AMOUNT_RE.findall(tx):
            amounts.add(re.sub(r"\D", "", am))
    return {
        "title": title,
        "messages": len(msgs),
        "senders": senders,
        "counts": counts,
        "inbound_counts": inbound_counts,
        "outbound_counts": outbound_counts,
        "inbound_intent": inbound_intent,
        "inbound_messages": inbound_messages,
        "first_date": dates[0] if dates else "",
        "last_date": dates[-1] if dates else "",
        "last_order": order_dates[-1] if order_dates else "",
        "phones": sorted(phones),
        "handles": sorted(handles),
        "phones_by_sender": {k: sorted(v) for k, v in phones_by_sender.items()},
        "handles_by_sender": {k: sorted(v) for k, v in handles_by_sender.items()},
        "amounts": sorted(a for a in amounts if a),
    }


def classify(title, data):
    low = (title or "").lower()
    senders = data["senders"]
    is_group = len(senders) > 2 or any(w in low for w in GROUP_WORDS)
    is_service = (
        low in ("telegram", "избранное", "saved messages")
        or data["messages"] == 0
        or data["inbound_messages"] == 0
    )
    is_work = any(w in low for w in WORK_WORDS)
    score = sum(data["counts"][k] * WEIGHTS[k] for k in MARKERS)
    inbound_score = sum(data["inbound_counts"][k] * WEIGHTS[k] for k in MARKERS)

    if is_service:
        return "нет", "сервис/пусто", "—", score
    if is_work:
        if "флорист" in low or "7цветов" in low or "цветочный" in low:
            return "нет", "флорист/поставщик", "не клиент", score
        if "ситиграфика" in low:
            return "нет", "подрядчик/дизайн", "не клиент", score
        return "нет", "работа/учёба", "не клиент", score
    if is_group:
        return "нет", "группа/чат", "не клиент", score
    if data["inbound_intent"] >= 1 and inbound_score >= 3 and score >= 5:
        confidence = "высокая" if inbound_score >= 12 or score >= 25 else "средняя"
        return "да", "клиент", confidence, score
    if data["inbound_intent"] >= 1 and score >= 3:
        return "кандидат", "кандидат", "проверить", score
    return "нет", "нет признаков", "—", score


def contact_info(contacts, name):
    norm_name = re.sub(r"\s+", " ", (name or "").lower()).strip()
    exact = [c for c in contacts if c["name"].lower().strip() == norm_name]
    if len(exact) == 1:
        return exact[0]["phone"], exact[0]["username"], ""
    prefix = [c for c in contacts if c["name"].lower().strip().startswith(norm_name + " ")]
    if len(prefix) == 1:
        return prefix[0]["phone"], prefix[0]["username"], ""
    if len(prefix) > 1:
        return "", "", f"телефон не определён: {len(prefix)} контактов «{name}»"
    if len(exact) > 1:
        return "", "", f"телефон не определён: {len(exact)} контактов с именем «{name}»"
    return "", "", ""


def build_row(chat_id, data, contacts, owner):
    title = data.get("title") or chat_id
    status, category, confidence, score = classify(title, data)
    phone, username, phone_note = "", "", ""
    if status in ("да", "кандидат"):
        client_senders = [s for s in data["senders"] if s and s != (owner.get("name") or "")]
        if len(client_senders) == 1:
            sender = client_senders[0]
            sender_phones = [p for p in data["phones_by_sender"].get(sender, []) if p != owner.get("phone")]
            sender_handles = [h for h in data["handles_by_sender"].get(sender, [])
                              if h.lower() != (owner.get("username") or "").lower()]
            if len(sender_phones) == 1:
                phone = sender_phones[0]
            elif len(sender_phones) > 1:
                phone_note = f"телефонов от клиента: {len(sender_phones)} — уточнить"
            if len(sender_handles) == 1:
                username = sender_handles[0]
        if not phone:
            phone2, user2, note2 = contact_info(contacts, title)
            phone = phone2 or phone
            username = username or user2
            phone_note = phone_note or note2
    first, last = fmt_date(data["first_date"]), fmt_date(data["last_date"])
    if first and last and first != last:
        conversation_date = f"{first}–{last}"
    else:
        conversation_date = first or last
    amounts = data["amounts"]
    total = amounts[0] if len(amounts) == 1 else ""
    markers = "; ".join(f"{k}={v}" for k, v in data["counts"].items() if v)
    notes = []
    if data["messages"]:
        notes.append(f"сообщений: {data['messages']}")
    if data["inbound_intent"]:
        notes.append(f"входящих с заказом/цветами: {data['inbound_intent']}")
    if phone_note:
        notes.append(phone_note)
    if len(amounts) > 1:
        notes.append(f"суммы в переписке: {len(amounts)} — уточнить")
    if not phone and not username:
        notes.append("нет ни телефона, ни никнейма")
    return {
        "status": status,
        "category": category,
        "confidence": confidence,
        "client_name": title,
        "phone": phone,
        "telegram_username": username,
        "conversation_date": conversation_date,
        "last_order_date": fmt_date(data["last_order"]),
        "orders_count": data["counts"]["заказ"],
        "total_amount": total,
        "markers": markers,
        "source_chat": title,
        "chat_file": chat_id,
        "notes": "; ".join(notes),
    }


def write_clients_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow([CLIENT_HEADERS[c] for c in CLIENT_COLUMNS])
        for r in rows:
            w.writerow([r.get(c, "") for c in CLIENT_COLUMNS])


def write_all_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=ALL_COLUMNS)
        w.writeheader()
        w.writerows(rows)


def style_sheet(ws, widths):
    fill = PatternFill("solid", fgColor="1F3864")
    for c in range(1, len(widths) + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = fill
        cell.font = Font(color="FFFFFF", bold=True)
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for i, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = width
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)


def write_xlsx(path, clients, candidates, all_rows, export, chats_count):
    wb = Workbook()
    ws = wb.active
    ws.title = "Клиенты"
    ws.append([CLIENT_HEADERS[c] for c in CLIENT_COLUMNS])
    for r in clients:
        ws.append([r.get(c, "") for c in CLIENT_COLUMNS])
    style_sheet(ws, [30, 18, 22, 24])

    ws2 = wb.create_sheet("Кандидаты")
    ws2.append([CLIENT_HEADERS[c] for c in CLIENT_COLUMNS])
    for r in candidates:
        ws2.append([r.get(c, "") for c in CLIENT_COLUMNS])
    style_sheet(ws2, [30, 18, 22, 24])

    ws3 = wb.create_sheet("Все чаты")
    ws3.append(ALL_COLUMNS)
    for r in all_rows:
        ws3.append([r.get(c, "") for c in ALL_COLUMNS])
    style_sheet(ws3, [10, 18, 12, 28, 16, 20, 22, 14, 10, 12, 38, 30, 12, 40])

    ws4 = wb.create_sheet("Методика")
    lines = [
        ("Что это", "Таблица клиентов из HTML-выгрузки Telegram Desktop."),
        ("Выгрузка", str(export)),
        ("Чатов проверено", chats_count),
        ("Как искали", "Личные чаты, входящие сообщения с заказом, оплатой, доставкой, цветами, поводом. Группы, каналы, работа и поставщики исключены."),
        ("Телефон", "Из контактов Telegram; если не найден — из сообщений клиента; если нет — никнейм."),
        ("Дата", "Первое и последнее сообщение в переписке."),
        ("Ограничение", "Эвристика: спорные чаты вынесены в «Кандидаты», их нужно проверить глазами."),
        ("Приватность", "Имена, телефоны и никнеймы — персональные данные. Файл хранится локально в runtime, не в git."),
    ]
    for r, (a, b) in enumerate(lines, 1):
        ws4.cell(row=r, column=1, value=a).font = Font(bold=True)
        ws4.cell(row=r, column=2, value=b).alignment = Alignment(wrap_text=True, vertical="top")
    ws4.column_dimensions["A"].width = 30
    ws4.column_dimensions["B"].width = 110

    wb.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", default="otdel-prodazh/runtime/telegram-export-full")
    args = ap.parse_args()
    export = Path(args.export)
    if not (export / "chats").exists():
        raise SystemExit(f"Нет папки chats в {export}")

    owner = parse_owner(export)
    if not owner.get("name"):
        raise SystemExit("Не удалось определить владельца из export_results.html")
    contacts = parse_contacts(export)
    rows = []
    for path in sorted((export / "chats").glob("*/messages.html")):
        chat_id = path.parent.name
        data = parse_chat(path, owner["name"])
        rows.append(build_row(chat_id, data, contacts, owner))

    clients = [r for r in rows if r["status"] == "да"]
    candidates = [r for r in rows if r["status"] == "кандидат"]
    order = {"да": 0, "кандидат": 1, "нет": 2}
    rows.sort(key=lambda r: (order.get(r["status"], 3), -int(r["orders_count"] or 0), r["client_name"].lower()))
    clients.sort(key=lambda r: r["client_name"].lower())

    out_csv = export / "klienty-iz-telegram.csv"
    out_all = export / "vse-chaty-klassifikaciya.csv"
    out_xlsx = export / "klienty-iz-telegram.xlsx"
    write_clients_csv(out_csv, clients)
    write_all_csv(out_all, rows)
    write_xlsx(out_xlsx, clients, candidates, rows, export, len(rows))

    print(f"Чатов проверено: {len(rows)}")
    print(f"Клиентов: {len(clients)}")
    print(f"Кандидатов: {len(candidates)}")
    print(f"Остальные: {len(rows) - len(clients) - len(candidates)}")
    print(f"CSV клиентов: {out_csv}")
    print(f"CSV всех чатов: {out_all}")
    print(f"XLSX: {out_xlsx}")
    print("Полные тексты переписки в файлы не переносились.")


if __name__ == "__main__":
    main()
