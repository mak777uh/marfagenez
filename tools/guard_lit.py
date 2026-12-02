"""Запретить широкий `git add` в общем чекауте /root/marfagenez.

ИНЦИДЕНТ ДВАЖДЫ (lit-267, lit-275):
  main делает `git add -A` в /root/marfagenez, а там ОДНОВРЕМЕННО работает
  агент `lit` над literature/map/. Его незакоммиченные atoms.jsonl,
  edges.jsonl, coverage.json уезжают в мой коммит — с моим сообщением,
  на моей ветке. Работа не потеряна, но приписана не тому и висит на
  чужой ветке.

ПРИЧИНА: `git add -A` захватывает ВСЁ, включая то, что другой агент
сейчас пишет.

РЕШЕНИЕ: pre-commit хук отказывает, если в ИНДЕКСЕ есть файлы из
«чужих территорий» (literature/map/, kg/) — эти области ведёт `lit`,
и main не должен их захватывать, пока lit не закоммитил.

Разрешено: явный `git add <конкретный файл>` из чужой территории —
тогда агент знает, что делает. Хук срабатывает только на ШИРОКИЙ add,
то есть когда файлов из чужой территории больше одного ИЛИ они появились
без явного указания. Практически: хук предупреждает и требует флаг.

ПРОСТОЕ РЕШЕНИЕ: хук проверяет переменную окружения MAIN_OWN_TERRITORY.
Если main не ставил `MAIN_TOUCH_LIT=1`, а в индексе есть literature/map/
или kg/ — отказ с сообщением.
"""
import io
import pathlib
import stat

hook = pathlib.Path("/root/marfagenez/.githooks/pre-commit")
if not hook.exists():
    print("pre-commit не найден")
    raise SystemExit(1)

s = hook.read_text(encoding="utf-8")

if "MAIN_TOUCH_LIT" in s:
    print("защита уже есть")
    raise SystemExit(0)

GUARD = '''
# ── ЧУЖАЯ ТЕРРИТОРИЯ (02.12, два инцидента) ──────────────────────────
# lit ведёт literature/map/ и kg/. Если main делает `git add -A` в общем
# чекауте, незакоммиченная работа lit уезжает в коммит main с чужим
# сообщением. Инциденты lit-267 и lit-275.
# Обход: MAIN_TOUCH_LIT=1 git commit ... — когда main осознанно берёт файлы.
if [ "${MAIN_TOUCH_LIT:-0}" != "1" ]; then
  STAGED=$(git diff --cached --name-only 2>/dev/null || true)
  LIT_FILES=$(printf '%s\\n' "$STAGED" | grep -E '^(literature/map/|kg/)' || true)
  if [ -n "$LIT_FILES" ]; then
    echo "ОТКАЗ: в индексе файлы территории lit (literature/map/ или kg/):"
    printf '%s\\n' "$LIT_FILES" | head -5 | sed 's/^/  /'
    echo "lit ведёт эти области; широкий git add уносит его работу."
    echo "Если это осознанно: MAIN_TOUCH_LIT=1 git commit ..."
    exit 1
  fi
fi
'''

# вставить после shebang/первых строк
lines = s.splitlines()
insert_at = 0
for i, l in enumerate(lines[:20]):
    if l.startswith("#!") or l.strip().startswith("#"):
        insert_at = i + 1
    else:
        break
lines.insert(insert_at, GUARD)
hook.write_text("\n".join(lines) + "\n", encoding="utf-8")
# сохранить исполняемость
hook.chmod(hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
print("pre-commit: защита от захвата территории lit добавлена")
