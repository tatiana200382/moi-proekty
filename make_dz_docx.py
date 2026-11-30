from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH

PATH = "/Users/tatiana/Desktop/Обучение ИИ/proekty/Мои проекты/dz-5-domashnee-zadanie.docx"
doc = Document()
style = doc.styles["Normal"]
style.font.name = "Arial"
style.font.size = Pt(11)

doc.add_heading("Домашнее задание №5", level=0)
p = doc.add_paragraph()
r = p.add_run("Татьяна")
r.bold = True
p.add_run(", группа 6, куратор Алена Авраменко.")
doc.add_paragraph("Период: 24–30 ноября 2026.")

doc.add_heading("1. Задание", level=1)
for t in [
    "Заработать 10 000 ₽ чистыми.",
    "Сэкономить 25 000 ₽: освобождённые часы × цена часа, с записью, на что ушло время.",
    "Зачёт: расчёт по формуле и подтверждение. Доработка: нет расчёта, выручка без расходов, деньги не получены, часы без записи.",
]:
    doc.add_paragraph(t, style="List Bullet")

doc.add_heading("2. Экономия 25 000 ₽", level=1)
p = doc.add_paragraph()
p.add_run("Цена часа: ").bold = True
p.add_run("300 000 ₽ ÷ 121 ч (5,5 ч × 22 рабочих дня) = 2 479 ₽, округлено до 2 500 ₽.")

rows = [
    ("Сбор заявок Авито, ВК, Яндекс + карточки в MAX", "ИИ-система (DeepSeek Harness + Playwright)", "3", "7 500 ₽"),
    ("Ответы клиентам по номеру заявки", "ИИ + max-inbox", "1", "2 500 ₽"),
    ("Карточки и тексты Flowwow", "ИИ (Марк)", "2", "5 000 ₽"),
    ("Маркетинг: разборы, отчёты, идеи", "ИИ (Вова, маркетинг-отдел)", "2", "5 000 ₽"),
    ("Совет директоров: повестки и протоколы", "ИИ (совет)", "1", "2 500 ₽"),
    ("Сводки и заметки в Obsidian", "ИИ", "1", "2 500 ₽"),
    ("Итого", "", "10 ч", "25 000 ₽"),
]
table = doc.add_table(rows=1, cols=4)
table.style = "Table Grid"
for i, h in enumerate(["Задача", "Кому отдала", "Часов", "Экономия"]):
    cell = table.rows[0].cells[i]
    cell.text = ""
    run = cell.paragraphs[0].add_run(h)
    run.bold = True
for row in rows:
    cells = table.add_row().cells
    for i, v in enumerate(row):
        cells[i].text = v
for row in table.rows[:-1]:
    for cell in row.cells:
        cell.paragraphs[0].runs[0].font.size = Pt(10)
for cell in table.rows[-1].cells:
    for r in cell.paragraphs[0].runs:
        r.bold = True

p = doc.add_paragraph()
p.add_run("На что ушло освободившееся время:").bold = True
for t in [
    "запуск ИИ-офиса на сервере (агенты, роли, доступ);",
    "новые онлайн-каналы для цветов: Авито, ВКонтакте, Яндекс Карты, Flowwow;",
    "маркетинг и карточки товаров для трёх магазинов;",
    "работа с ассортиментом и поставками цветов.",
]:
    doc.add_paragraph(t, style="List Bullet")
doc.add_paragraph("Точное распределение часов по делам не фиксировала — это оценка.")

doc.add_heading("3. Заработок 10 000 ₽", level=1)
doc.add_heading("Мера 1. Онлайн-заявки из Авито, ВК и Яндекс Карт", level=2)
doc.add_paragraph("Что сделано:")
for t in [
    "запущен сборщик заявок с трёх площадок;",
    "карточки приходят в чат MAX с фото, адресом, перепиской и номером для ответа;",
    "ответ уходит клиенту из личного чата бота по команде «номер текст»;",
    "ВК — только сообщество; Авито — через серверный Chrome с жилым IP; Яндекс — три кабинета.",
]:
    doc.add_paragraph(t, style="List Bullet")
p = doc.add_paragraph()
p.add_run("Факт на 30 ноября: ").bold = True
p.add_run("система собирает заявки и отправляет карточки, но оплаченных заказов, которые можно зачесть в 10 000 ₽, пока нет. Причина: запуск в конце периода; первые заявки — тестовые и от текущих клиентов. ")
p.add_run("Фактическая дополнительная прибыль: 0 ₽.").bold = True
p.add_run(" Цель 10 000 ₽ не достигнута.")

doc.add_heading("Мера 2. Допродажа в рознице", level=2)
doc.add_paragraph("Что сделано:")
for t in [
    "в карточки заявок добавлены адрес магазина и фото объявления;",
    "флористы видят повод и состав и предлагают дополнение к букету;",
    "средний чек — 2 300 ₽, маржа ≈ 55%.",
]:
    doc.add_paragraph(t, style="List Bullet")
p = doc.add_paragraph()
p.add_run("Факт: ").bold = True
p.add_run("допродажа идёт, но отдельного учёта «до/после» по ней нет. ")
p.add_run("Данных для зачёта нет").bold = True
p.add_run(" — не выдумываю.")

doc.add_heading("4. Подтверждение", level=1)
doc.add_paragraph("Скриншоты:")
for t in [
    "Чат MAX с карточками заявок (Авито, ВК, Яндекс).",
    "state.json — 98 лидов, статусы, номера.",
    "Лог сборщика: rows 12, cands 1 — заявка Фёдорова.",
    "Flowwow API: ping, shops, products — 3 магазина, 95 товаров.",
    "dsh-web на России — агенты работают при выключенном Маке.",
    "Заметки Obsidian по итогам задач.",
]:
    doc.add_paragraph(t, style="List Number")

doc.add_heading("5. Вывод", level=1)
for t in [
    "Экономия 25 000 ₽ — расчёт есть, 10 часов, 2 500 ₽/час.",
    "Заработок 10 000 ₽ — пока 0 ₽: система запущена, заявки собираются, оплаченных заказов за период нет.",
    "Следующий шаг: дожать первые онлайн-заказы и ввести учёт допродажи, чтобы зачесть прибыль в следующем периоде.",
]:
    doc.add_paragraph(t, style="List Bullet")

doc.save(PATH)

d = Document(PATH)
print("saved:", PATH)
print("paragraphs:", len(d.paragraphs), "tables:", len(d.tables), "table rows:", len(d.tables[0].rows))
print("first:", d.paragraphs[0].text)
print("last:", d.paragraphs[-1].text[:80])
