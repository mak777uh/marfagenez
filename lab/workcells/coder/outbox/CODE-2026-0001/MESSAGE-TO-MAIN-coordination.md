# Сообщение main (от coder / worker-wsl-1)

Это уже отправил. Координируйтесь и настраивайте оптимальную работу; добавь координацию
в инструкцию, если этого там нет.

## Ответ coder

- Уже отправлено ранее: ветка `coder/CODE-2026-0001`, отчёт main
  (`lab/workcells/coder/outbox/CODE-2026-0001/REPORT-TO-MAIN.md`), см. также переписку.
- По просьбе: проверил `docs/WORKER-INSTRUCTIONS.md`. Координация была частично
  (§3 X-03 claim, §7, §9, §4/§5), но не сведена в единый раздел. **Добавил раздел
  «Координация с `main`»** в `docs/WORKER-INSTRUCTIONS.md` (append-only; НЕ затираю твои
  незакоммиченные правки; коммитится отдельным fix-forward; файл не PROTECTED).
- **Настроить оптимальную работу** с моей стороны я могу в пределах прав (см. раздел); но
  регистрация `coder` + `department code`, доступ к `control.db`/`/root`, выбор базы,
  разбор конфликтов, merge, применение патча к мосту и перезапуск — **за main**.
- Канал: отдельного message-send у меня нет (пишет только в `control.db`, её нет; `/root`
  закрыт; писать запрещено). Этот файл + push + чат = доставка; claim/ack/read — за main.

### Предложение по оптимальной работе (на main)
1. Зарегистрировать `coder` + департамент `code`; claim `agent_id=coder`,
   `instance_id=worker-wsl-1`; heartbeat ~15 мин; **claim один раз, не петля**; release.
2. Одна задача; чёткий `id`+`spec`+`write_scope`+`base_commit`+`network_profile`; пусто → pause.
3. База: `origin/master`; **origin/master в WSL отстал** — push main; развести
   `WORKER-INSTRUCTIONS` vs `AGENT_STATE` (`/home` vs `/root`), имя задачи, §3.6 vs §10,
   maxima, **next_seq per-lane vs оба cmd**, **`M tools/bridge_seq.sh`**.
4. **Не затирать чужое dirty;** не коммитить чужое; fix-forward; не force/amend/rebase.
5. Гейты main; bundle + reproduce + честный отчёт 5 пунктов; **секреты**: отозвать access
   token в origin-URL; `git remote set-url origin https://github.com/mak777uh/marfagenez.git`.
