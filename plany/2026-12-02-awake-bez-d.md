# План: разрешить сон дисплея (убрать `-d`)

Дата: 02.12.2026. Разрешение владельца: «Сделай».

## Что меняю

Убираю флаг `-d` из `ProgramArguments` службы `ru.silversong.awake`:
было `caffeinate -d -i -m -s`, станет `caffeinate -i -m -s`.
Перезапускаю службу.

## Зачем

`-d` запрещал сну дисплея. Экран не гас 96 часов, на батарее Мак не спал и разряжался до 1%. Без `-d` экран сможет спать, а система и агенты останутся включёнными.

## До изменения

- `ru.silversong.awake`, PID 773, аргументы `-d -i -m -s`.
- `pmset` показывает `PreventUserIdleDisplaySleep` от caffeinate 96 ч.

## Проверка

- `plutil -lint` — OK.
- `launchctl print` — аргументы без `-d`, служба running.
- `ps` — процесс `caffeinate -i -m -s`.
- `pmset -g assertions` — нет `PreventUserIdleDisplaySleep` от caffeinate.
- `pmset -g` — `displaysleep` больше не «prevented by caffeinate», системный сон по-прежнему предотвращён.

## Откат

```bash
cp ~/Library/LaunchAgents/ru.silversong.awake.plist.bak-20261202-0500 ~/Library/LaunchAgents/ru.silversong.awake.plist
launchctl bootout gui/$(id -u)/ru.silversong.awake
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/ru.silversong.awake.plist
```

## Изолированный тест (02.12.2026)

- Временный LaunchAgent `ru.silversong.test.awake` с `caffeinate -i -m -s` (без `-d`), отдельная метка; загрузил через `launchctl bootstrap`, PID 54239.
- `pmset -g assertions`: `PreventUserIdleSystemSleep`, `PreventSystemSleep`, `PreventDiskIdle`; `PreventUserIdleDisplaySleep` — 0; `displaysleep 10` без запрета.
- `launchctl bootout` → процесса и assertion нет; временный plist удалён. Рабочий `ru.silversong.awake` не менял.

## Результат (02.12, 04:35)

- Плагин изменён, бэкап: `ru.silversong.awake.plist.bak-20261202-0500`.
- `caffeinate` перезапущен: PID 42307, аргументы `-i -m -s` (без `-d`).
- `pmset -g`: `displaysleep 10` без «prevented by caffeinate».
- `pmset -g assertions`: `PreventUserIdleDisplaySleep 0`; системный сон по-прежнему предотвращён.
