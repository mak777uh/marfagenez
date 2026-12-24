import io

p = "docs/agent/AGENT_LOG.md"
s = io.open(p, encoding="utf-8").read()

old = ("Проверено: полный сьют `--tests` — 614 passed, 0 failed, `SUITE_RC=0` (в мастере 608, добавлено 6);\n"
       "`cycle_contract --last 1`, `log_check`, `doc_numbers`, `doc_links`, `eliminated_feed`,\n"
       "`payload_charset`, `live_numbers --check`, `strategic_review`, `disk_guard --check` — rc=0 у каждого.")
new = ("Проверено: полный сьют `--tests` — 614 passed, 0 failed, `SUITE_RC=0` (в мастере 608, добавлено 6);\n"
       "`cycle_contract --last 1`, `log_check`, `doc_numbers`, `doc_links`, `eliminated_feed`,\n"
       "`payload_charset`, `live_numbers --check`, `strategic_review`, `disk_guard --check` — rc=0 у каждого.\n"
       "Три прозаических числа, которые `doc_numbers` не ведёт (его список — белый), синхронизированы\n"
       "по вердикту `log_check`: `docs/agent/BRIEF-LAB-AGENT.md` и `docs/plans/PLAN-MASTER-2026-12.md`\n"
       "теперь говорят 614 тестов и 405 находок. `cycle_contract` сначала был красным — тег `science` при\n"
       "поле `artifact` без существующего пути; поле переписано в форму `путь@что`.")

n = s.count(old)
assert n == 1, "matches %d" % n
io.open(p, "w", encoding="utf-8").write(s.replace(old, new))
print("log verified-block updated")
