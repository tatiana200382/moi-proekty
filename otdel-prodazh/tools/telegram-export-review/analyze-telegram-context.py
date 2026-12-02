#!/usr/bin/env python3
"""Разбор всех личных чатов Telegram: цветы и диалоги «вопрос-ответ».

Результат:
  cvety-i-voprosy.csv  — одна таблица: цветы + вопрос-ответ
  cvety-i-voprosy.xlsx — листы «Цветы», «Вопрос-ответ», «Группы»,
                         «Клиенты», «Все чаты», «Методика»

Телефон — из контактов/сообщений; если нет — никнейм.
Полные тексты переписки не сохраняются.
"""
import argparse
import csv
import importlib.util
import re
from pathlib import Path

from bs4 import BeautifulSoup
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

PARSER = Path(__file__).resolve().parent / "parse-telegram-clients.py"
spec = importlib.util.spec_from_file_location("ptc", PARSER)
ptc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ptc)

FLOWER_RE = re.compile(
    r"букет|цвет(?:ы|ок|ов|очн|очный)|роз(?:а|ы|у|ой)?\b|пион|тюльпан|композиц|"
    r"флорист|флористик|бутоньерк|гортензи|эустом|хризантем|орхиде|лили|гербер|"
    r"сухоцвет|свадебн\w* декор|оформлен\w* зал",
    re.I,
)
SUPPLIER_RE = re.compile(
    r"флорист|цветочн|7 ?цветов|семь цветов|горшечка|опт|склад|база|срезк|поставк|наличи|прайс|"
    r"миллион роз|месные цветы|цветочный склад",
    re.I,
)
WORK_RE = re.compile(
    r"школ|курс|обучен|клуб|поток|мастермайнд|бади|наставник|куратор|трафик|"
    r"нейросет|автоматизац|бухгалтер|юрист|психолог|косметолог|ресниц|маникюр|"
    r"студи|салон|аренда|банк|мтс|страхов|клиник|стоматолог|сервис|поддержк|"
    r"оплатим|агент|ритуал|вывеск|открытк|справк|smm|маркет|реклам|дизайн|ситиграфика|"
    r"типограф|полиграф|работа|КО\b",
    re.I,
)

CURATED = {
    "Евгений",
    "Ольга Викторовна",
    "Сергей Котов(трибуца 8)",
    "Артем",
    "Вадим Ситчихин Мой Бадди",
}

MAIN_COLUMNS = ["type", "name", "phone", "username", "date_range", "category", "signs", "messages"]
MAIN_HEADERS = {
    "type": "Тип",
    "name": "Имя",
    "phone": "Телефон",
    "username": "Никнейм",
    "date_range": "Дата переписки",
    "category": "Категория",
    "signs": "Признаки",
    "messages": "Сообщений",
}


def clean_phone(d):
    if not d:
        return ""
    if len(d) == 10:
        return f"+7 {d[:3]} {d[3:6]}-{d[6:8]}-{d[8:]}"
    return "+" + d


def format_phone(d):
    return clean_phone(d)


def parse_messages(soup):
    out = []
    for m in soup.select("div.message.default"):
        tx = ptc.text_of(m.select_one(".text"))
        if not tx:
            continue
        fn = ptc.text_of(m.select_one(".from_name"))
        dt = m.select_one(".date.details") or m.select_one(".date")
        date = dt.get("title", "") if dt else ""
        out.append((fn, tx, date))
    return out


def qa_stats(msgs, owner_name):
    questions = 0
    pairs = 0
    for i, (sender, text, _) in enumerate(msgs):
        if sender and sender != owner_name and "?" in text:
            questions += 1
            if any(msgs[j][0] == owner_name for j in range(i + 1, min(i + 4, len(msgs)))):
                pairs += 1
    return questions, pairs


def contact_for(msgs, title, contacts, owner):
    sender_phones, sender_handles = {}, {}
    senders = set()
    for sender, text, _ in msgs:
        if not sender:
            continue
        senders.add(sender)
        for pm in ptc.PHONE_RE.findall(text):
            d = ptc.digits(pm)
            if d:
                sender_phones.setdefault(sender, set()).add(d)
        for hm in ptc.HANDLE_RE.findall(text):
            sender_handles.setdefault(sender, set()).add(hm)
    phone = ""
    username = ""
    if len(senders) <= 2:
        client_senders = [s for s in senders if s != owner.get("name")]
        if len(client_senders) == 1:
            s = client_senders[0]
            ph = [p for p in sender_phones.get(s, []) if p != owner.get("phone")]
            uh = [h for h in sender_handles.get(s, []) if h.lower() != (owner.get("username") or "").lower()]
            if len(ph) == 1:
                phone = ph[0]
            if len(uh) == 1:
                username = uh[0]
    if not phone:
        tokens = [t for t in re.split(r"\W+", title.lower()) if len(t) > 2]
        hits = [c for c in contacts if all(t in c["name"].lower() for t in tokens)]
        if len(hits) == 1:
            phone = phone or hits[0]["phone"]
            username = username or hits[0]["username"]
    return format_phone(phone), (f"@{username}" if username else "")


def classify(title, flower_count, questions, pairs, senders, inbound_msgs, inbound_flower, inbound_order):
    low = (title or "").lower()
    is_group = len(senders) > 2
    is_channel = inbound_msgs == 0
    is_flower = flower_count > 0
    is_qa = (not is_flower) and (not is_group) and (not is_channel) and questions >= 2 and pairs >= 2
    if low.startswith("deleted account"):
        return ("цветы" if is_flower else ("вопрос-ответ" if is_qa else "")), "удалённый аккаунт", is_group, is_flower, is_qa
    if is_group or is_channel:
        category = "канал/цветы" if is_flower and is_channel else ("группа/цветы" if is_flower else "группа/чат")
    elif is_flower:
        if title in CURATED:
            category = "клиент"
        elif SUPPLIER_RE.search(title):
            category = "флорист/поставщик"
        elif WORK_RE.search(title):
            category = "работа/учёба"
        elif inbound_flower >= 1 and inbound_order >= 1:
            category = "похоже на заказ (проверить)"
        else:
            category = "цветы/неясно"
    elif is_qa:
        if title in CURATED:
            category = "клиент"
        elif WORK_RE.search(title):
            category = "вопрос-ответ (работа)"
        else:
            category = "вопрос-ответ"
    else:
        category = "прочее"
    if is_flower:
        typ = "цветы"
    elif is_qa:
        typ = "вопрос-ответ"
    else:
        typ = ""
    return typ, category, is_group, is_flower, is_qa


def style(ws, widths):
    for c in range(1, len(widths) + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = PatternFill("solid", fgColor="1F3864")
        cell.font = Font(color="FFFFFF", bold=True)
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)


def write_sheet(wb, name, rows, headers, keys, widths):
    ws = wb.create_sheet(name)
    ws.append(headers)
    for r in rows:
        ws.append([r.get(k, "") for k in keys])
    style(ws, widths)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", default="otdel-prodazh/runtime/telegram-export-full")
    args = ap.parse_args()
    export = Path(args.export)
    owner = ptc.parse_owner(export)
    contacts = ptc.parse_contacts(export)

    records = []
    for path in sorted((export / "chats").glob("*/messages.html")):
        soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "html.parser")
        title = ptc.text_of(soup.select_one(".page_header .text.bold")) or ptc.text_of(soup.select_one(".page_header .text"))
        msgs = parse_messages(soup)
        senders = {s for s, _, _ in msgs if s}
        inbound_msgs = sum(1 for s, _, _ in msgs if s and s != owner.get("name"))
        flower_count = sum(1 for _, t, _ in msgs if FLOWER_RE.search(t))
        inbound_flower = sum(1 for s, t, _ in msgs if s != owner.get("name") and FLOWER_RE.search(t))
        inbound_order = sum(
            1 for s, t, _ in msgs
            if s != owner.get("name") and re.search(r"заказ|оплат|достав|самовывоз|курьер|адрес|день рожден|свадьб|выпускн", t, re.I)
        )
        questions, pairs = qa_stats(msgs, owner.get("name"))
        typ, category, is_group, is_flower, is_qa = classify(
            title, flower_count, questions, pairs, senders, inbound_msgs, inbound_flower, inbound_order
        )
        phone, username = contact_for(msgs, title, contacts, owner)
        dates = [d for _, _, d in msgs if d]
        first, last = (ptc.fmt_date(dates[0]), ptc.fmt_date(dates[-1])) if dates else ("", "")
        date_range = f"{first}–{last}" if first and last and first != last else (first or last)
        signs = []
        if is_flower:
            signs.append(f"цветы={flower_count}")
        if is_qa:
            signs.append(f"вопросов={questions}; пар={pairs}")
        records.append({
            "type": typ,
            "name": title,
            "phone": phone,
            "username": username,
            "date_range": date_range,
            "category": category,
            "signs": "; ".join(signs),
            "messages": len(msgs),
            "inbound": inbound_msgs,
            "is_group": is_group,
            "flower": is_flower,
            "qa": is_qa,
            "flower_count": flower_count,
            "questions": questions,
            "pairs": pairs,
        })

    selected = [r for r in records if r["type"]]
    flowers = [r for r in selected if r["type"] == "цветы" and not r["is_group"] and r["inbound"] >= 1]
    groups = [r for r in selected if r["type"] == "цветы" and (r["is_group"] or r["inbound"] == 0)]
    qa_rows = [r for r in selected if r["type"] == "вопрос-ответ" and not r["is_group"] and r["inbound"] >= 1]

    # Одна таблица: цветы + вопрос-ответ
    combined = flowers + qa_rows
    with (export / "cvety-i-voprosy.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow([MAIN_HEADERS[c] for c in MAIN_COLUMNS])
        for r in combined:
            w.writerow([r.get(c, "") for c in MAIN_COLUMNS])

    wb = Workbook()
    ws = wb.active
    ws.title = "Цветы"
    ws.append([MAIN_HEADERS[c] for c in MAIN_COLUMNS])
    for r in flowers:
        ws.append([r.get(c, "") for c in MAIN_COLUMNS])
    style(ws, [12, 30, 20, 22, 24, 24, 30, 10])

    ws = wb.create_sheet("Вопрос-ответ")
    ws.append([MAIN_HEADERS[c] for c in MAIN_COLUMNS])
    for r in qa_rows:
        ws.append([r.get(c, "") for c in MAIN_COLUMNS])
    style(ws, [12, 30, 20, 22, 24, 24, 30, 10])

    ws = wb.create_sheet("Группы с цветами")
    ws.append(["Имя", "Дата переписки", "Признаки", "Сообщений"])
    for r in groups:
        ws.append([r["name"], r["date_range"], r["signs"], r["messages"]])
    style(ws, [34, 24, 30, 10])

    # Клиенты — из готовой таблицы, если она есть
    clients_path = export / "klienty-final.csv"
    if clients_path.exists():
        with clients_path.open(encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))
        ws = wb.create_sheet("Клиенты")
        for row in rows:
            ws.append(row)
        style(ws, [26, 20, 22, 24])
    else:
        ws = wb.create_sheet("Клиенты")
        ws.append(["Имя", "Телефон", "Никнейм", "Дата переписки"])
        style(ws, [26, 20, 22, 24])

    ws = wb.create_sheet("Все чаты")
    ws.append(["Тип", "Имя", "Категория", "Дата переписки", "Цветы", "Вопросы", "Пары", "Группа", "Сообщений"])
    for r in records:
        ws.append([r["type"], r["name"], r["category"], r["date_range"], r["flower_count"], r["questions"], r["pairs"], "да" if r["is_group"] else "нет", r["messages"]])
    style(ws, [12, 34, 26, 24, 10, 10, 10, 10, 10])

    ws = wb.create_sheet("Методика")
    lines = [
        ("Что это", "Личные чаты, где контекст связан с цветами, и оставшиеся чаты с диалогом «вопрос-ответ»."),
        ("Выгрузка", str(export)),
        ("Проверено чатов", len(records)),
        ("Цветы", "Сообщения с букетами, цветами, розами, пионами, тюльпанами, флористикой и оформлением."),
        ("Вопрос-ответ", "Личный чат без цветов, где клиент задаёт вопросы, а владелец отвечает; минимум 2 пары."),
        ("Телефон", "Из контактов/сообщений; если нет — никнейм. В группах телефон не показываем."),
        ("Дата", "Первое и последнее сообщение."),
        ("Ограничение", "Это обзор для ручной проверки, а не автоматический список клиентов. Полные тексты не сохраняются."),
        ("Приватность", "Персональные данные; файл в runtime, не в git."),
    ]
    for r, (a, b) in enumerate(lines, 1):
        ws.cell(row=r, column=1, value=a).font = Font(bold=True)
        ws.cell(row=r, column=2, value=b).alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 120

    wb.save(export / "cvety-i-voprosy.xlsx")

    print(f"Цветы (личные): {len(flowers)}")
    print(f"Вопрос-ответ (без цветов): {len(qa_rows)}")
    print(f"Группы с цветами: {len(groups)}")
    print(f"Всего в обзоре: {len(combined)}")
    print(f"CSV: {export / 'cvety-i-voprosy.csv'}")
    print(f"XLSX: {export / 'cvety-i-voprosy.xlsx'}")


if __name__ == "__main__":
    main()
