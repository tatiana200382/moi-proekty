#!/usr/bin/env python3
"""Одна команда: разобрать HTML-выгрузку Telegram и собрать обзор.

Запуск:
  python run.py --export /path/to/DataExport_YYYY-MM-DD

Результат в папке выгрузки:
  cvety-i-voprosy.xlsx
  cvety-i-voprosy.csv
"""
import argparse
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser(description="Обзор Telegram: цветы и вопрос-ответ")
    ap.add_argument("--export", required=True, help="Папка HTML-выгрузки Telegram Desktop")
    args = ap.parse_args()
    export = Path(args.export).expanduser().resolve()
    if not (export / "chats").exists():
        raise SystemExit(f"Нет папки chats в {export}. Укажите корень выгрузки.")

    script = BASE / "analyze-telegram-context.py"
    result = subprocess.run([sys.executable, str(script), "--export", str(export)])
    if result.returncode != 0:
        raise SystemExit(result.returncode)

    print("")
    print("Готово.")
    print(f"Таблица: {export / 'cvety-i-voprosy.xlsx'}")
    print(f"CSV:     {export / 'cvety-i-voprosy.csv'}")
    print("Проверьте листы «Цветы» и «Вопрос-ответ»; подтверждённых клиентов ведите в «Клиенты».")


if __name__ == "__main__":
    main()
