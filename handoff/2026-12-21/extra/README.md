# Дополнительные материалы Q-149 и Q-193

Этот каталог сохраняет текущие scratch-артефакты, которые не вошли в первый dirty-снимок. Источники и SHA256 указаны в `inventory.json`. Публикация ничего не применяет к `master` и не меняет статусы задач.

## Состав

- `q193delta/`: 23 файла первой provenance-ветки Q-193.
- `q193v3/`: 26 файлов второй provenance-ветки и расширенных planted-проверок.
- `q149/`: 12 файлов, включая transformer provenance/audit, LLL-проверку, оригинальную версию `gate_wiring.py` и исторические логи.
- `q193/`: повторный historical log авторской проверки Q-193.

Всего 62 payload-файла плюс этот README и `inventory.json`. Между `q193delta/` и `q193v3/` сохранены 12 байт-в-байт совпадающих пар, чтобы не стирать provenance обеих веток. Ещё одна совпадающая пара логов находится внутри `q193delta/`. Различающиеся `verify_copy.py` и `verify_v3_copy.py` сохранены оба. Все группы дублей перечислены в `inventory.json`.

## Статус и границы

- Q-193 C1 остаётся **closure candidate**, а не закрытым результатом. Owner decisions фиксируют confirmed/deferred решения, но не являются научным источником или approval closure.
- Historical `q193_verify_v2.log` сообщает 33 проверки, 252 цитаты и 0 расхождений. При сборке этого архива проверка заново не запускалась.
- Логи `out_*.log` в `q193delta/` и `q193v3/` являются историческими planted/negative-проверками. Их наличие здесь не означает новый прогон и не доказывает отсутствие всех классов ошибок.
- `q149-provenance-audit-apply.py` по умолчанию работает в dry-run. Этот архив не применял его к репозиторию.
- `q149-r1-mock-run2.log` и `q149-r1-neg-run2.log` сохранены как логи отрицательных тестов. Это не доказательства на реальном репозитории и не копии mock-клонов.

## Совпадения и отсутствующие referenced-файлы

Следующие источники не дублированы, потому что их SHA256 уже совпали с полными опубликованными копиями:

- `/tmp/q149-protocol-fixed.md` совпадает с `wsl/PROTOCOL.md`.
- `/tmp/q149-gw-orig-run.sh` и `/tmp/q149-drill1-run.sh.backup` совпадают с `wsl/run.sh`.
- Текущий `checks/gate_wiring.py` уже находится в `wsl/checks/gate_wiring.py`; отличающаяся оригинальная версия добавлена как `q149/q149-gw-orig-gate_wiring.py`.

В целевом поиске не найдены referenced-файлы `q189-q193-next-slice.md`, `q193_build_v2.py`, `q193-parameter-map-review.md` (v1), `q149-wiring-apply.py` и `q149-wiring-docs-apply.py`. Поиск охватывал имена в `/tmp` до глубины 3, репозитории до глубины 5, последний каталог Qoder и копии handoff. Это не whole-disk поиск и не утверждение, что файлы никогда существовали.

`extract_review.py` не включён: это временный helper с жестко заданным путём к внутреннему session-log, а не самостоятельный проектный исходник. Test clones, fixtures, caches, databases, fulltexts и corrupted withheld archive исключены.

## Проверка перед публикацией

Локальные pattern-проверки ищут типовые private keys, tokens, password-like присваивания, URL с credentials, NUL, CJK/Korean spam и zero-width/bidi/replacement glyphs. Это ограниченная проверка, а не гарантия отсутствия всех секретов или семантических дефектов. GitHub Advanced Security на репозитории выключен.
