# План: разгрузить память Мака

Дата: 28.11.2026. Разрешение владельца: «Делай то, что нужно».

## Что меняю

1. Убираю Comet и Handy из «Элементов входа».
2. Закрываю Handy (он держит микрофон); Comet сейчас не запущен.
3. Останавливаю голосовой Python `tts_server.py` после озвучки.
4. Chrome 9224 не трогаю — он нужен `Flowwow-keepalive`.

## Зачем

Освободить ~2 ГБ, убрать постоянный микрофон и лишний браузер из автозапуска.

## До изменения

- Login items: Comet, Handy, Google Drive.
- Память: 15 ГБ занято, ~0,7 ГБ свободно, своп 0.
- Handy: два процесса, ~0,5 ГБ, микрофон.
- TTS: Python `tts_server.py`, ~1 ГБ.

## Проверка

- Login items без Comet и Handy.
- Процессов Handy и `tts_server.py` нет.
- Chrome 9224 и CDP живы.
- `top`/`vm_stat`/`swapusage` после.

## Откат

Вернуть автозапуск:

```bash
osascript -e 'tell application "System Events" to make login item at end with properties {path:"/Applications/Comet.app", hidden:false}'
osascript -e 'tell application "System Events" to make login item at end with properties {path:"/Applications/Handy.app", hidden:false}'
```

Открыть вручную: `open -a Comet` и `open -a Handy`.

TTS поднимется сам при следующей озвучке.

## Изолированный тест (02.12.2026)

- Реальные Handy/Comet/TTS не трогал. Проверил сам метод остановки на пустом процессе: Python с 320 МБ, RSS 342 704 КБ; `SIGTERM` → процесса нет, RSS освобождён.
- `vm_stat`: свободно было 559,9 МБ, стало 566,1 МБ (+6,2 МБ) — метрика шумная, память уходит в кэш; важен факт освобождения процесса.
- Текущие login items: Handy, Google Drive; Comet и TTS отсутствуют; Handy возвращён по требованию владельца (см. поправку 04:58).
- Ограничение: это тест метода, а не повторный замер реальных приложений; фактический эффект после изменения — 15→13 ГБ занято, ~2,3 ГБ свободно.

## Результат (28.11, 04:46)

- Login items: только Google Drive. Comet и Handy убраны.
- Comet не был запущен — удалён из автозапуска; Handy закрыт; TTS-сервер остановлен.
- Память: было 15 ГБ занято и ~0,7 ГБ свободно; стало 13 ГБ занято и ~2,3–2,4 ГБ свободно. Своп 0.
- Chrome 9224 жив, одна вкладка.
- Chrome после перезагрузки сам не стартует — для Flowwow нужен отдельный автозапуск.

## Поправка 04:58

Владелец работает с Handy постоянно. Вернул `autostart_enabled=true` из бэкапа, login item Handy и запустил приложение. **Handy не отключать.**
