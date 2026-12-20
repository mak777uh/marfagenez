#!/usr/bin/env bash
# reproduce.sh <test_name> — воспроизведение ОДНОГО эксперимента marfagenez одной командой.
# Пример: bash reproduce.sh n75
# Печатает число детерминированных строк и их sha256 (строки СОРТИРУЮТСЯ перед hash:
# порядок печати POOL-строк в тестах n70-n75 зависит от HashMap RandomState и меняется
# между запусками — аудит F5; числа детерминированы, порядок печати нет). Полный вывод — в /tmp.
# Ожидаемый sha для n75 на пине 253cef8d/2b20e0b1: см. docs/REPRO-KIT.md §4.
set -euo pipefail
# External reproduction never consumes a local green cache.
export MARFA_NODE_CACHE_LIVE=1
NAME="${1:?usage: bash reproduce.sh <test_name, например n75>}"
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT/core"
OUT="/tmp/repro_${NAME}.txt"
DET="/tmp/repro_${NAME}_deterministic.txt"
cargo test --release --test shared_lineage "$NAME" -- --nocapture > "$OUT" 2>&1 || {
  echo "ТЕСТ УПАЛ — полный вывод: $OUT" >&2
  tail -20 "$OUT" >&2
  exit 1
}
PREFIX=$(printf '%s' "$NAME" | sed 's/_.*//' | tr 'a-z' 'A-Z')
grep -E "^${PREFIX}" "$OUT" | sort > "$DET" || true
echo "тест: $NAME (префикс строк: ${PREFIX})"
echo "детерминированных строк: $(wc -l < "$DET")"
echo -n "sha256 детерминированных строк: "
sha256sum "$DET" | cut -d' ' -f1
echo "полный вывод: $OUT"
echo "сверьте sha с ожидаемым в docs/REPRO-KIT.md §4 (для n75: 839796f01967be5ecac59d67cc1740aa54c4770b9790c52a3d1b06676bbb468d, 38 строк (сортированные))"
