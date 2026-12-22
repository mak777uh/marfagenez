#!/usr/bin/env bash
# Всё в WSL. Один скрипт — всё проверки.
#
# Запуск:
#   wsl -e bash /root/marfagenez/run.sh          # всё
#   wsl -e bash /root/marfagenez/run.sh test     # только тесты
#   wsl -e bash /root/marfagenez/run.sh exp      # только эксперименты
#   wsl -e bash /root/marfagenez/run.sh lean     # только Lean
#   wsl -e bash /root/marfagenez/run.sh reach    # только достижимость файлов
#   wsl -e bash /root/marfagenez/run.sh quick    # всё без компиляторов — пре-пуш (PROTOCOL §12.5)
#
# `all` — ровно 13 разделов, в этом порядке:
#   1 test, 2 lean, 3 reach, 4 dispatcher, 5 verus, 6 build, 7 exp,
#   8 kg, 9 claims, 10 audit, 11 export, 12 agents, 13 lab.
#
# Почему только WSL: Windows-линковка Rust сломана
# (`undefined reference to GetHostNameW`), поэтому `cargo build` на Windows
# падает. Всё собирается и запускается здесь.
#
# Правило всего файла: **вывод фильтруется для человека, код возврата берётся
# от проверки.** Каждый do_* возвращает код своей проверки. Конвейер не может
# стоять последним, если его хвост (`head`, `tail`, `awk`, `grep`) возвращает 0
# независимо от результата: тогда провал выглядит как успех. Вывод пишется во
# временный файл, хвост печатается, код возвращается сохранённым.

set -uo pipefail

# Time overrides exist only inside helper selftests; never inherit them in gates.
unset MARFA_NODE_CACHE_NOW MARFA_NODE_CACHE_SELFTEST

export PATH="$PATH:/root/.elan/bin:/root/.cargo/bin"
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd) || exit 1
cd "$ROOT" || { echo "нет каталога скрипта: $ROOT"; exit 1; }

# Зафиксировать точный HEAD до preflight: pin обязан проверять этот commit,
# даже если другой агент успеет продвинуть branch ref во время preflight.
GATE_HEAD=$(git rev-parse HEAD 2>/dev/null || true)

# M0: леджер длительностей (lab/perf-ledger.jsonl) пишет короткий commit. Один
# `rev-parse` на прогон, а не по вызову git на каждую из ~50 проверок секции exp.
export MARFA_PERF_COMMIT=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)

WHAT="${1:-all}"
if [ "$WHAT" = all ]; then
  echo "all: 13 разделов — test, lean, reach, dispatcher, verus, build, exp, kg, claims, audit, export, agents, lab"
fi

# `FAILED` и функция `run()` удалены: `FAILED=1` присваивался, но нигде не
# читался, а `run()` не вызывалась ни разу. Проверка, которая не может
# провалиться, -- не проверка; мёртвая переменная -- не проверка тем более.
# Диспетчер ниже использует `RC`, и только его.

section() {
  echo
  echo "================================================================"
  echo "  $1"
  echo "================================================================"
}

# ---------------------------------------------------------------------------



do_test() {
  section "Rust: тесты"
  # Default features do not enable lean-ffi; tests that touch the Lean runtime
  # are feature-gated and remain serialized in the dedicated CI step.
  # The ordinary default-feature suite can use Rust's parallel test runner.
  # --tests excludes doctests, which are not part of this gate.
  #
  # Раньше код возврата терялся: последним в конвейере стоял `awk`, который
  # возвращает 0 всегда. Провал компиляции давал `библиотек: 0, passed: 0` и
  # код 0 -- то есть ошибка сборки выглядела как успешный прогон нуля тестов.
  local out rc
  out=$(mktemp)
  ( cd core && MARFA_LEAN_STRICT=1 cargo test --release --tests ) >"$out" 2>&1
  rc=$?
  grep -E '^test result' "$out" \
    | awk '{p+=$4; f+=$6; n++} END {print "библиотек: " n ", passed: " p ", failed: " f}'
  if [ "$rc" -ne 0 ]; then
    echo "    FAIL: cargo test вернул $rc"
    grep -E '^error' "$out" | head -10
  fi
  rm -f "$out"
  return $rc
}

do_build() {
  section "Rust: bins и examples"
  # Эксперименты вызывают release-бинарники из target/release. Собираем их
  # внутри pinned HEAD, иначе свежий клон может использовать старые бинарники.
  ( cd core && MARFA_LEAN_STRICT=1 cargo build --release --bins --examples )
}

do_lean() {
  section "Lean: сборка"
  # `lake build` собирается успешно и с `sorry` -- это предупреждение, а не
  # ошибка. Поэтому сборка не ловит дыру в доказательстве, и счётчик `sorry`
  # ниже -- отдельный критерий провала, а не украшение.
  local out rc=0
  out=$(mktemp)
  # Fetch the prebuilt Mathlib oleans inside the pinned tree. Without this,
  # a cold CI runner may rebuild Mathlib from source before the actual gate.
  # Стоит ДО любой сборки: и ветка lean_changed, и fallback делают lake build,
  # который без олеанов пойдёт собирать Mathlib из исходников (прогон 4e977b71:
  # гейт умер на 604-й секунде). Неудача не глушится: предупреждение называет
  # причину, сборка ниже упадёт честно.
  cache_out=$(mktemp)
  if ! ( cd laws && lake exe cache get ) >"$cache_out" 2>&1; then
    echo "    CACHE_GET_WARN: Mathlib-олеаны не скачались -- сборка пойдёт из исходников (на холодном раннере это часы, не минуты):"
    tail -3 "$cache_out" | sed "s/^/      /"
  fi
  rm -f "$cache_out"
    # РАЗДЕЛЕНИЕ (01.12): дневной гейт собирает ТОЛЬКО изменённые модули
    # (обычно 0-3). Полная сборка 72 = `run.sh leanfull` (по 6 с чекпойнтом).
    # EXP-* Lean не трогают: их write_scope -- results/ и docs/.
    if [ -x tools/lean_changed.sh ]; then
      ( cd "$ROOT" && bash tools/lean_changed.sh ) >"$out" 2>&1 || rc=$?
      grep -E "^  (✓|✗) |изменённых модулей нет" "$out" | head -8 | sed "s/^/    /"
    else
      ( cd laws && lake build ) >"$out" 2>&1 || rc=$?
      grep -E "Build completed|error" "$out" | head -5 | sed "s/^/    /"
    fi
  rm -f "$out"
  echo
  _lean_files=$(ls laws/Medium/*.lean laws/Legacy/*.lean | wc -l)
  _lean_with=$(grep -lE '^(theorem|lemma) ' laws/Medium/*.lean laws/Legacy/*.lean | wc -l)
  echo "файлов:  $(ls laws/Medium/*.lean | wc -l) Medium + $(ls laws/Legacy/*.lean | wc -l) Legacy, из них с теоремами $_lean_with"
  echo "теорем:  $(grep -rhE '^(theorem|lemma) ' laws/Medium/*.lean | wc -l) Medium + $(grep -rhE '^(theorem|lemma) ' laws/Legacy/*.lean | wc -l) Legacy"
  # `sorry` в комментарии — не дыра в доказательстве. Считаем только код:
  # убираем строчные комментарии и блоки /- -/, затем ищем `sorry`.
  local sorry
  sorry=$(python3 - <<'PY'
import glob, re
n = 0
for f in glob.glob('laws/Medium/*.lean') + glob.glob('laws/Legacy/*.lean'):
    t = open(f, encoding='utf-8').read()
    t = re.sub(r'/-.*?-/', '', t, flags=re.S)
    t = re.sub(r'--[^\n]*', '', t)
    n += len(re.findall(r'\bsorry\b', t))
print(n)
PY
)
  echo "sorry:   $sorry"
  if [ "$sorry" -ne 0 ]; then
    echo "    FAIL: $sorry незакрытых sorry -- сборка зелёная, доказательство дырявое"
    rc=1
  fi
  # Проверка аксиом компилирует пробу с `import Medium` и `import Legacy`
  # (checks/lean_axioms.py), но сборка выше строит только ИЗМЕНЁННЫЕ модули
  # (defaultTargets lakefile = Medium). В свежем дереве у Legacy нет olean-ов:
  # проба падает «unknown module prefix», и все теоремы дают «no #print axioms
  # output» (прогон 0bb4a5a4). Строим оба модуля явно: цена -- разовая
  # (далее lake кэширует), а проверка обязана видеть оба слоя теорем.
  local axioms_out
  axioms_out=$(mktemp)
  # Олеаны Mathlib уже скачаны в начале секции (cache get до любой сборки).
  ( cd laws && lake build Medium Legacy ) >>"$axioms_out" 2>&1 || rc=1
  grep -E "error" "$axioms_out" | head -3 | sed "s/^/    /"
  rm -f "$axioms_out"
  python3 checks/lean_tautology.py || rc=1
  python3 checks/lean_axioms.py || rc=1
  return $rc
}

do_reach() {
  section "Lean: достижимость файлов"
  # LESSONS #1: файл в репозитории не обязательно компилируется.
  # Проверка «.olean = .lean» это не ловит — старые olean-файлы дают равенство,
  # хотя сборка их не читает. Ловит только обход графа импортов.
  python3 checks/reach.py --strict
}

# Запись длительности в lab/perf-ledger.jsonl (M0; отчёт — docs/performance/BASELINE.md).
# Правило: запись НИКОГДА не меняет rc проверки. Неписаемый путь, полный диск или
# битый JSONL — предупреждение в stderr, а код возврата остаётся кодом проверки:
# иначе сломанная запись выглядела бы как провал науки, а провал науки — как
# сломанная запись.
perf_ledger_add() {
  local section="$1" label="$2" seconds="$3" rc="$4"
  python3 "$ROOT/tools/perf_ledger.py" --add --section "$section" --label "$label" \
      --seconds "$seconds" --rc "$rc" >/dev/null 2>&1 && return 0
  echo "    PERF_LEDGER_WARN: длительность $section/$label ($secondsс, rc=$rc) не записана; rc проверки не менялся" >&2
  return 0
}

# Таймер отдельной проверки внутри exp-lane. Длительность секции измеряется
# диспетчером отдельно; этот таймер показывает фактическую цену каждого чека.
# Длительность уходит и в леджер. Вывод строки `[label: Nс, rc=N]` не меняется:
# на успешной записи perf_ledger_add молчит.
run_timed() {
  local label="$1"; shift
  local started ended rc
  started=$(date +%s)
  "$@"
  rc=$?
  ended=$(date +%s)
  echo "    [$label: $((ended-started))с, rc=$rc]"
  perf_ledger_add "${MARFA_PERF_SECTION:-exp}" "$label" "$((ended-started))" "$rc"
  return "$rc"
}

exp_lane1() {
  # Тяжёлые симуляции, лана 1. bad несёт код; имена провалов печатает LANE1_FAIL.
  # `research_failures` объявлена здесь, а не только в лане 2: набегающая строка
  # собирается ниже, а `set -u` (строка 25) роняет лану на первом же
  # информационном провале, если переменная не объявлена (P-052).
  local bad=0 research_failures=""
  echo "--- cli_refuses_bad_numbers.sh ---"
  run_timed "cli_refuses_bad_numbers.sh" bash checks/cli_refuses_bad_numbers.sh || { echo "LANE1_FAIL cli_refuses_bad_numbers.sh"; bad=1; }
  echo "--- cli_refuses_bad_numbers_occupancy.sh ---"
  run_timed "cli_refuses_bad_numbers_occupancy.sh" bash checks/cli_refuses_bad_numbers_occupancy.sh || { echo "LANE1_FAIL cli_refuses_bad_numbers_occupancy.sh"; bad=1; }
  echo "--- exp_memory_cost.py ---"
  run_timed "exp_memory_cost.py" python3 checks/exp_memory_cost.py || { echo "LANE1_INFO exp_memory_cost.py (информационный: это исследование, не инвариант)"; research_failures="$research_failures exp_memory_cost.py"; }
  echo "--- exp_memory_sampling.py ---"
  run_timed "exp_memory_sampling.py" python3 checks/exp_memory_sampling.py || { echo "LANE1_INFO exp_memory_sampling.py (информационный: это исследование, не инвариант)"; research_failures="$research_failures exp_memory_sampling.py"; }
  echo "--- exp_division_threshold.py ---"
  run_timed "exp_division_threshold.py" python3 checks/exp_division_threshold.py || { echo "LANE1_INFO exp_division_threshold.py (информационный: это исследование, не инвариант)"; research_failures="$research_failures exp_division_threshold.py"; }
  echo "--- exp_shape_regulator.py ---"
  run_timed "exp_shape_regulator.py" python3 checks/exp_shape_regulator.py || { echo "LANE1_INFO exp_shape_regulator.py (информационный: это исследование, не инвариант)"; research_failures="$research_failures exp_shape_regulator.py"; }
  return $bad
}
exp_lane2() {
  # Тяжёлые симуляции, лана 2.
  local bad=0 out research_failures=""
  echo "--- exp05_frozen.py ---"
  out=$(mktemp)
  if run_timed "exp05_frozen.py" python3 checks/exp05_frozen.py >"$out" 2>&1; then tail -12 "$out"; else tail -12 "$out"; echo "LANE2_INFO exp05_frozen.py (информационный: это исследование, не инвариант)"; research_failures="$research_failures exp05_frozen.py"; fi
  rm -f "$out"
  echo "--- exp99_protocol_capacity.py ---"
  run_timed "exp99_protocol_capacity.py" python3 checks/exp99_protocol_capacity.py || { echo "LANE2_INFO exp99_protocol_capacity.py (информационный: это исследование, не инвариант)"; }
  echo "--- exp_look_order.py ---"
  run_timed "exp_look_order.py" python3 checks/exp_look_order.py || { echo "LANE2_INFO exp_look_order.py (информационный: это исследование, не инвариант)"; }
  echo "--- life_calibration.py ---"
  run_timed "life_calibration.py" python3 checks/life_calibration.py || { echo "LANE2_FAIL life_calibration.py"; bad=1; }
  echo "--- env_prior_tails.py ---"
  run_timed "env_prior_tails.py" python3 checks/env_prior_tails.py || { echo "LANE2_FAIL env_prior_tails.py"; bad=1; }
  echo "--- exp_memory_question.py ---"
  run_timed "exp_memory_question.py" python3 checks/exp_memory_question.py || { echo "LANE2_INFO exp_memory_question.py (информационный: это исследование, не инвариант)"; }
  echo "--- damage_clock.py ---"
  run_timed "damage_clock.py" python3 checks/damage_clock.py || { echo "LANE2_FAIL damage_clock.py"; bad=1; }
  echo "--- rng_seed_noise.py ---"
  run_timed "rng_seed_noise.py" python3 checks/rng_seed_noise.py || { echo "LANE2_FAIL rng_seed_noise.py"; bad=1; }
  return $bad
}
exp_lane3() {
  # Аудиты дерева и контрактов, лана 3.
  local bad=0
  echo "--- stub_covers_bridge.py ---"
  # P-171: R7 — контроль обязан называть ПРОИЗВОДЯЩУЮ команду, и она обязана дать
  # объявленное число. Здесь, а не в preflight: сейчас это красное ПО ДЕЛУ (ячейка
  # D3 объявляет t_cross = 1283, а трасса даёт 10; у D4..D7 команды нет вовсе).
  # Контроль D3, произведённый ИЗ ТРАССЫ, а не из сводки: одно число, которое и
  # объявлено в предрегистрации. Сейчас печатает 10 против заявленных 1283 — это и
  # есть дефект P-171, видимый в секции exp, а не спрятанный в предрегистрации.
  run_timed "tcross_from_trace.py" python3 checks/tcross_from_trace.py results/experiments/EXP-2026-4123/steps.csv || { echo "LANE3_FAIL tcross_from_trace"; bad=1; }
  run_timed "prereg_cells_verify.py" python3 checks/prereg_cells.py --verify --defer-produced-by || { echo "LANE3_FAIL prereg_cells_verify"; bad=1; }
  run_timed "stub_covers_bridge.py" python3 checks/stub_covers_bridge.py || { echo "LANE3_FAIL stub_covers_bridge.py"; bad=1; }
  echo "--- stub_links.sh ---"
  run_timed "stub_links.sh" bash checks/stub_links.sh || { echo "LANE3_FAIL stub_links.sh"; bad=1; }
  echo "--- contract.py ---"
  run_timed "contract.py" python3 checks/contract.py || { echo "LANE3_FAIL contract.py"; bad=1; }
  echo "--- mde.py ---"
  run_timed "mde.py" python3 checks/mde.py --selftest || { echo "LANE3_FAIL mde.py"; bad=1; }
  echo "--- lean_ffi_feature.py ---"
  run_timed "lean_ffi_feature.py" python3 checks/lean_ffi_feature.py || { echo "LANE3_FAIL lean_ffi_feature.py"; bad=1; }
  echo "--- lean_build_constructor_fail_closed.sh ---"
  run_timed "lean_build_constructor_fail_closed.sh" bash checks/lean_build_constructor_fail_closed.sh || { echo "LANE3_FAIL lean_build_constructor_fail_closed.sh"; bad=1; }
  echo "--- rng_result_audit.py ---"
  run_timed "rng_result_audit.py" python3 tools/rng_result_audit.py || { echo "LANE3_FAIL rng_result_audit.py"; bad=1; }
  echo "--- test_result_design.py ---"
  run_timed "test_result_design.py" python3 checks/test_result_design.py || { echo "LANE3_FAIL test_result_design.py"; bad=1; }
  echo "--- test_kg_reach.py ---"
  run_timed "test_kg_reach.py" python3 checks/test_kg_reach.py || { echo "LANE3_FAIL test_kg_reach.py"; bad=1; }
  echo "--- test_kg_edges.py ---"
  run_timed "test_kg_edges.py" python3 checks/test_kg_edges.py || { echo "LANE3_FAIL test_kg_edges.py"; bad=1; }
  echo "--- paper_numbers.py (requires release examples from build stage) ---"
  run_timed "paper_numbers.py" python3 checks/paper_numbers.py || { echo "LANE3_FAIL paper_numbers.py"; bad=1; }
  echo "--- paper_claims.py ---"
  run_timed "paper_claims.py" python3 checks/paper_claims.py || { echo "LANE3_FAIL paper_claims.py"; bad=1; }
  echo "--- paper_format.py ---"
  run_timed "paper_format.py" python3 checks/paper_format.py || { echo "LANE3_FAIL paper_format.py"; bad=1; }
  echo "--- paper_prose.py ---"
  run_timed "paper_prose.py" python3 checks/paper_prose.py || { echo "LANE3_FAIL paper_prose.py"; bad=1; }
  echo "--- readme_features.py ---"
  run_timed "readme_features.py" python3 checks/readme_features.py || { echo "LANE3_FAIL readme_features.py"; bad=1; }
  echo "--- stitch_coverage_floor.py ---"
  run_timed "stitch_coverage_floor.py" python3 checks/stitch_coverage_floor.py || { echo "LANE3_FAIL stitch_coverage_floor.py"; bad=1; }
  echo "--- formula_units_ceiling.py ---"
  run_timed "formula_units_ceiling.py" python3 checks/formula_units_ceiling.py || { echo "LANE3_FAIL formula_units_ceiling.py"; bad=1; }
  echo "--- units_symbol_audit.py ---"
  run_timed "units_symbol_audit.py" python3 tools/units_symbol_audit.py --strict || { echo "LANE3_FAIL units_symbol_audit.py"; bad=1; }
  echo "--- map_duplicates.py ---"
  run_timed "map_duplicates.py" python3 tools/map_duplicates.py --strict || { echo "LANE3_FAIL map_duplicates.py"; bad=1; }
  echo "--- map_orphans.py ---"
  run_timed "map_orphans.py" python3 tools/map_orphans.py --strict || { echo "LANE3_FAIL map_orphans.py"; bad=1; }
  echo "--- wiring_audit.py ---"
  run_timed "wiring_audit.py" python3 tools/wiring_audit.py --strict || { echo "LANE3_FAIL wiring_audit.py"; bad=1; }
  echo "--- unanchored_nodes.py ---"
  run_timed "unanchored_nodes.py" python3 tools/unanchored_nodes.py --strict || { echo "LANE3_FAIL unanchored_nodes.py"; bad=1; }
  echo "--- support_sources.py ---"
  run_timed "support_sources.py" python3 checks/support_sources.py || { echo "LANE3_FAIL support_sources.py"; bad=1; }
  echo "--- cli_refuses.py ---"
  run_timed "cli_refuses.py" python3 checks/cli_refuses.py || { echo "LANE3_FAIL cli_refuses.py"; bad=1; }
  echo "--- no_unseeded_random.py ---"
  run_timed "no_unseeded_random.py" python3 checks/no_unseeded_random.py || { echo "LANE3_FAIL no_unseeded_random.py"; bad=1; }
  echo "--- goal_features.py ---"
  run_timed "goal_features.py" python3 checks/goal_features.py || { echo "LANE3_FAIL goal_features.py"; bad=1; }
  echo "--- finding_elephant_line.py ---"
  run_timed "finding_elephant_line.py" python3 checks/finding_elephant_line.py || { echo "LANE3_FAIL finding_elephant_line.py"; bad=1; }
  echo "--- embeddings_fresh.py ---"
  run_timed "embeddings_fresh.py" python3 checks/embeddings_fresh.py || { echo "LANE3_FAIL embeddings_fresh.py"; bad=1; }
  echo "--- tree_contract.py ---"
  run_timed "tree_contract.py" python3 checks/tree_contract.py || { echo "LANE3_FAIL tree_contract.py"; bad=1; }
  echo "--- insights_contract.py ---"
  run_timed "insights_contract.py" python3 checks/insights_contract.py || { echo "LANE3_FAIL insights_contract.py"; bad=1; }
  echo "--- dip_reports.py ---"
  run_timed "dip_reports.py" python3 checks/dip_reports.py || { echo "LANE3_FAIL dip_reports.py"; bad=1; }
  echo "--- map_contract.py ---"
  run_timed "map_contract.py" python3 checks/map_contract.py || { echo "LANE3_FAIL map_contract.py"; bad=1; }
  echo "--- budget_ledger.py ---"
  run_timed "budget_ledger.py" python3 checks/budget_ledger.py || { echo "LANE3_FAIL budget_ledger.py"; bad=1; }
  echo "--- capacity_two_answers.py ---"
  run_timed "capacity_two_answers.py" python3 checks/capacity_two_answers.py || { echo "LANE3_FAIL capacity_two_answers.py"; bad=1; }
  echo "--- flow_mass_ledger.py ---"
  run_timed "flow_mass_ledger.py" python3 checks/flow_mass_ledger.py --selftest || { echo "LANE3_FAIL flow_mass_ledger.py"; bad=1; }
  echo "--- division_spectrum.py ---"
  run_timed "division_spectrum.py" python3 checks/division_spectrum.py --selftest || { echo "LANE3_FAIL division_spectrum.py"; bad=1; }
  echo "--- artifact_name_matches_measured.py ---"
  run_timed "artifact_name_matches_measured.py" python3 checks/artifact_name_matches_measured.py --selftest || { echo "LANE3_FAIL artifact_name_matches_measured.py"; bad=1; }
  echo "--- commutator_map.py ---"
  run_timed "commutator_map.py" python3 checks/commutator_map.py || { echo "LANE3_FAIL commutator_map.py"; bad=1; }
  return $bad
}

do_exp() {
  section "Эксперименты (3 параллельных ланы; отчёт в порядке 1-2-3)"
  # Аудит №4/№3 + владелец: серийный do_exp тянул гейт. Ланы независимы:
  # каждая проверка — отдельный процесс; тяжёлые симуляции разложены по ланам
  # 1-2, аудиты дерева — лана 3. Отчёт печатается в фиксированном порядке
  # 1-2-3, не по времени завершения: имена провалов явные (LANE*_FAIL),
  # первый провал по порядку сохраняется rc-агрегацией.
  local rc=0 p1 p2 p3 l1 l2 l3
  l1=$(mktemp); l2=$(mktemp); l3=$(mktemp)
  exp_lane1 >"$l1" 2>&1 & p1=$!
  exp_lane2 >"$l2" 2>&1 & p2=$!
  exp_lane3 >"$l3" 2>&1 & p3=$!
  wait "$p1" || rc=1
  wait "$p2" || rc=1
  wait "$p3" || rc=1
  echo "== лана 1 =="; cat "$l1"
  echo "== лана 2 =="; cat "$l2"
  echo "== лана 3 =="; cat "$l3"
  # Причина провала лана обязана дожить до аннотаций раннера: gate.log без
  # токена нечитаем, а конкретный код провала проверки (например,
  # `FAIL INSTRUMENT: сборка песочницы rc=...` из commutator_map.py) тонет в
  # полном лан-логе -- красный раннер оставался без причины (цикл 996).
  # Продуктовый маркер, не фикстурный шум: не более одной строки на лан.
  if [ "$rc" -ne 0 ]; then
    local i lf first_fail
    for i in 1 2 3; do
      eval "lf=\$l$i"
      first_fail=$(grep -B6 -m1 "LANE${i}_FAIL" "$lf" 2>/dev/null | tr "\n" " " | cut -c1-400)
      [ -n "$first_fail" ] && echo ">>> ПРИЧИНА LANE$i: $first_fail"
    done
  fi
  rm -f "$l1" "$l2" "$l3"
  return $rc
}

# Not part of `all`: the three simulations take ~25 minutes each.
# Run explicitly when the tables in laws/Medium/{Budget,Corrected,Child}.lean change.
do_models() {
  section "Модели из laws/Medium (Budget, Corrected, Child)"
  # Таблицы в Budget.lean и Corrected.lean были помечены [UNVERIFIED]: числа не
  # воспроизводились ни одним скриптом. Здесь они воспроизводятся.
  #
  # M0: каждая проверка размечена таймером и пишет длительность в леджер
  # (lab/perf-ledger.jsonl). Конвейер `python3 ... | tail -8 || rc=$?` оставлен
  # как был: rc и вывод проверок не меняются, добавлена только запись.
  local rc=0 t0
  echo "--- budget_model.py ---"
  t0=$(date +%s)
  python3 checks/budget_model.py 2>&1 | tail -8 || rc=$?
  perf_ledger_add models budget_model.py "$(( $(date +%s) - t0 ))" "$rc"
  echo
  echo "--- corrected_model.py ---"
  t0=$(date +%s)
  python3 checks/corrected_model.py 2>&1 | tail -8 || rc=$?
  perf_ledger_add models corrected_model.py "$(( $(date +%s) - t0 ))" "$rc"
  echo
  echo "--- room_model.py ---"
  t0=$(date +%s)
  python3 checks/room_model.py 2>&1 | tail -8 || rc=$?
  perf_ledger_add models room_model.py "$(( $(date +%s) - t0 ))" "$rc"
  echo
  # M1: три независимых слоя одного стационарного sd (формула непрерывного
  # предела, перенос дискретной цепи, Монте-Карло). Полный скан всех строк
  # таблиц в гейт не влезает по времени: здесь selftest и одна фиксированная
  # строка, а `--scan` — отдельная документированная команда.
  echo "--- budget_analytic.py --gate ---"
  t0=$(date +%s)
  python3 checks/budget_analytic.py --gate 2>&1 | tail -14 || rc=$?
  perf_ledger_add models budget_analytic.py "$(( $(date +%s) - t0 ))" "$rc"
  echo
  echo "--- perf_ledger_tests.py ---"
  python3 checks/perf_ledger_tests.py || { echo "MODELS_FAIL perf_ledger_tests.py"; rc=1; }
  echo
  echo "--- perf_baseline.py --selftest ---"
  python3 tools/perf_baseline.py --selftest || { echo "MODELS_FAIL perf_baseline.py --selftest"; rc=1; }
  return $rc
}

do_lab() {
  section "Lab: тесты control plane (lab/tests)"
  # Аудит №3 P0-6: lab/tests не входили в обязательную регрессию — гейт мог
  # быть зелёным при сломанном control plane (claim/submit/migration).
  # Секция независима, идёт в группе 1 параллельно остальным.
  # 861aw: полный вывод unittest — во временный файл. Конвейер `| tail -15`
  # прятал traceback-и провалов до итоговой строки: красная секция была без
  # диагностики (PR #20 разбирался вручную по /root/pr20-lab-full.log).
  # При провале печатаем хвост 60 строк и путь к полному логу (файл живёт),
  # при успехе — прежние 15 строк. Ненулевой rc selftest или unittest краснит секцию.
  local out rc
  # P-009: the user-facing verify CLI is executed in the canonical lab section,
  # not only documented or called by the optional fast workflow.
  python3 lab/cli/main.py verify selftest --json
  rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "    FAIL: Verification Plane selftest rc=$rc"
    return "$rc"
  fi
  out=$(mktemp /tmp/marfagenez-lab-XXXXXXXX.log)
  python3 -m unittest discover -s lab/tests -t . >"$out" 2>&1
  rc=$?
  if [ "$rc" -eq 0 ]; then
    tail -15 "$out"
    rm -f "$out"
  else
    tail -60 "$out"
    echo "    FAIL: lab/tests rc=$rc; полный лог: $out"
  fi
  return "$rc"
}

do_verus() {
  section "Verus: целочисленные законы"
  # docs/CLAIMS.md:90 заявляет «Verus — 41 verified», :110 даёт команду
  # `verus verus/integer_laws.rs`. Заявление было без проверки: в этом файле
  # слово verus не встречалось ни разу, и провал Verus был невидим.
  #
  # Отсутствие verus в PATH -- провал, а не пропуск: заявление без проверки
  # и есть дефект (GOAL.md §4: формулировка сильнее статуса -- дефект).
  if ! command -v verus >/dev/null 2>&1; then
    echo "    FAIL: verus не найден в PATH"
    return 1
  fi
  local out rc
  out=$(mktemp)
  verus verus/integer_laws.rs >"$out" 2>&1
  rc=$?
  grep -E 'verification results|error' "$out" | tail -5
  rm -f "$out"
  # Целочисленные законы обязаны совпадать с их Rust-копиями (аналитик, ветка C):
  # нормализация пробелов и комментариев, только пары с общим исполняемым телом.
  python3 checks/verus_copies_match.py || rc=1
  return $rc
}

do_kg() {
  section "Граф знаний (инварианты и ссылки)"
  local out rc_check=0 rc_regress=0 rc_edges=0 rc_price=0 rc_selftest=0 rc=0

  # Проверка самой fail-closed обёртки на искусственных rc.
  if [ "${KG_GATE_SELFTEST:-0}" != 1 ]; then
    python3 checks/gate_kg_fail_closed.py --selftest || rc_selftest=$?
  fi

  out=$(mktemp) || {
    echo "KG_SECTION_RED rc=1 (check=125 regress=125 edges=125 price=125 selftest=$rc_selftest)"
    return 1
  }

  python3 kg/kg.py check --refs >"$out" 2>&1
  rc_check=$?
  tail -20 "$out"
  grep -q "FAIL" "$out" && rc_check=1

  : >"$out"
  python3 kg/regress.py >"$out" 2>&1
  rc_regress=$?
  cat "$out"
  grep -q "FAIL" "$out" && rc_regress=1

  echo "--- kg_edges.py ---"
  : >"$out"
  python3 checks/kg_edges.py >"$out" 2>&1
  rc_edges=$?
  cat "$out"
  grep -q "FAIL" "$out" && rc_edges=1

  # P-167: витрина противоречий обязана быть пересчитана из источника. Здесь, а не
  # в preflight, осознанно: сейчас она красная ПО ДЕЛУ (в графе 927 рёбер и живое
  # ребро C-005 -refutes-> C-007, а витрина пуста), и зелёный preflight не должен
  # покупаться отключением этой строки молча.
  echo "--- kg_contradictions_fresh.py ---"
  : >"$out"
  python3 checks/kg_contradictions_fresh.py >"$out" 2>&1
  rc_contra=$?
  cat "$out"
  grep -q "RED" "$out" && rc_contra=1

  # F2: цена обязана быть производной функции значения, а не правилом по флагу.
  : >"$out"
  python3 checks/bridge_price_derivative.py >"$out" 2>&1
  rc_price=$?
  cat "$out"
  grep -q "FAIL" "$out" && rc_price=1

  rm -f "$out"
  [ "$rc_check" -eq 0 ] || rc=1
  [ "$rc_regress" -eq 0 ] || rc=1
  [ "$rc_edges" -eq 0 ] || rc=1
  [ "$rc_price" -eq 0 ] || rc=1
  [ "$rc_contra" -eq 0 ] || rc=1
  [ "$rc_selftest" -eq 0 ] || rc=1

  if [ "$rc" -ne 0 ]; then
    [ "$rc_edges" -eq 0 ] || echo "KG_FAIL kg_edges.py (rc=$rc_edges)"
    [ "$rc_price" -eq 0 ] || echo "KG_FAIL bridge_price_derivative.py (rc=$rc_price)"
    [ "$rc_contra" -eq 0 ] || echo "KG_FAIL kg_contradictions_fresh.py (rc=$rc_contra)"
    [ "$rc_selftest" -eq 0 ] || echo "KG_FAIL gate_kg_fail_closed.py (rc=$rc_selftest)"
    echo "KG_SECTION_RED rc=$rc (check=$rc_check regress=$rc_regress edges=$rc_edges price=$rc_price selftest=$rc_selftest)"
    return 1
  fi
  echo "KG_SECTION_GREEN (check=0 regress=0 edges=0 price=0 selftest=0)"
  return 0
}


do_claims() {
  section "Проверки утверждений (verify_all.js)"
  # Schema-2 GREEN-kэш: execution-start source sha, exit-0, raw seed, Node/platform,
  # regex и helper bytes связаны в ключ. Red/nonzero/corrupt/expired никогда не hit’ят.
  # TTL 7 дней; MARFA_NODE_CACHE_LIVE=1 и любое изменение source дают живой прогон.
  local out rc node_rc verdict_ok seed success_re failure_re lookup_sha src_sha
  seed=20250101
  success_re='ALL CLAIMS VERIFIED'
  failure_re='^FAIL'
  out=$(mktemp)
  verdict_ok=1
  if command -v node >/dev/null 2>&1; then
    lookup_sha=$(sha256sum "$PWD/checks/verify_all.js" | cut -d' ' -f1)
    if python3 checks/node_verdict_cache.py lookup \
      --check claims --source "$PWD/checks/verify_all.js" --source-sha256 "$lookup_sha" \
      --seed "$seed" --success-regex "$success_re" --failure-regex "$failure_re" \
      --cache-dir "$ROOT/core/target/node-verdict-cache" >"$out"; then
      tail -4 "$out"
      rm -f "$out"
      return 0
    fi
    # Hash именно начала execution; mid-run edit делает следующий lookup miss.
    src_sha=$(sha256sum "$PWD/checks/verify_all.js" | cut -d' ' -f1)
    env -u NODE_OPTIONS node "$PWD/checks/verify_all.js" --seed "$seed" >"$out" 2>&1
    rc=$?
    node_rc=$rc
    if [ "$node_rc" -ne 0 ]; then verdict_ok=0; fi
  else
    local win
    win=$(wslpath -w "$PWD/checks/verify_all.js")
    powershell.exe -NoProfile -Command "Remove-Item Env:NODE_OPTIONS -ErrorAction SilentlyContinue; node '$win' --seed '$seed'" >"$out" 2>&1
    rc=$?
    node_rc=$rc
    # rc powershell meaningless; fallback остаётся grep-only и никогда не store’ится.
  fi
  tail -4 "$out"
  if [ "$verdict_ok" -eq 1 ] && grep -q "$success_re" "$out" && ! grep -q "$failure_re" "$out"; then
    rc=0
    if command -v node >/dev/null 2>&1; then
      python3 checks/node_verdict_cache.py store \
        --check claims --source "$PWD/checks/verify_all.js" --source-sha256 "$src_sha" \
        --seed "$seed" --success-regex "$success_re" --failure-regex "$failure_re" \
        --cache-dir "$ROOT/core/target/node-verdict-cache" \
        --output "$out" --node-rc "$node_rc" || \
        echo "NODE_VERDICT_CACHE_WARN claims store failed; live verdict remains green"
    fi
  else
    rc=1
    if command -v node >/dev/null 2>&1; then
      python3 checks/node_verdict_cache.py invalidate \
        --check claims --source "$PWD/checks/verify_all.js" --source-sha256 "$src_sha" \
        --seed "$seed" --success-regex "$success_re" --failure-regex "$failure_re" \
        --cache-dir "$ROOT/core/target/node-verdict-cache" || \
        echo "NODE_VERDICT_CACHE_WARN claims invalidate failed"
    fi
  fi
  rm -f "$out"
  return $rc
}

do_audit() {
  section "Аудит численных утверждений (audit.js)"
  # Тот же schema-2 contract; audit.js печатает explicit ALL CLAIMS VERIFIED только при all-pass.
  local out rc node_rc verdict_ok seed success_re failure_re lookup_sha src_sha
  seed=20250101
  success_re='ALL CLAIMS VERIFIED'
  failure_re='^FAIL'
  out=$(mktemp)
  verdict_ok=1
  if command -v node >/dev/null 2>&1; then
    lookup_sha=$(sha256sum "$PWD/checks/audit.js" | cut -d' ' -f1)
    if python3 checks/node_verdict_cache.py lookup \
      --check audit --source "$PWD/checks/audit.js" --source-sha256 "$lookup_sha" \
      --seed "$seed" --success-regex "$success_re" --failure-regex "$failure_re" \
      --cache-dir "$ROOT/core/target/node-verdict-cache" >"$out"; then
      tail -4 "$out"
      rm -f "$out"
      return 0
    fi
    src_sha=$(sha256sum "$PWD/checks/audit.js" | cut -d' ' -f1)
    env -u NODE_OPTIONS node "$PWD/checks/audit.js" --seed "$seed" >"$out" 2>&1
    rc=$?
    node_rc=$rc
    if [ "$node_rc" -ne 0 ]; then verdict_ok=0; fi
  else
    local win
    win=$(wslpath -w "$PWD/checks/audit.js")
    powershell.exe -NoProfile -Command "Remove-Item Env:NODE_OPTIONS -ErrorAction SilentlyContinue; node '$win' --seed '$seed'" >"$out" 2>&1
    rc=$?
    node_rc=$rc
  fi
  tail -4 "$out"
  if [ "$verdict_ok" -eq 1 ] && grep -q "$success_re" "$out" && ! grep -q "$failure_re" "$out"; then
    rc=0
    if command -v node >/dev/null 2>&1; then
      python3 checks/node_verdict_cache.py store \
        --check audit --source "$PWD/checks/audit.js" --source-sha256 "$src_sha" \
        --seed "$seed" --success-regex "$success_re" --failure-regex "$failure_re" \
        --cache-dir "$ROOT/core/target/node-verdict-cache" \
        --output "$out" --node-rc "$node_rc" || \
        echo "NODE_VERDICT_CACHE_WARN audit store failed; live verdict remains green"
    fi
  else
    rc=1
    if command -v node >/dev/null 2>&1; then
      python3 checks/node_verdict_cache.py invalidate \
        --check audit --source "$PWD/checks/audit.js" --source-sha256 "$src_sha" \
        --seed "$seed" --success-regex "$success_re" --failure-regex "$failure_re" \
        --cache-dir "$ROOT/core/target/node-verdict-cache" || \
        echo "NODE_VERDICT_CACHE_WARN audit invalidate failed"
    fi
  fi
  rm -f "$out"
  return $rc
}

do_export() {
  section "Экспорт в визуализатор"
  python3 checks/export.py
}

do_agents() {
  section "Контракт агента"
  # Состояние агента -- часть контракта, а не дневник. AGENT_STATE.md обязан
  # отражать последний коммит: иначе следующий агент читает память, которая
  # врёт о том, где проект.
  #
  # Сравнение по истории Git, а не по времени файла: после clone/checkout/
  # переноса workspace mtime врёт. Оба файла в одном коммите -- зелёный.
  local rc=0
  if [ ! -f AGENTS.md ]; then
    echo "    FAIL: нет AGENTS.md (на него ссылаются checks/contract.py,"
    echo "          checks/experiment.py, checks/result.py)"
    rc=1
  else
    local s
    for s in 1 2 3 4 5 6; do
      if ! grep -qE "^## §${s}[ .]" AGENTS.md; then
        echo "    FAIL: в AGENTS.md нет раздела §$s"
        rc=1
      fi
    done
  fi
  if [ ! -f docs/agent/AGENT_STATE.md ]; then
    echo "    FAIL: нет docs/agent/AGENT_STATE.md"
    rc=1
  else
    # Состояние обязано быть не старше последнего содержательного коммита.
    # Раньше требовалось точное равенство с HEAD, и это было невыполнимо:
    # любой коммит, который не трогает AGENT_STATE.md (запись прогона,
    # правка журнала), делал гейт красным, и обойти это можно было только
    # подмешивая пустую правку состояния в каждый коммит. Гейт, который
    # требует врать в файле состояния, защищает не правду, а ритуал.
    #
    # Теперь: состояние должно быть предком HEAD (или самим HEAD), а
    # коммиты между ними не должны трогать код модели, законы и проверки.
    # Запись прогона в results/ состояние не меняет - прогон ничего не
    # говорит о том, где проект.
    local head state
    head=$(git rev-parse HEAD)
    state=$(git log -1 --format=%H -- docs/agent/AGENT_STATE.md)
    if [ -z "$state" ]; then
      echo "    FAIL: docs/agent/AGENT_STATE.md не закоммичен"
      rc=1
    elif ! git merge-base --is-ancestor "$state" HEAD 2>/dev/null; then
      echo "    FAIL: docs/agent/AGENT_STATE.md не является предком HEAD"
      echo "          HEAD:  $head"
      echo "          state: $state"
      rc=1
    elif [ "$head" != "$state" ]; then
      local drift
      drift=$(git diff --name-only "$state"..HEAD -- \
        core laws verus checks run.sh AGENTS.md 2>/dev/null)
      if [ -n "$drift" ]; then
        echo "    FAIL: состояние отстало от изменения модели, законов или проверок"
        echo "          state: $state"
        echo "          изменилось после него:"
        echo "$drift" | sed 's/^/            /'
        echo "          обнови docs/agent/AGENT_STATE.md и закоммить вместе с изменением"
        rc=1
      fi
    fi
  fi
  return $rc
}

# ---------------------------------------------------------------------------

# Диспетчер `all` обязан сохранять первый провал: голый `|| RC=$?` затирал
# его следующим успехом. Проверка подменяет `do_*` заглушками и смотрит на
# пару (баннер, код), поэтому ловит регрессию в самом `case`, а не только
# в функциях.
# B9: периодический экзамен recall (по требованию; НЕ в preflight и НЕ в `all`).
# Подкладывает 8 классов оплаченных дефектов в живое дерево и требует, чтобы
# назначенные чекеры краснели; отчёт — docs/agent/GATE-RECALL.md.
do_recall() {
  echo "=== B9: экзамен recall гейта ==="
  python3 checks/gate_recall_exam.py --write
}

# PR-04 (M-91): неисправности КАНАЛА против секций гейта. Тяжёлая часть живёт
# здесь, а не в preflight (GS-01/Q-035): каталог строит фикстуры из живого
# дерева — настоящую блокировку sqlite, настоящий timeout, настоящий обрезанный
# JSONL — и гоняет их через `keep`/`preflight_check`, извлечённые из этого же
# файла. В preflight стоит только `--selftest`.
do_honesty() {
  section "Честность артефактов (artifact_honesty)"
  echo "    артефакт не утверждает больше, чем проверено: provisional=false требует"
  echo "    совпадения байтов ревью, not_applicable — названной причины"
  python3 checks/artifact_honesty.py || return 1
  echo "    selftest: обе стороны (подложенные H1..H8 краснеют, честный молчит)"
  python3 checks/artifact_honesty.py --selftest || return 1
}

do_gatefault() {
  section "Неисправности канала против секций гейта (PR-04 / M-91)"
  local rc=0 code
  python3 checks/gate_fault_injection.py --matrix || rc=$?
  # Артефакт обязан не отставать от дерева: матрица, собранная на другом run.sh,
  # врёт про покрытие молча. Первый провал не затирается вторым.
  python3 checks/gate_fault_injection.py --check || { code=$?; [ "$rc" -ne 0 ] || rc=$code; }
  if [ "$rc" -ne 0 ]; then
    echo "    FAIL: каталог неисправностей канала не держит матрицу (rc=$rc)"
    return 1
  fi
  return 0
}

do_dispatcher() {
  echo "=== диспетчер и integrity: первый провал не теряется ==="
  local rc=0 code
  python3 checks/dispatcher.py || rc=$?
  python3 checks/ingest_integrity.py || { code=$?; [ "$rc" -ne 0 ] || rc=$code; }
  python3 checks/runtime_integrity.py || { code=$?; [ "$rc" -ne 0 ] || rc=$code; }
  python3 checks/kg_transaction_integrity.py || { code=$?; [ "$rc" -ne 0 ] || rc=$code; }
  python3 checks/bridge_integrity.py || { code=$?; [ "$rc" -ne 0 ] || rc=$code; }

  if ! command -v shellcheck >/dev/null 2>&1; then
    echo "    FAIL: shellcheck не найден в PATH"
    [ "$rc" -ne 0 ] || rc=1
  else
    local sc_out
    sc_out=$(shellcheck -f gcc -S warning run.sh 2>&1 || true)
    if printf '%s\n' "$sc_out" | grep -E 'SC2034|SC2154'; then
      echo "    FAIL: shellcheck обнаружил неиспользуемую или неинициализированную переменную"
      [ "$rc" -ne 0 ] || rc=1
    fi
    shellcheck -S error run.sh || { code=$?; [ "$rc" -ne 0 ] || rc=$code; }
  fi
  return "$rc"
}


# Дешёвые детерминированные проверки до сборок и тяжёлых экспериментов.
# --no-test-count не запускает ещё один cargo test в холодном окружении.
PREFLIGHT_FAILED=""
PREFLIGHT_SKIPPED=""
preflight_check() {
  local label="$1"; shift
  PREFLIGHT_RUN=$((PREFLIGHT_RUN + 1))
  local started ended rc
  started=$(date +%s)
  "$@"
  rc=$?
  ended=$(date +%s)
  echo "    [preflight $label: $((ended-started))с, rc=$rc]"
  # BS-0.1 (CODE-2026-0022): секунды каждой preflight-проверки — в леджер
  # (section=preflight; топ-10 по леджеру, не по прозе). Запись не меняет rc.
  perf_ledger_add preflight "$label" "$((ended-started))" "$rc"
  if [ "$rc" -eq 3 ]; then
    # «Проверять нечего» — не провал и не зелёный: состояние лаборатории
    # (lab/state/control.db) не версионируется, в чистом клоне его нет (P-091).
    echo "PREFLIGHT_SKIP $label (нет состояния)"
    PREFLIGHT_SKIPPED="$PREFLIGHT_SKIPPED $label"
    return 0
  fi
  if [ "$rc" -ne 0 ]; then
    echo "PREFLIGHT_FAIL $label (rc=$rc)"
    PREFLIGHT_FAILED="$PREFLIGHT_FAILED $label"
  fi
  return 0
}
run_preflight() {
  if [ "${MARFAGENEZ_SKIP_PREFLIGHT:-0}" = 1 ]; then
    echo "PREFLIGHT_SKIPPED: dispatcher fixture"
    return 0
  fi
  PREFLIGHT_FAILED=""
  PREFLIGHT_SKIPPED=""
  PREFLIGHT_RUN=0
  # The banner is derived from the calls below, not typed: a literal drifted
  # once (19 calls printed as 18) and a green gate hid the discrepancy.
  # 02.12: grep по файлу считал и те проверки, что стояли ПОСЛЕ return 0 и не
  # исполнялись никогда (10 штук). Теперь печатается число ФАКТИЧЕСКИ
  # исполненных, а расхождение с числом найденных в файле — красный.
  local preflight_total
  preflight_total=$(grep -cE '^[[:space:]]*preflight_check[[:space:]]' "$0")
  section "Preflight: дешёвые проверки до тяжёлого гейта"
  preflight_check log_check python3 checks/log_check.py --no-test-count
  # 1422 (Q-142, аудит E1/T6): новый prereg обязан нести замороженные ДО прогона поля
  # MDE/min_events/seed_rule (power-contract); frozen-prereg перечислены в GRANDFATHERED прибора.
  preflight_check power_contract python3 checks/power.py --gate
  preflight_check power_contract_selftest python3 checks/power.py --selftest
  preflight_check readout_lock python3 checks/readout_lock.py
  preflight_check readout_lock_selftest python3 checks/readout_lock.py --selftest
  preflight_check doc_numbers python3 checks/doc_numbers.py
  # FINDING-2139: у испытания (assay) есть закрытая форма ⌈1/(wear − repair·intake·g)⌉.
  # Константы берутся из core/src/lineage.rs, пять замеров FINDING-2136 обязаны сойтись:
  # плато 16 — значение формы при ḡ = 0.2241, а не потолок мутации.
  preflight_check assay_closed_form python3 checks/assay_closed_form.py
  preflight_check assay_closed_form_selftest python3 checks/assay_closed_form.py --selftest
  # Q-57 (cycle 1342): edge test "canalization vs security". The gate runs only the selftest:
  # without a declared model (lab/canalization-model.json) the probe must answer SKIP rc=3, and
  # turning that into a red would mean demanding a measurement where no model exists yet.
  preflight_check canalization_edge_selftest python3 checks/canalization_edge.py --selftest
  preflight_check anchor_quotes python3 literature/anchors/check_anchors.py
  preflight_check campaign_schema python3 checks/campaign_schema.py
  preflight_check campaign_schema_selftest python3 checks/campaign_schema.py --selftest
  # M1: аналитический слой budget-модели. Гейт гоняет selftest; полный скан
  # всех строк таблиц — отдельная команда `python3 checks/budget_analytic.py --scan`.
  preflight_check budget_analytic_selftest python3 checks/budget_analytic.py --selftest
  # M2a: параллельный раннер сеток. Цена — около 2 с, и она окупается: серийная сетка в 10 раз
  # больше стоит 17 с, та же сетка на 4 потоках — 4.6 с (замер прогонами, не обещание).
  preflight_check parallel_grid_selftest python3 checks/parallel.py --selftest
  preflight_check orphan_submissions_selftest python3 tools/orphan_submissions.py --selftest
  # P-199: отмена задачи с исчезнувшим исполнителем (reap-таймаут + идемпотентный cancel).
  preflight_check p199_cancel_timeout python3 checks/p199_cancel_timeout.py
  preflight_check lean_leaf_goals_selftest python3 tools/lean_leaf_goals.py --selftest
  preflight_check lean_blueprint_selftest python3 tools/lean_blueprint.py --selftest
  preflight_check lean_cleanroom_selftest python3 checks/lean_cleanroom.py --selftest
  preflight_check lean_tcb python3 checks/lean_tcb.py
  preflight_check lean_tcb_selftest python3 checks/lean_tcb.py --selftest
  # FINDING-2036: замер witness-флюкса (1181) и Lean-модуль не разъезжаются.
  preflight_check witness_gen python3 tools/gen_witness_lean.py --check
  preflight_check witness_lean python3 checks/witness_lean.py
  preflight_check witness_lean_selftest python3 checks/witness_lean.py --selftest
  # E0.1a: потолок каскада (R0 <= k-1, depth <= k) — свежесть артефакта и selftest прибора.
  # --gate осознанно НЕ в гейте: это легальность confirmatory-прогона, на текущем мире
  # (k=2) он обязан быть красным (T1: R0 <= 1 всегда), а не свойством дерева.
  preflight_check cascade_ceiling python3 checks/cascade_ceiling.py --check
  preflight_check cascade_ceiling_selftest python3 checks/cascade_ceiling.py --selftest
  # MATH-CONTOUR-001: точный ресурсный пилот; без Rust-симуляции и эмпирического клейма.
  preflight_check resource_margin python3 checks/resource_margin.py --check
  preflight_check resource_margin_selftest python3 checks/resource_margin.py --selftest
  # MATH-PILOT-02: exact finite closure/RAF/mass/step separation; no Rust/evolution run.
  preflight_check closure_separation_selftest python3 checks/closure_separation.py --selftest
  preflight_check closure_separation python3 checks/closure_separation.py --check
  preflight_check tool_artifacts python3 checks/tool_artifacts.py
  preflight_check instruction_consistency python3 checks/instruction_consistency.py
  preflight_check instruction_consistency_selftest python3 checks/instruction_consistency.py --selftest
  preflight_check lean_lab_contract python3 checks/lean_lab_contract.py
  preflight_check protocol_checks python3 checks/protocol_checks.py
  preflight_check doc_links python3 checks/doc_links.py
  preflight_check cot_organization_selftest python3 checks/organization.py --selftest
  preflight_check chemoton_knockout python3 checks/chemoton_knockout.py
  preflight_check chemoton_knockout_selftest python3 checks/chemoton_knockout.py --selftest
  preflight_check net_diff_preflight python3 checks/net_diff.py --preflight
  preflight_check net_diff_selftest python3 checks/net_diff.py --selftest
  # net_export: экспорт мира в сеть — настоящий вызов (во /tmp, чтобы preflight не писал в results/)
  rm -rf /tmp/marfagenez-nets-preflight && \
    preflight_check net_export python3 tools/net_export.py --out /tmp/marfagenez-nets-preflight
preflight_check payload_charset python3 checks/payload_charset.py
# 07.12: свободное место на хосте — в preflight, а не только в секции disk.
# Диск, кончившийся между прогонами, выглядел как сломанный репозиторий.
preflight_check disk_free python3 tools/disk_guard.py --check
# 09.12: память ноутбука — такое же ограничение, как диск, и так же проверяется, а не
# напоминается владельцем. Владелец жаловался 08.12 на >10 ГБ; лимит .wslconfig = 8 ГБ.
preflight_check host_memory python3 checks/host_memory.py
preflight_check host_memory_selftest python3 checks/host_memory.py --selftest
preflight_check crash_dumps python3 checks/crash_dumps.py
preflight_check crash_dumps_selftest python3 checks/crash_dumps.py --selftest
# 13.12: допущения о машине разработчика — реестр, а не привычка. Проверка, которая трогает
# /root, /mnt/c, /proc или зовёт git, обязана быть названа в lab/machine-assumptions.json
# вместе с тем, что она делает там, где этого места нет (P-209: копия без .git).
preflight_check machine_agnostic python3 checks/machine_agnostic.py
preflight_check machine_agnostic_selftest python3 checks/machine_agnostic.py --selftest
preflight_check gate_protects python3 checks/gate_protects.py
preflight_check gate_protects_selftest python3 checks/gate_protects.py --selftest
# 1161: привезённая теорема (порог усиление×задержка, Bellman–Cooke 1963) стала прибором с
# границей: она судит ЛИНЕАРИЗАЦИЮ контура починки, а не жизнь организма.
preflight_check delay_threshold python3 checks/delay_threshold.py
preflight_check delay_threshold_selftest python3 checks/delay_threshold.py --selftest
# 1168: привезённое утверждение «замкнутая RAF есть организация» проверено перебором на
# наших сетях; выяснилось, что вердикт зависит от прочтения замкнутости (см. вывод).
preflight_check closed_raf_organization python3 checks/closed_raf_organization.py
preflight_check closed_raf_organization_selftest python3 checks/closed_raf_organization.py --selftest
preflight_check inhibition_fixpoints_selftest python3 checks/inhibition_fixpoints.py --selftest
preflight_check two_level_check python3 tools/two_level_check.py
preflight_check consumption_outcomes_selftest python3 checks/consumption_outcomes.py --selftest
# 1198: min_slack оказался масштабом свидетеля (инертная молекула удваивает число). Замена — LP-маргинал
# t* по Гордану: max t при net >= t, столбцы — реакции плюс приток еды и стоки; инвариантен к инертной zz.
preflight_check slack_margin_selftest python3 tools/slack_margin.py --selftest
# 1169: долг «два прочтения RA под одним именем» стал числом под храповиком: расхождений
# ровно одно, и оно минимальное (еда как катализатор, не участвующая в реакциях).
preflight_check ra_readings python3 checks/ra_readings.py
preflight_check ra_readings_selftest python3 checks/ra_readings.py --selftest
preflight_check gen_status_fresh python3 tools/gen_status.py --check
# Волна 0 (`EXPERIMENT-EFFICIENCY-001`, аудит "импакт на единицу времени"): у
# прибора времени появился срок годности. `docs/performance/BASELINE.md` к 19.12
# описывал 2 декабря: в его отпечатке 48 записей при latest_ts
# 2026-12-02T23:31:31Z, а в леджере 149094 - разрыв 16 суток. Отчёт был, а
# прибора не было. Без допуска строгий `--check` краснел бы на каждой новой
# записи леджера, то есть всегда, и его бы отключили; допуск (`--lag`,
# `--ttl-hours`) - это срок годности, а не ослабление: отставший сильнее отчёт
# по-прежнему краснеет и называет отставание числом.
preflight_check perf_baseline_fresh python3 tools/perf_baseline.py --check --lag 5000 --ttl-hours 48
preflight_check node_verdict_cache_selftest python3 checks/node_verdict_cache.py --selftest
preflight_check gate_sections python3 tools/gate_sections.py
preflight_check gate_sections_selftest python3 tools/gate_sections.py --selftest
preflight_check log_tags python3 checks/log_tags.py
preflight_check log_tags_selftest python3 checks/log_tags.py --selftest
preflight_check elephant_map_coverage python3 checks/elephant_map_coverage.py
preflight_check elephant_map_coverage_selftest python3 checks/elephant_map_coverage.py --selftest
preflight_check elephant_map_slices python3 tools/elephant_map_build.py --check
preflight_check elephant_map_slices_selftest python3 tools/elephant_map_build.py --selftest
preflight_check atlas_fresh python3 tools/atlas_build.py --check
preflight_check atlas_fresh_selftest python3 tools/atlas_build.py --selftest
preflight_check next_step python3 tools/next_step.py --check
preflight_check next_step_selftest python3 tools/next_step.py --selftest
# Очередь ходов по импакту цели пересматривается КАЖДЫЙ цикл: запись обязана назвать
# ход из топа-3 (queue: Q-xx) или override: с причиной. Без этого класса проверки
# цикл снова мог бы родиться из "что дальше" прошлой находки, минуя очередь.
preflight_check goal_queue python3 tools/goal_queue.py --check
preflight_check goal_queue_selftest python3 tools/goal_queue.py --selftest
preflight_check q_aging python3 checks/q_aging.py
preflight_check q_aging_selftest python3 checks/q_aging.py --selftest
preflight_check apply_patch python3 tools/apply_patch.py --selftest
  preflight_check map_contract_selftest python3 checks/map_contract.py --selftest
  preflight_check access_levels python3 checks/access_levels.py --selftest
  preflight_check legacy_coord python3 checks/coord_cutover.py
  preflight_check literature_contract python3 checks/literature_contract.py
  preflight_check lit_coverage python3 tools/lit_coverage.py --check
preflight_check map_coverage python3 tools/map.py coverage --check
  preflight_check litsearch_contract python3 checks/litsearch_contract.py
  preflight_check results_allowlist python3 checks/results_allowlist.py
  preflight_check eliminated_feed python3 checks/eliminated_feed.py
  preflight_check eliminated_feed_selftest python3 checks/eliminated_feed.py --selftest
  preflight_check hash_version python3 checks/hash_version.py
  preflight_check lean_refs python3 checks/lean_refs.py
  # LINK-REVIEW (B2-B6, B9 триажа 08.12): связь реестра «формула ↔ Lean» обязана
  # ссылаться на СУЩЕСТВУЮЩУЮ декларацию laws/** и нести путь `file`; дубликат
  # (formula_id, declaration) и broken без причины — красное. Ревью 103 связей
  # показало класс «имя совпало — модель другая» (аудит 02.12: 187 случаев),
  # поэтому прибор держит проверяемое машиной, а не судит о математике.
  preflight_check lean_link_review python3 checks/lean_link_review.py
  preflight_check lean_quote python3 checks/lean_quote.py
  preflight_check candidates_quarantine python3 checks/candidates_quarantine.py
  preflight_check guard_self_test python3 checks/guard_self_test.py
  preflight_check guard_self_test_selftest python3 checks/guard_self_test.py --selftest
  preflight_check gate_pin_clean python3 checks/gate_pin_clean.py --selftest
  preflight_check ci_workflow python3 checks/ci_workflow.py
  preflight_check trusted_reproducibility python3 tools/trusted_reproducibility.py --selftest
  # P-169/PREFLIGHT-TAIL: сироты проверки gate_coverage_fresh подключены к гейту.
  # Проба --selftest: у обоих приборов пара «дефект -> красное» своя, на временных
  # базах (живой мост не трогается). Их скриптам мостов возвращён exec-бит в git —
  # на чистом клоне selftest падал с PermissionError (bridge/watcher.sh 100644).
  preflight_check translation_notes_lint python3 tools/translation_notes_lint.py --selftest
  # P-170: обёртка спрашивала «не None», поэтому подменный модуль, возвращающий пустой
  # словарь, проходил её насквозь (пустой словарь — не None, значит rc=0). Теперь вызван
  # гейт, который СПРАШИВАЕТ метрику: пустой словарь, фронт без узлов, узел, которого нет
  # в kg/graph.json, подменённое pct — красное с названием.
  preflight_check bridge_contract python3 checks/bridge_contract.py --selftest
  preflight_check bridge_copies_match python3 checks/bridge_copies_match.py --selftest
  # 1160: selftest проверяет сам прибор, а не копии. Живая сверка была написана и не
  # вызывалась — дрейф моста не поймал бы никто. Нет живого watcher'а — SKIP (rc=3).
  preflight_check bridge_copies_live python3 checks/bridge_copies_match.py
  preflight_check strict_front python3 checks/front_metric_gate.py --metric strict_front
  preflight_check front_quota python3 checks/front_metric_gate.py --metric front_quota
  # T5 (план 2026-12-02): reach и accepted_tools_wired были красными и при этом
  # невидимыми — первая жила в секции `reach`, вторая только в on-demand
  # `accepted`. Место проверки — там, где она исполняется всегда. Рядом с
  # каждой стоит её selftest: проверка, которая не умеет краснеть, в гейте не
  # нужна, и это надо доказывать на каждом прогоне, а не один раз в отчёте.
  preflight_check reach_scope python3 checks/reach.py --strict
  preflight_check reach_selftest python3 checks/reach.py --selftest
  preflight_check accepted_tools_wired python3 checks/accepted_tools_wired.py
  preflight_check accepted_tools_wired_selftest python3 checks/accepted_tools_wired.py --selftest
# E1/F1 (цикл 1403): контроль новизны (docs/UPSTREAM.md §2) теперь в автоматическом
# гейте, fail-closed; на 19.12 вердикт зелёный (НОВА, контроль 5/5 известных).
preflight_check novelty_check python3 tools/novelty_check.py --theorem Medium.kernel_step_subset --against laws/PortProbe
preflight_check novelty_check_selftest python3 tools/novelty_check.py --selftest
  # Принятые инструменты пайплайна Lean Research Integration. У lean_contract и
  # lean_impact вердикт настоящий (документы-примеры и граф импортов laws/); у
  # остальных в дереве нет входа — lab/state/lean-index не коммитится, — поэтому
  # здесь проверяется только то, что инструмент не сломан. Долг назван: P-031.
  preflight_check lean_contract python3 tools/lean_contract.py --task docs/agent/templates/LEAN-TASK.example.json --result docs/agent/templates/LEAN-RESULT.example.json
  preflight_check lean_impact python3 tools/lean_impact.py --run none
  # СУДЯЩИЕ ЧЕКЕРЫ в preflight (proposal 95): чекер вне preflight может не
  # запуститься перед коммитом, и gate_wiring считает это дырой.
  # ФАЙЛЫ ГЕЙТА (02.12): перенос policy_check.py из tools/ не попал в коммит,
  # и у ВСЕХ агентов preflight стал красным. Чекер ловит и «нет на диске»,
  # и «есть на диске, но untracked» — второе опаснее: после checkout исчезнет.
  preflight_check fnv_parity python3 checks/fnv_parity.py
  preflight_check gate_files_exist python3 checks/gate_files_exist.py
  preflight_check audit_append_only python3 checks/audit_append_only.py
  preflight_check audit_append_only_selftest python3 checks/audit_append_only.py --selftest
  preflight_check finding_lint python3 checks/finding_lint.py
  # Цикл 1230: звено, которого не хватало (аудит GRACE 7, §1) — модуль обязан назвать закон,
  # прибором которого он служит. Обязанность выводится из реестра законов, а не из списка в чеке.
  preflight_check header_invariant python3 checks/header_invariant.py
  preflight_check header_invariant_selftest python3 checks/header_invariant.py --selftest
  # Цикл 1231: доказательство прогона лежит данными (аудит GRACE 7, §1). --record пишет журнал,
  # гейт сверяет журнал с реестром: свежесть, совпадение cmd/expect, отсутствие провалов.
  preflight_check evidence_log python3 checks/evidence_log.py
  preflight_check evidence_log_selftest python3 checks/evidence_log.py --selftest
  # Цикл 1232: третье условие правила остановки — предикат у находки. Свежие обязаны, старым
  # поставлен потолок, который ходит только вниз (механизм как у MISSING_LIMIT).
  preflight_check finding_predicate python3 checks/finding_predicate.py
  preflight_check finding_predicate_selftest python3 checks/finding_predicate.py --selftest
  # Цикл 1237: запас организации как мера, инвариантная к инертной молекуле и лишней реакции.
  preflight_check slack_invariant python3 checks/slack_invariant.py
  preflight_check slack_invariant_selftest python3 checks/slack_invariant.py --selftest
  # Цикл 1239: стенд Q-SLACK-BED — кольцевые сети с замкнутым RAF и лестница по жёсткости.
  preflight_check slack_bed python3 checks/slack_invariant.py --bed
  preflight_check map_coverage_fresh python3 checks/map_coverage_fresh.py
  preflight_check policy_check python3 checks/policy_check.py
  preflight_check sorry_code python3 checks/sorry_code.py
  preflight_check statement_lint python3 checks/statement_lint.py
  preflight_check lean_copies_match python3 checks/lean_copies_match.py
  preflight_check lean_copies_match_selftest python3 checks/lean_copies_match.py --selftest
# MATH-TC data-gate: collapse of I/CAP along CAP and along g (P-103 class check).
preflight_check tail_cap_validate_selftest python3 checks/tail_cap_validate.py --selftest
# M2c run cache: a hit must be free, and any doubt must be a miss.
preflight_check run_cache_selftest python3 tools/run_cache.py --selftest
# Board main: a task without a check is a wish, and a stale row is a forgotten one.
preflight_check main_board python3 checks/main_board.py
preflight_check main_board_selftest python3 checks/main_board.py --selftest
preflight_check problems_owner python3 checks/problems_owner.py
preflight_check problems_owner_selftest python3 checks/problems_owner.py --selftest
preflight_check materialize_artifacts_selftest python3 tools/materialize_artifacts.py --selftest
  preflight_check lean_module_graph_selftest python3 tools/lean_module_graph.py --selftest
  preflight_check theorem_count_selftest python3 checks/theorem_count.py --selftest
  preflight_check live_numbers python3 tools/live_numbers.py --check
  preflight_check prose_numbers python3 tools/fix_prose_numbers.py --check
  preflight_check units_typed python3 checks/units_typed.py
  # D-Q9/CW линия (main, циклы 866-869): детерминированный юнит-тест k-out-of-m,
  # стохастический пилот, confirmatory, насыщение R0, миры CW2/CW3/CW4 —
  # все детерминированные, без сна и сети, суммарно < 5 c.
  preflight_check dq9_koutofm_unit python3 checks/dq9_koutofm_unit.py
  preflight_check dq9_stochastic_pilot python3 checks/dq9_stochastic_pilot.py
  preflight_check dq9_confirmatory python3 checks/dq9_confirmatory.py
  preflight_check dq9a_saturation python3 checks/dq9a_saturation.py
  preflight_check dq9_mde python3 checks/dq9_mde.py
  preflight_check agents_fresh python3 checks/agents_fresh.py
  preflight_check agents_fresh_selftest python3 checks/agents_fresh.py --selftest
  preflight_check cw2_minimal_world python3 checks/cw2_minimal_world.py
  # VERDICT §6 п.14: независимая реплика арифметики CW2 — второй класс прибора.
  # Опубликованные числа FINDING-CW2-ARMS обязаны сходиться с арифметикой,
  # выведенной заново без движка; --plant 406=407 краснеет по имени случая.
  preflight_check cw2_arithmetic_replica python3 checks/cw2_arithmetic_replica.py
  preflight_check cw2_arithmetic_replica_selftest python3 checks/cw2_arithmetic_replica.py --selftest
  preflight_check cw3_repair_world python3 checks/cw3_repair_world.py
  preflight_check cw4_interventions python3 checks/cw4_interventions.py
  # T9 плана 02.12: очередь дизайнов обязана существовать в git, а ссылки в
  # README/DESIGN-QUEUE — разрешаться. До 03.12 прибора не было вовсе, а приёмка
  # опиралась на `git status --porcelain`, который отдаёт rc=0 и в грязном дереве (P-064).
  preflight_check design_queue python3 checks/design_queue.py
  preflight_check design_queue_selftest python3 checks/design_queue.py --selftest
  preflight_check reg_artifact_audit python3 tools/reg_artifact_audit.py --check
  preflight_check patch_receipts python3 checks/patch_receipts.py
  preflight_check patch_receipts_selftest python3 checks/patch_receipts.py --selftest
  preflight_check review_integrity python3 checks/review_integrity.py
  preflight_check review_integrity_selftest python3 checks/review_integrity.py --selftest
  # Почта: полный гейт (все непрочитанные) — в секции `inbox`, а здесь только
  # блокирующее. Различие принципиально: «накопилось 89 писем» — повод прочитать,
  # «висит blocks_submit» — работа физически невозможна. Раньше не проверялось ни
  # то, ни другое: секция `inbox` не входила в `all` (P-059).
  preflight_check inbox_blocking python3 tools/inbox_gate.py --agent main --blocking --quiet
  # H1 (CODE-2026-0011): у каждой проверки гейта есть объявленная проба, и это
  # проверяется прибором, а не памятью. Печатаются ДВЕ меры рядом: «объявлено N
  # из M» (selftest в гейте или запись docs/GATE-PROBES.json) и «исполнено K из
  # M» (запись с машинным наблюдением: чисто rc=0, подложенный дефект rc≠0).
  # Долг назван числом DEBT_LIMIT и держится в обе стороны: вырос — красное,
  # упал без понижения лимита — тоже красное.
  preflight_check gate_probes python3 checks/gate_probes.py
  preflight_check gate_probes_selftest python3 checks/gate_probes.py --selftest
  # H2 (CODE-2026-0010): квитанция приёмки. --check пересчитывает sha256 файлов
  # артефактов ИЗ репозитория и сверяет поля с decisions; rc=3 (нет
  # lab/state/control.db) preflight_check считает пропуском, а не зелёным.
  preflight_check receipts python3 tools/receipt.py --check
  preflight_check receipts_selftest python3 tools/receipt.py --selftest
  # Пробы приборов, у которых selftest УЖЕ есть, но в гейт он не был подключён:
  # объявленная проба без исполнения — обещание, подключённый selftest его
  # исполняет. Измерено 04.12.2026: 22 таких selftest-а, все rc=0, вместе ~6 с.
  # НЕ подключённых selftest-а два, и оба названы с причиной.
  # tools/fix_prose_numbers.py — падает, это дефект его самого.
  # checks/audit_append_only.py — падал не по существу проверки, а потому что
  # фикстура была короче MIN_CHECKED=10 и утверждения про allowlist были
  # недостижимы (rc=2 NOT_VERIFIABLE). 05.12 фикстура исправлена, --selftest
  # зелёный и проверяет обе стороны, но в гейт он НЕ подключён намеренно:
  # подключение опускает долг проб 10 -> 9 и требует снизить DEBT_LIMIT в
  # checks/gate_probes.py — это правка реестра проб, а не этой проверки.
  preflight_check candidates_quarantine_selftest python3 checks/candidates_quarantine.py --selftest
  preflight_check ci_workflow_selftest python3 checks/ci_workflow.py --selftest
  preflight_check doc_numbers_selftest python3 checks/doc_numbers.py --selftest
  preflight_check fnv_parity_selftest python3 checks/fnv_parity.py --selftest
  preflight_check gate_files_exist_selftest python3 checks/gate_files_exist.py --selftest
  preflight_check hash_version_selftest python3 checks/hash_version.py --selftest
  preflight_check lean_lab_contract_selftest python3 checks/lean_lab_contract.py --selftest
  preflight_check lean_quote_selftest python3 checks/lean_quote.py --selftest
  preflight_check lean_refs_selftest python3 checks/lean_refs.py --selftest
  # Обе стороны прибора: подложенный дефект (несуществующая декларация, дубликат,
  # отсутствие file, broken без причины) краснеет поимённо, чистое состояние зелёное.
  preflight_check lean_link_review_selftest python3 checks/lean_link_review.py --selftest
  preflight_check literature_contract_selftest python3 checks/literature_contract.py --selftest
  preflight_check litsearch_contract_selftest python3 checks/litsearch_contract.py --selftest
  preflight_check log_check_selftest python3 checks/log_check.py --selftest
  preflight_check protocol_checks_selftest python3 checks/protocol_checks.py --selftest
  preflight_check results_allowlist_selftest python3 checks/results_allowlist.py --selftest
  preflight_check statement_lint_selftest python3 checks/statement_lint.py --selftest
  preflight_check tool_artifacts_selftest python3 checks/tool_artifacts.py --selftest
  preflight_check units_typed_selftest python3 checks/units_typed.py --selftest
  preflight_check inbox_blocking_selftest python3 tools/inbox_gate.py --selftest
  preflight_check lean_contract_selftest python3 tools/lean_contract.py --selftest
  preflight_check lean_impact_selftest python3 tools/lean_impact.py --selftest
  preflight_check live_numbers_selftest python3 tools/live_numbers.py --selftest
  preflight_check reg_artifact_audit_selftest python3 tools/reg_artifact_audit.py --selftest
  # PR-04 (M-91): каталог неисправностей канала. В preflight — selftest и
  # freshness --check (P-224); полная матрица — отдельная секция `gatefault`.
  # Гейт обязан оставаться быстрым, а прибор — уметь краснеть.
  preflight_check gatefault_selftest python3 checks/gate_fault_injection.py --selftest
  preflight_check gatefault_matrix_fresh python3 checks/gate_fault_injection.py --check
  # P-141/P-142: артефакт не имеет права утверждать больше, чем проверено
  # (provisional=false при review_matches_current_design=false — пропуск,
  # купленный именем approved). Проверка читает только сами артефакты.
  preflight_check artifact_honesty python3 checks/artifact_honesty.py
  preflight_check artifact_honesty_selftest python3 checks/artifact_honesty.py --selftest
  preflight_check legacy_evidence python3 checks/legacy_evidence.py
  preflight_check env_lock python3 checks/env_lock.py
  preflight_check silent_excepts python3 checks/silent_excepts.py
  preflight_check research_state_fresh python3 checks/research_state_fresh.py
  preflight_check strategic_review python3 checks/strategic_review.py
  preflight_check strategic_review_selftest python3 checks/strategic_review.py --selftest
  # P-197: пример-политика experiment-spec/v2 обязан держаться своей схемы
  preflight_check example_spec_valid python3 checks/example_spec_valid.py
  preflight_check example_spec_valid_selftest python3 checks/example_spec_valid.py --selftest
  # P-147 (X2): числа артефакта не должны зависеть от числа потоков BLAS,
  # которого артефакт не записал. Перепрогон драйвера DQ7V без пина дал 10 из
  # 37 строк, отличающихся от артефакта, и перевернул предрегистрированную
  # ячейку Pe25_N128 (9.8e-09 против 3.1e-07); с OMP/OPENBLAS/MKL = 1 — 0 из 37.
  # Поэтому драйвер с numpy/scipy обязывает environment.json сдачи пинить три
  # переменные потоков; унаследованный долг назван по именам и краснит только
  # --strict, а НОВАЯ сдача без пина красная сразу. Счёт проверенных сдач
  # печатает сам прибор, а не баннер гейта.
  preflight_check numeric_env_pin python3 checks/numeric_env_pin.py --check
  preflight_check numeric_env_pin_selftest python3 checks/numeric_env_pin.py --selftest
  # REPRODUCE.md — единственный внешний вход: пин и команда гейта должны быть машиночитаемы,
  # иначе читатель воспроизводит не то, что опубликовано (класс P-146/P-148: витрина врёт).
  preflight_check reproduce_pin python3 checks/reproduce_pin.py
  preflight_check reproduce_pin_selftest python3 checks/reproduce_pin.py --selftest
  # P-137: секция, которая считает rc и возвращает 0, проверкой не является.
  preflight_check gate_sec_nonflaky python3 checks/gate_sec_nonflaky.py
  preflight_check gate_sec_nonflaky_selftest python3 checks/gate_sec_nonflaky.py --selftest
  # Приборы, принятые из наряда code-queue (CODE-2016 части 2-3, CODE-2026-0014):
  # каждый импортируется сам, считает по дереву и имеет свою пробу в две стороны.
  # Секцию гейта они не открывают — preflight проверяет только пробу и живой прогон.
  # Тот же наряд: приборы, у которых своя проба зелёная и живой прогон быстрый.
  # transfer_pairs с 05.12 даёт зелёный живой вердикт: множитель Y*L объявлен
  # источником (organ.rs:407-409 и :414-417,450), а --algebra пересчитывает
  # draw/shed/created точными дробями. Пока объявления не было, живой вердикт
  # был RED по делу (P-161) и в preflight шла только проба.
  preflight_check bypass_flags python3 checks/bypass_flags.py
  preflight_check bypass_flags_selftest python3 checks/bypass_flags.py --selftest
  preflight_check finding_features python3 checks/finding_features.py
  preflight_check finding_features_selftest python3 checks/finding_features.py --selftest
  preflight_check oracle_energy_step python3 checks/oracle_energy_step.py
  preflight_check oracle_energy_step_selftest python3 checks/oracle_energy_step.py --selftest
  preflight_check oracle_field_regrow python3 checks/oracle_field_regrow.py
  preflight_check oracle_field_regrow_selftest python3 checks/oracle_field_regrow.py --selftest
  preflight_check oracle_field_step python3 checks/oracle_field_step.py
  preflight_check oracle_field_step_selftest python3 checks/oracle_field_step.py --selftest
  preflight_check oracle_rng python3 checks/oracle_rng.py
  preflight_check oracle_rng_selftest python3 checks/oracle_rng.py --selftest
  preflight_check system_state_fresh python3 checks/system_state_fresh.py
  preflight_check system_state_fresh_selftest python3 checks/system_state_fresh.py --selftest
  preflight_check transfer_pairs python3 checks/transfer_pairs.py
  preflight_check transfer_pairs_algebra python3 checks/transfer_pairs.py --algebra
  preflight_check transfer_pairs_selftest python3 checks/transfer_pairs.py --selftest
  # P-164: якорь литературы обязан быть ДОСЛОВНЫМ в источнике, а не «похожим».
  # literature_contract проверяет наличие quote и разрешимость локатора; этот
  # прибор ищет фразу в тексте PDF, сверяет sha256 и требует закрытый quote_kind
  # у каждого якоря — без него красный, иначе правило обходится молчанием.
  preflight_check anchor_quote_verbatim python3 checks/anchor_quote_verbatim.py
  preflight_check anchor_quote_verbatim_selftest python3 checks/anchor_quote_verbatim.py --selftest
  # P-173: `hashes_match: true` в reproduction.json — ПИСЬМО, пока никто не
  # пересчитал deposited_sha256. На этой ступени доверия стоит нога «независимый
  # прогон» у DQ7L/DQ7V/DQ7X, то есть весь M-131. Прибор пересчитывает каждый файл.
  preflight_check reproduction_hashes python3 checks/reproduction_hashes.py
  preflight_check reproduction_hashes_selftest python3 checks/reproduction_hashes.py --selftest
  # P-177: опора утверждений ВИДНА со стороны клеймов: 9 клеймов, у одного есть
  # прогон, у восьми нет; пять из них помечены `established`. Потолок 8 опускается
  # только вниз — стало хуже или долг уменьшился, гейт скажет об этом сам.
  preflight_check kg_claim_coverage python3 checks/kg_claim_coverage.py
  preflight_check kg_claim_coverage_selftest python3 checks/kg_claim_coverage.py --selftest
  # T10/T11 плана: у находки бывает текст без прогона за спиной, и это должно
  # быть слышно в гейте. Режим warn: унаследованный долг (18 находок) печатается
  # числом, новый дефект краснеет в --strict. Пока не строгий — долг назван.
  preflight_check finding_artifacts python3 checks/finding_artifacts.py
  # P-178: план не врёт о своём состоянии. Блок `plan-status` в PLAN.md сверяется
  # с деревом: «в документе закрыто, а в дереве нет» и «в дереве закрыто, а документ
  # молчит» — оба красные. Признаки закрытия — файл и проводка, а не слово.
  preflight_check plan_status python3 checks/plan_status.py
  preflight_check plan_status_selftest python3 checks/plan_status.py --selftest
  # C-003 (M-155): утверждение стояло без прогона. Прогон поставлен, и его числа
  # сверяются с замороженным предсказанием не глазом, а этим прибором: расхождение
  # с prereg — красное, с обоими числами.
  preflight_check exp4201_prereg_match python3 results/experiments/EXP-2026-4201/verify.py
  preflight_check exp4201_prereg_match_selftest python3 results/experiments/EXP-2026-4201/verify.py --selftest
  preflight_check exp4202_prereg_match python3 results/experiments/EXP-2026-4202/verify.py
  preflight_check exp4202_prereg_match_selftest python3 results/experiments/EXP-2026-4202/verify.py --selftest
  preflight_check exp4203_prereg_match python3 results/experiments/EXP-2026-4203/verify.py
  preflight_check exp4203_prereg_match_selftest python3 results/experiments/EXP-2026-4203/verify.py --selftest
  preflight_check exp4204_prereg_match python3 results/experiments/EXP-2026-4204/verify.py
  preflight_check exp4204_prereg_match_selftest python3 results/experiments/EXP-2026-4204/verify.py --selftest
  # P-184: статус утверждения и его свидетельство не могут говорить разное. Снятая
  # заявка, помеченная `established`, и `refuted` без названного опровержения — красное.
  preflight_check claim_status_vs_evidence python3 checks/claim_status_vs_evidence.py
  preflight_check claim_status_vs_evidence_selftest python3 checks/claim_status_vs_evidence.py --selftest
  preflight_check claim_evidence_quote python3 checks/claim_evidence_quote.py
  preflight_check claim_evidence_quote_selftest python3 checks/claim_evidence_quote.py --selftest
  preflight_check kg_graph_fresh python3 checks/kg_graph_fresh.py
  preflight_check kg_graph_fresh_selftest python3 checks/kg_graph_fresh.py --selftest
  preflight_check kg_evidence_addresses python3 checks/kg_evidence_addresses.py
  preflight_check kg_evidence_addresses_selftest python3 checks/kg_evidence_addresses.py --selftest
  preflight_check problems_closure python3 checks/problems_closure.py
  preflight_check cycleclose python3 checks/cycle_close.py
  preflight_check cycleclose_selftest python3 checks/cycle_close.py --selftest
  preflight_check instruction_structure python3 checks/instruction_structure.py
  preflight_check instruction_structure_selftest python3 checks/instruction_structure.py --selftest
  preflight_check problems_closure_selftest python3 checks/problems_closure.py --selftest
  preflight_check gate_coverage_dups python3 tools/gate_coverage.py --dups
  preflight_check gate_coverage_fresh python3 checks/gate_coverage_fresh.py
  preflight_check gate_coverage_fresh_selftest python3 checks/gate_coverage_fresh.py --selftest
  preflight_check flux_membership python3 checks/flux_membership.py --selftest
  # M-145/P-159: ссылка обязана разрешаться в дерево. Объявленный источник
  # множителя Y·L ссылается на адреса organ.rs; если код перепишут, объявление
  # останется формально верным и фактически ложным. Прибор поймал это на живом
  # дереве сразу: yield_rate был указан как 407-409, а объявлен на 408-410.
  preflight_check declared_source_addresses python3 checks/declared_source_addresses.py
  preflight_check declared_source_addresses_selftest python3 checks/declared_source_addresses.py --selftest
  # M-145: файл связей «бандл ↔ граф» проверяется машиной. Без строгого режима
  # он краснеет на записях, где отношение заявлено без цели: «22 записи» не
  # должны читаться как «22 связи». Ослабить можно только вслух (--lenient).
  preflight_check kg_bridge_candidates python3 checks/kg_bridge_candidates.py
  preflight_check kg_bridge_candidates_selftest python3 checks/kg_bridge_candidates.py --selftest
  # P-168: «цитата узла» обязана быть цитатой. text узла — склейка (kg/migrate.py:392),
  # и поиск «дословно» по нему даёт ложные отсутствия; прибор требует quotes с
  # адресом источника, а glued+quotes одновременно краснит.
  preflight_check kg_node_quotes python3 checks/kg_node_quotes.py
  preflight_check kg_node_quotes_selftest python3 checks/kg_node_quotes.py --selftest
  preflight_check grid_branch_coverage python3 checks/grid_branch_coverage.py
  preflight_check grid_branch_coverage_selftest python3 checks/grid_branch_coverage.py --selftest
  preflight_check repair_polynomials python3 checks/repair_polynomials.py
  preflight_check repair_polynomials_selftest python3 checks/repair_polynomials.py --selftest
  # Наряд code-queue, продолжение CODE-2026-0012/0013: предрегистрация
  # проверяется ДО прогона. repair_polynomials сверяет числа и слеп к
  # формулировкам, поэтому ячейка «изменится» проходила мимо него молча — это
  # P-110, перенесённый с чисел на слова. prereg_cells ловит неопровержимость
  # по R1..R6, пока опыт не начат.
  # R7 (P-171) требует, чтобы у каждого контроля была ПРОИЗВОДЯЩАЯ команда, и
  # исполняет её. В preflight он ОТЛОЖЕН ВСЛУХ: ни одна из семи ячеек D1..D7
  # такой команды пока не называет, и включить R7 здесь значило бы держать гейт
  # красным до правки предрегистрации. Настоящий режим — в секции exp ниже.
  preflight_check prereg_cells python3 checks/prereg_cells.py --defer-produced-by
  preflight_check prereg_cells_selftest python3 checks/prereg_cells.py --selftest
  # Алгебра замыкания и независимый сертификат смерти: без объявленных сетей
  # живой прогон отвечает CLOSURE_ALGEBRA_NO_NETWORKS и rc=0 — это «нечего
  # проверять», а не зелёный вердикт. Сертификат обязан не импортировать
  # решатель, иначе он свидетельствует сам о себе.
  preflight_check closure_certificate python3 checks/closure_certificate.py
  preflight_check closure_certificate_selftest python3 checks/closure_certificate.py --selftest
  preflight_check closure_certificate_independent python3 checks/closure_certificate.py --check-imports
  preflight_check spectral_boundary python3 checks/spectral_boundary.py
  preflight_check spectral_boundary_selftest python3 checks/spectral_boundary.py --selftest
  # T(Δ) — оборот вещества при неизменной организации (PLAN-v0.1 §10, DESIGN §7).
  # Прибор ДО правки core, а не после: он держит инвариант «сумма когорт равна
  # скалярной книге» и замкнутые формы (камень: T=0; одна утечка: (1−ℓ)^Δ;
  # оборот: 1−exp(−Δ/τ)), то есть проверяет арифметику разметки, которую иначе
  # пришлось бы ловить на живом мире без CW v0.1 (прогон запрещён G002).
  preflight_check turnover_cohorts python3 checks/turnover_cohorts.py
  preflight_check turnover_cohorts_selftest python3 checks/turnover_cohorts.py --selftest
  # Порог катализа (закон из литературы об абиогенезе, Hordijk–Steel, L-095): у случайной
  # каталитической сети RAF появляется порогом по вероятности катализа, и порог СДВИГАЕТСЯ с
  # плотностью |R|/|X|. Считается на нашем генераторе и нашем детекторе, секунды, без данных
  # и без обучения — то есть «кусочек» чужой теории, который можно опровергнуть своими числами.
  preflight_check raf_threshold python3 checks/raf_threshold.py
  preflight_check raf_threshold_selftest python3 checks/raf_threshold.py --selftest
  # Модель Кауфмана (статья дословно): размеры двумя счётами, мёртвой массы нет, λ(n) измерен и сверен
  preflight_check raf_kauffman python3 checks/raf_kauffman.py
  preflight_check raf_kauffman_selftest python3 checks/raf_kauffman.py --selftest
  # Реестр законов из литературы: машинная часть (lab/laws-from-literature.json) совпадает с документом
  preflight_check laws_registry python3 checks/laws_registry.py
  preflight_check laws_registry_selftest python3 checks/laws_registry.py --selftest
  # Паритет «закон Verus ↔ код core» (§3 T7): у каждой из 16 функций Verus есть вердикт — двойник
  # с parity-тестом либо честная пометка "abstract". Храповик: дифференциальных проверок не меньше 5.
  preflight_check verus_core_parity python3 checks/verus_core_parity.py
  preflight_check verus_core_parity_selftest python3 checks/verus_core_parity.py --selftest
  # Целостность бандлов прогонов: объявленные sha256/bytes в results/experiments/*/bundle.json
  # обязаны совпадать с файлами; дрейф разрешён только поимённо (lab/bundle-integrity-known.json).
  preflight_check bundle_integrity python3 checks/bundle_integrity.py
  preflight_check bundle_integrity_selftest python3 checks/bundle_integrity.py --selftest
  # Контур движения к цели (REVIEW-2026-12-08, циклы 1-3): сигнал ошибки, ось
  # импакта, анти-повтор вопросов, контракт цикла. Все — секунды; rc=3 гейт
  # трактует как PREFLIGHT_SKIP по P-091.
  preflight_check goal_vector python3 tools/goal_vector.py --check
  preflight_check goal_vector_stall python3 tools/goal_vector.py --check --max-stall 20
  preflight_check goal_vector_selftest python3 tools/goal_vector.py --selftest
  preflight_check goal_axes python3 checks/goal_axes_generated.py
  preflight_check goal_axes_selftest python3 checks/goal_axes_generated.py --selftest
  preflight_check question_dedup python3 checks/question_dedup.py --selftest
  preflight_check cycle_contract python3 checks/cycle_contract.py --last 1
  preflight_check cycle_contract_selftest python3 checks/cycle_contract.py --selftest
  if [ -n "$PREFLIGHT_FAILED" ]; then
    echo "PREFLIGHT_RED: провалились:$PREFLIGHT_FAILED"
    return 1
  fi
  if [ "$PREFLIGHT_RUN" -ne "$preflight_total" ]; then
    echo "PREFLIGHT_RED: исполнено $PREFLIGHT_RUN проверок, а в файле найдено $preflight_total"
    echo "  значит часть preflight_check недостижима (return до них) — это дефект гейта, не проверки"
    return 1
  fi
  # P-051: зелёный итог обязан называть, чего он НЕ проверил: SKIP — это
  # «состояния нет» (lab/state не в git), а не зелёный вердикт.
  if [ -n "$PREFLIGHT_SKIPPED" ]; then
    echo "PREFLIGHT_GREEN: $PREFLIGHT_RUN проверок (SKIP:$PREFLIGHT_SKIPPED — состояния нет; создать: python3 tools/seed_control_db.py)"
  else
    echo "PREFLIGHT_GREEN: $PREFLIGHT_RUN проверок"
  fi
  return 0

}


# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Параллельный планировщик `all`: зависимости выражены как DAG, а не барьер.
# `reach` стартует сразу после `lean`, `exp` — после release build bins/examples.
# Каждая секция пишет собственные log/trace/rc/dur; отчёт идёт в каноническом
# порядке независимо от времени завершения.
gate_logs() {
  if [ -z "${GATE_LOG_DIR:-}" ]; then
    GATE_LOG_DIR=$(mktemp -d /tmp/marfagenez-gate-XXXXXX) || { echo "нет tmp для гейта"; exit 1; }
  fi
}

# Пин состояния гейта (цикл 860). Параллельный поток коммитит в master
# каждые ~5-10 минут; чеки, читающие git-историю и лит/kg/docs-состояние,
# видели переходные пары и неописанные коммиты (4 красных гейта 859b-859d).
# Гейт обязан проверять состояние на момент старта, а не живое дерево:
# worktree-пин HEAD замораживает историю и файлы; mid-gate коммиты
# проверяет следующий гейт. Симлинки core/target и laws/.lake повторно используют
# release-артефакты и Mathlib cache, но все исходники читаются из pinned HEAD.
PINNED_SECTIONS="test lean reach dispatcher verus build exp kg claims audit export agents lab"
GATE_PIN=""

pin_cd() {
  case " $PINNED_SECTIONS " in *" $1 "*)
    [ -n "$GATE_PIN" ] || { echo "GATE_RED: нет pin для секции $1"; return 1; }
    cd "$GATE_PIN" || { echo "GATE_RED: не перейти в pin для секции $1"; return 1; };;
  esac
}

pin_assert_clean() {
  local where="$1" status
  [ -n "${GATE_PIN:-}" ] || {
    echo "PIN_FAIL: нет worktree при проверке чистоты ($where)"
    return 1
  }
  status=$(git -C "$GATE_PIN" status --porcelain --untracked-files=normal -- . ':!results') || {
    echo "PIN_FAIL: git status недоступен ($where)"
    return 1
  }
  if [ -n "$status" ]; then
    echo "PIN_DIRTY: pinned worktree не чист ($where)"
    printf '%s\n' "$status"
    return 1
  fi
  return 0
}

make_pin() {
  [ -n "$GATE_HEAD" ] || {
    echo "GATE_RED: не удалось зафиксировать HEAD до preflight"
    return 1
  }
  GATE_PIN=$(mktemp -d /var/tmp/marfagenez-gatepin-XXXXXX) || {
    GATE_PIN=""; echo "PIN_FAIL: mktemp недоступен"; return 1;
  }
  rmdir "$GATE_PIN" || {
    rm -rf "$GATE_PIN"; GATE_PIN=""
    echo "PIN_FAIL: не подготовить путь worktree"; return 1;
  }
  mkdir -p "$ROOT/core/target" || {
    GATE_PIN=""; echo "PIN_FAIL: не подготовить core/target"; return 1;
  }
  # МЕТКА ЖИВОСТИ: disk_guard сносит /var/tmp/marfagenez-gatepin-*
  # через shutil.rmtree, и watcher запускает --clean каждые 5 минут.
  # Без метки прогон all может потерять пин посреди работы, и падение
  # будет выглядеть как провал кода (инцидент gate-prof).
  echo "$$ $GATE_PIN" > /var/tmp/marfagenez-gatepin-LIVE 2>/dev/null || true
  if ! git worktree add --detach "$GATE_PIN" "$GATE_HEAD" >/dev/null 2>&1; then
    rm -rf "$GATE_PIN"; GATE_PIN=""
    echo "PIN_FAIL: git worktree add недоступен -- гейт без пина не существует"
    return 1
  fi
  if ! ln -s "$ROOT/core/target" "$GATE_PIN/core/target" 2>/dev/null; then
    echo "PIN_FAIL: core/target symlink не создан"
    drop_pin; return 1
  fi

  # P9 sparse pin: laws/.lake/packages (Mathlib, ~13G) — общий symlink на
  # root-кеш; остальные entry .lake — deref-копия, чтобы запись в cache
  # не могла менять исходники pinned HEAD (laws/.gitignore, laws/Legacy.lean).
  # Пины ~1-2G вместо ~14G (deref-копия packages больше не выполняется).
  if [ -d "$ROOT/laws/.lake" ]; then
    mkdir -p "$GATE_PIN/laws/.lake" || {
      echo "PIN_FAIL: не создать laws/.lake в pin"
      drop_pin; return 1;
    }
    for pin_share in packages .cache; do
      if [ -e "$ROOT/laws/.lake/$pin_share" ] || [ -L "$ROOT/laws/.lake/$pin_share" ]; then
        PIN_SHARE_REAL=$(readlink -f "$ROOT/laws/.lake/$pin_share" 2>/dev/null) || PIN_SHARE_REAL=""
        if [ -z "$PIN_SHARE_REAL" ] || [ ! -e "$PIN_SHARE_REAL" ]; then
          echo "PIN_FAIL: laws/.lake/$pin_share недоступен для sparse-линка"
          drop_pin; return 1;
        fi
        if ! ln -s "$PIN_SHARE_REAL" "$GATE_PIN/laws/.lake/$pin_share"; then
          echo "PIN_FAIL: не создать symlink laws/.lake/$pin_share"
          drop_pin; return 1;
        fi
      fi
    done
    for lake_entry in "$ROOT/laws/.lake"/* "$ROOT/laws/.lake"/.[!.]*; do
      [ -e "$lake_entry" ] || continue
      case "${lake_entry##*/}" in
        packages|.cache) continue;;
      esac
      if ! cp -aL --reflink=auto "$lake_entry" "$GATE_PIN/laws/.lake/"; then
        echo "PIN_FAIL: не скопировать Lean cache в pin ($lake_entry)"
        drop_pin; return 1;
      fi
    done
  fi

  [ -L "$GATE_PIN/core/target" ] || {
    echo "PIN_FAIL: core/target symlink не создан корректно"
    drop_pin; return 1;
  }
  [ ! -L "$GATE_PIN/laws/.lake" ] || {
    echo "PIN_FAIL: laws/.lake не должен быть symlink"
    drop_pin; return 1;
  }
  if ! pin_assert_clean "сразу после создания"; then
    echo "PIN_FAIL: worktree грязный до запуска секций"
    drop_pin; return 1;
  fi
  echo "гейт: pin HEAD $GATE_HEAD -> $GATE_PIN (секции: $PINNED_SECTIONS; .lake sparse: packages общий, rest deref-копия)"
}

drop_pin() {
  [ -n "${GATE_PIN:-}" ] || return 0
  if [ -d "$GATE_PIN/laws/.lake" ]; then
    # P9: packages общий (не трогаем); остальные entry .lake двигаем напрямую
    # pin -> root (оба на ext4: mv атомарен, без /tmp-tmpfs стейджинга).
    mkdir -p "$ROOT/laws/.lake" 2>/dev/null || true
    for sync_entry in "$GATE_PIN/laws/.lake"/* "$GATE_PIN/laws/.lake"/.[!.]*; do
      [ -e "$sync_entry" ] || continue
      case "${sync_entry##*/}" in
        packages|.cache) continue;;
      esac
      rm -rf "$ROOT/laws/.lake/${sync_entry##*/}"
      if ! mv "$sync_entry" "$ROOT/laws/.lake/" 2>/dev/null; then
        echo "PIN_CACHE_SYNC_WARN: не синхронизировать ${sync_entry##*/} в root"
      fi
    done
  fi
  rm -f /var/tmp/marfagenez-gatepin-LIVE 2>/dev/null || true
  git worktree remove --force "$GATE_PIN" 2>/dev/null
  GATE_PIN=""
}

record_section_status() {
  local name="$1" started="$2" rc="$3" finished
  finished=$(date +%s)
  # Волна 0 (`EXPERIMENT-EFFICIENCY-001`): длительность КАЖДОЙ секции - в леджер.
  # До этого леджер видел только `preflight` и `exp`, то есть нижнюю границу
  # цены гейта: секции `lean`/`test`/`build`/`verus` печатали `[секция n: Xс]`,
  # и это число умирало вместе с выводом прогона. Здесь оно становится
  # измерением. Правило M0 сохраняется: запись не меняет rc секции.
  perf_ledger_add gate_section "$name" "$((finished-started))" "$rc"
  printf '%s\n' "$rc" >"$GATE_LOG_DIR/$name.rc.tmp.$$" &&
    mv -f "$GATE_LOG_DIR/$name.rc.tmp.$$" "$GATE_LOG_DIR/$name.rc"
  printf '%s\n' "$((finished-started))" >"$GATE_LOG_DIR/$name.dur.tmp.$$" &&
    mv -f "$GATE_LOG_DIR/$name.dur.tmp.$$" "$GATE_LOG_DIR/$name.dur"
}

gate_start() {
  gate_logs
  local n
  for n in "$@"; do
    : "gate: запуск секции do_$n"
    (
      _section_started=$(date +%s)
      _section_rc=0
      trap '_section_rc=$?; record_section_status "$n" "$_section_started" "$_section_rc"; exit "$_section_rc"' EXIT
      exec 9>"$GATE_LOG_DIR/$n.trace"
      BASH_XTRACEFD=9
      set -x
      pin_cd "$n" || exit 125
      "do_$n"
    ) >"$GATE_LOG_DIR/$n.log" 2>&1 &
    GATE_PID[$n]=$!
  done
}

gate_wait() {
  local n="$1" pid wait_rc=0 rc_file dur_file recorded_rc recorded_dur
  pid="${GATE_PID[$n]:-}"
  [ -n "$pid" ] || return 0
  wait "$pid" || wait_rc=$?
  rc_file="$GATE_LOG_DIR/$n.rc"
  dur_file="$GATE_LOG_DIR/$n.dur"
  if [ ! -s "$rc_file" ] || [ ! -s "$dur_file" ]; then
    echo "GATE_RED: секция $n завершилась без rc/duration marker (wait_rc=$wait_rc)"
    GATE_RC[$n]=125
    GATE_T[$n]="missing"
  else
    recorded_rc=$(cat "$rc_file")
    recorded_dur=$(cat "$dur_file")
    if ! [[ "$recorded_rc" =~ ^[0-9]+$ ]] || ! [[ "$recorded_dur" =~ ^[0-9]+$ ]]; then
      echo "GATE_RED: некорректный rc/duration marker секции $n"
      GATE_RC[$n]=125
      GATE_T[$n]="invalid"
    elif [ "$recorded_rc" -ne "$wait_rc" ]; then
      echo "GATE_RED: rc marker секции $n ($recorded_rc) != wait rc ($wait_rc)"
      GATE_RC[$n]=125
      GATE_T[$n]="$recorded_dur"
    else
      GATE_RC[$n]="$recorded_rc"
      GATE_T[$n]="$recorded_dur"
    fi
  fi
  unset "GATE_PID[$n]"
}

gate_wait_all() {
  local n
  for n in test lean reach dispatcher verus build exp kg claims audit export agents lab inbox maininbox; do
    [ -n "${GATE_PID[$n]:-}" ] && gate_wait "$n"
  done
}

gate_group() {
  gate_start "$@"
  local n
  for n in "$@"; do gate_wait "$n"; done
}

gate_report() {
  # Отчёт — строго в каноническом порядке `all` (шапка: 13 разделов), не по
  # времени завершения и не по группам запуска: RC и «первый провалившийся
  # шаг» даёт первый провал по порядку, как в последовательном диспетчере;
  # поздний код его не затирает.
  gate_logs
  local n lane_fail
  for n in test lean reach dispatcher verus build exp kg claims audit export agents lab inbox maininbox; do
    [ -n "${GATE_RC[$n]:-}" ] || continue
    keep "${GATE_RC[$n]}" "$n"
    echo "    [секция $n: ${GATE_T[$n]}с]"
    cat "$GATE_LOG_DIR/$n.log"
    if [ "${GATE_RC[$n]}" -ne 0 ] && [ -z "${FIRST_FAIL_STEP:-}" ]; then
      # Секционные lane печатают явный «LANE{N}_FAIL <чекер>» — это имя
      # честнее интерливинга xtrace параллельных сабшеллов, который однажды
      # назвал exp_division_threshold при настоящем виновнике tree_contract
      # (c1007/hosted). Явная строка из лога секции приоритетнее трейса.
      lane_fail=$(grep -m1 -oE 'LANE[0-9]+_FAIL [A-Za-z0-9_.-]+' \
          "$GATE_LOG_DIR/$n.log" 2>/dev/null || true)
      if [ -n "$lane_fail" ]; then
        FIRST_FAIL_STEP="$lane_fail"
      else
        FIRST_FAIL_STEP=$(first_failed_step "$GATE_LOG_DIR/$n.trace")
      fi
    fi
    # Причина провала секции -- в аннотации, а не только в логе.
    #
    # Повод (цикл 1095, прогоны 48190030288 и 48187543760): хостед-гейт краснел
    # на `lean` и `agents`, а аннотации называли только эти два имени. Лог шага
    # без токена GitHub не читается (403), поэтому виновник оставался неизвестен,
    # и каждый раз это стоило прогона вслепую. Эмиттер в gate.yml печатает в
    # аннотации строки `>>> ПРИЧИНА ...`, поэтому секция обязана их оставлять.
    if [ "${GATE_RC[$n]}" -ne 0 ]; then
      local why
      why=$(grep -m1 -E 'FAIL[: ]|КРАСН|РАСХОЖДЕНИЙ: [1-9]|WRONG |PREFLIGHT_FAIL|^error|error:|GATE_RED|no such table|lake.*failed|CACHE_GET_WARN|ошибк|uncaught|Exception' \
              "$GATE_LOG_DIR/$n.log" 2>/dev/null | tr -s ' ' | cut -c1-300)
      # Резерв: красная секция обязана назвать хоть что-то.
      #
      # Прогон 48202865179: раздел `lean` упал, а строки-причины в логе не нашлось ни по
      # одному шаблону -- аннотация снова сказала только «провалился lean», и виновник опять
      # остался в логе, который без токена не читается (403). Немолчащий прибор важнее
      # аккуратного: если шаблоны не совпали, печатаются последние строки лога секции.
      # Хвост печатается ВСЕГДА, а не только когда шаблоны промолчали.
      #
      # Прогон 48206028264: раздел `lean` упал, а первая совпавшая строка оказалась
      # `sorry: 0` -- безобидной (ноль незакрытых sorry). Причина была дальше, в сборке
      # или аксиомах, и снова осталась в логе, который без токена не читается (403).
      # Причина = первая диагностическая строка И хвост лога: две строки в аннотации
      # дешевле ещё одного прогона вслепую.
      if [ -z "$why" ]; then
        why="шаблоны не совпали"
      fi
      # Конец строки, а не начало: в traceback виновник в конце
      # (`PermissionError: [Errno 13] ... '/path'`), а начало -- кадры стека.
      # Прогон 48209127948: аннотация обрезалась ровно на слове «Permission».
      tail4=$(tail -n 4 "$GATE_LOG_DIR/$n.log" 2>/dev/null | tr '\n' ' ' | tr -s ' ' | rev | cut -c1-260 | rev)
      echo ">>> ПРИЧИНА СЕКЦИИ $n: $why | хвост: $tail4"
    fi
  done
  rm -rf "$GATE_LOG_DIR"
}

# Каждая проверка записывается в RC, если он ещё ноль. Голый `|| RC=$?`
# затирал предыдущий провал следующим успехом: `exp` падал, `agents`
# проходил, и `all` печатал «ВСЁ ЗЕЛЁНОЕ» с кодом 0. Тот же дефект, что уже
# чинили в do_lean и do_exp, только на уровне диспетчера: провал выглядел
# как успех, потому что последним в списке стоял тот, кто прошёл.
#
# `keep` не маскирует код: первый провал и есть причина, остальные --
# следствия того же прогона.
# Имя провалившегося раздела печатается сразу, а не теряется в выводе:
# `all` кончался на «ЕСТЬ ПРОВАЛЫ (код 1)» без единой подсказки, какой из
# девяти разделов дал код. `FAILED` копится, чтобы итог назвал все.
FAILED=""
declare -A GATE_RC=()
declare -A GATE_T=()
declare -A GATE_PID=()
GATE_LOG_DIR=""
# «первый провалившийся шаг» параллельного `all`: шаг первой по порядку
# провалившейся секции; ищет gate_report по трассе этой секции.
FIRST_FAIL_STEP=""
# Виновник провала должен быть назван, а не выведен из лога.
#
# `keep` копит код, но не говорит, ЧЕЙ он: раздел `exp` состоит из сорока
# шагов, и красный прогон показывает только «провалился exp». Один раз это
# стоило часа догадок (`FINDING-197`), а ответ дала одна трассировка.
#
# У каждого запуска своя трасса (включая вложенные копии run.sh): родительский
# файл никогда не обрезается дочерним диспетчером.
TRACE="/tmp/marfagenez-run-trace-$(date -u +%Y%m%dT%H%M%S.%NZ)-$$.log"
: > "$TRACE" || { echo "не создать трассировку: $TRACE"; exit 1; }
echo ">>> трассировка: $TRACE"

# Два `all` не идут одновременно. Внутри all маркер наследуется копиями
# run.sh, поэтому вложенный диспетчер не пытается повторно взять тот же lock.
if [ "$WHAT" = all ] && [ "${MARFAGENEZ_GATE_LOCK_HELD:-0}" != 1 ]; then
  # lock — runtime-состояние лаборатории, а не старой очереди: .coord/
  # заморожена как read-only архив (cutover, журнал 821)
  mkdir -p "$ROOT/lab/state/locks"
  exec 8>"$ROOT/lab/state/locks/run-all.lock"
  if ! flock -n 8; then
    echo "FAIL: другой run.sh all уже держит gate lock"
    exit 1
  fi
  export MARFAGENEZ_GATE_LOCK_HELD=1
fi

exec 9>"$TRACE"
BASH_XTRACEFD=9
set -x

first_failed_step() {
  # Первый ненулевой числовой rc= в трассе, а не последний. Строка перед ним
  # называет команду, которая этот код вернула. Аргумент — трасса секции
  # (параллельный `all`), без аргумента — трасса запуска (одиночная цель).
  awk '
    /^\+ (local )?rc=[1-9][0-9]*([ ]|$)/ { print previous; exit }
    { previous = $0 }
  ' "${1:-$TRACE}"
}
keep() {
  local rc=$1 name=$2
  if [ "$rc" -ne 0 ]; then
    echo ">>> РАЗДЕЛ ПРОВАЛЕН: $name (код $rc)"
    FAILED="$FAILED $name"
    if [ "$RC" -eq 0 ]; then RC=$rc; fi
  fi
  return 0
}

RC=0
do_policy() {
  section "Политика ролей (lab/policy/rights.json)"
  # P-4 (coder, CODE-2026-0007): документы прав расходились с единым источником
  # и это молча ломало работу. policy_check сверяет доки с rights.json.
  if [ ! -f checks/policy_check.py ]; then
    # FAIL-CLOSED: отсутствие судящего чекера = провал гейта (proposal 95 кодера)
    echo "    FAIL: checks/policy_check.py отсутствует — удалён? fail-closed, гейт обязан его видеть"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  if python3 checks/policy_check.py >"$out" 2>&1; then
    echo "    OK: документы согласованы с rights.json"
  else
    rc=1
    echo "    FAIL: POLICY_DRIFT"
    sed -n '1,10p' "$out" | sed 's/^/      /'
  fi
  rm -f "$out"
  return $rc
}

do_mapdrift() {
  section "Свежесть карты (coverage.json)"
  # P-5 (CODE-2026-0006): дрейф сводки случался дважды; крюк авто-регена есть,
  # но проверка в гейте не вызывалась — теперь вызывается.
  if [ ! -f checks/map_coverage_fresh.py ]; then
    # FAIL-CLOSED: отсутствие судящего чекера = провал гейта (proposal 95 кодера)
    echo "    FAIL: checks/map_coverage_fresh.py отсутствует — удалён? fail-closed, гейт обязан его видеть"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  if python3 checks/map_coverage_fresh.py >"$out" 2>&1; then
    echo "    OK: $(tail -1 "$out")"
  else
    rc=1
    echo "    FAIL: MAP_COVERAGE_DRIFT"
    sed -n '1,6p' "$out" | sed 's/^/      /'
  fi
  rm -f "$out"
  return $rc
}

do_findinglint() {
  section "Формулировки FINDING (finding_lint)"
  # T-P1-1, слепой класс A6 "подмена контраста": конкретный контраст заменён
  # расплывчатым. paper_claims читает только PAPER-draft, FINDING не читал никто.
  # Не линтер языка: список КОНКРЕТНЫХ фраз, каждая с объяснением, что прячет.
  if [ ! -f checks/finding_lint.py ]; then
    # FAIL-CLOSED: отсутствие судящего чекера = провал гейта (proposal 95 кодера)
    echo "    FAIL: checks/finding_lint.py отсутствует — удалён? fail-closed, гейт обязан его видеть"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  if python3 checks/finding_lint.py >"$out" 2>&1; then
    echo "    OK: известных подмен контраста нет"
  else
    rc=1
    echo "    FAIL: найдена подмена контраста"
    sed -n '2,8p' "$out" | sed 's/^/      /'
  fi
  rm -f "$out"
  return $rc
}

do_findingartifacts() {
  section "FINDING без артефакта (finding_artifacts)"
  # T11 (P2, план 02.12): EXP-2026-4106 имеет машинный след
  # (results/experiments/EXP-2026-4106/analysis/summary.json), а FINDING-457 —
  # нет: числа −43.9167 [−61.8333, −26.75] живут только в тексте. Правило:
  # FINDING, заявляющий прогон, обязан ссылаться на живой results/<id>/ с
  # машинной записью либо объявлять "artifact: none — причина" (аналог A2).
  # Долг измерен: 18 из 106 заявляющих (docs/PROBLEMS.md P-034; с 03.12 воспроизводится из коммита). Поэтому две
  # границы: ровно DEBT_LIMIT — WARN (гейт зелёный), больше — RED (новый
  # дефект), --strict — RED на любой. Молчаливый return 0 отвергнут: это
  # болезнь T1 (проверка есть, покраснеть не может).
  if [ ! -f checks/finding_artifacts.py ]; then
    # FAIL-CLOSED: отсутствие чекера = провал гейта (proposal 95 кодера)
    echo "    FAIL: checks/finding_artifacts.py отсутствует — удалён? fail-closed, гейт обязан его видеть"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  if python3 checks/finding_artifacts.py >"$out" 2>&1; then
    rc=0
  else
    rc=$?
  fi
  grep -E "заявляют прогон|не заявляют|след есть|declared|ДЕФЕКТ|каталога results|записи нет|разрешается|FINDING_ARTIFACTS" "$out" | sed "s/^/    /"
  if grep -q "FINDING_ARTIFACTS_RED" "$out"; then
    echo "    FAIL: новый дефект — рост долга сверх записанного (P-034)"
  elif [ "$rc" -ne 0 ]; then
    echo "    FAIL: чекер упал сам (rc=$rc) — это поломка, а не долг"
    sed -n "1,10p" "$out" | sed "s/^/      /"
  fi
  rm -f "$out"
  [ "$rc" -eq 0 ]
}

do_taskschema() {
  section "Схема task/v1 против документов ролей (task_schema_contract)"
  # A5/П4 (аудит EXPERIMENTER-AUDIT §3, П4): схема task/v1 требовала 4 поля spec,
  # а lab/workcells/experiments/DESIGNER.md и lab/MAIN.md объявляли обязательными
  # ещё sham, analysis_plan, discriminating_prediction, decision_delta — и НИЧТО
  # эти два утверждения не сверяло. analysis_plan поставлен в required (все
  # опубликованные mode=experiment версии его уже несли — 0 поломок); sham,
  # discriminating_prediction, decision_delta и formula_context остаются долгом
  # P-036 с числом и владельцем, потому что task_version неизменяема (append-only)
  # и required сломал бы их навсегда. Отсюда режим warn: ровно DEBT_LIMIT —
  # зелено, больше — RED (новый дефект, а не унаследованный), меньше — WARN и
  # напоминание опустить границу, --strict — RED на любой. В preflight секция
  # переходит, когда долг закрыт (как findingartifacts, P-034).
  if [ ! -f checks/task_schema_contract.py ]; then
    # FAIL-CLOSED: отсутствие чекера = провал гейта (proposal 95 кодера)
    echo "    FAIL: checks/task_schema_contract.py отсутствует — удалён? fail-closed, гейт обязан его видеть"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  if python3 checks/task_schema_contract.py >"$out" 2>&1; then
    rc=0
  else
    rc=$?
  fi
  grep -E "расхождений|дефектов контракта|строк task_versions|невалидных версий|БИТЫЙ|РАСХОЖДЕНИЕ|замер пуст|БД нет|ИТОГ" "$out" | sed "s/^/    /"
  if grep -q "TASK_SCHEMA_RED" "$out"; then
    echo "    FAIL: красный — схема разошлась с документами ролей или вырос долг (P-036)"
    grep -E "РАСХОЖДЕНИЕ|БИТЫЙ" "$out" | sed -n "1,6p" | sed "s/^/      /"
  elif [ "$rc" -ne 0 ]; then
    echo "    FAIL: чекер упал сам (rc=$rc) — это поломка, а не долг"
    sed -n "1,10p" "$out" | sed "s/^/      /"
  fi
  rm -f "$out"
  [ "$rc" -eq 0 ]
}

do_inbox() {
  section "Почта main (inbox_gate): чтение автоматом"
  # 01.12: у main висело 19 непрочитанных, среди них ROOT CAUSE бут-лупа WSL и
  # сообщение о его фиксе. main чинил не то. tools/inbox.py существовал, его не звали.
  # 03.12: та же болезнь иначе — 89 непрочитанных и 4 неподтверждённых блокирующих
  # (blocks_submit=1), а секция `inbox` не входила в `all`: почту не читал никто,
  # очередь росла, гейт был зелёным (P-059).
  # Теперь чтение не «когда вспомнит»: сначала постоянная запись всех источников в
  # docs/MAIN-INBOX.md (текст не теряется), затем слив через сервис (снят флаг,
  # текст остался), и только потом вердикт.
  if [ ! -f tools/inbox_gate.py ]; then
    # FAIL-CLOSED: отсутствие судящего чекера = провал гейта (proposal 95 кодера)
    echo "    FAIL: tools/inbox_gate.py отсутствует — удалён? fail-closed, гейт обязан его видеть"
    return 1
  fi
  local out rc=0 drained
  out=$(mktemp)
  if [ -f tools/main_inbox.py ]; then
    python3 tools/main_inbox.py --write >/dev/null 2>&1 \
      || echo "    WARN: main_inbox --write не отработал — постоянная запись не обновлена"
  fi
  python3 tools/inbox_gate.py --agent main --drain >"$out" 2>&1 || rc=$?
  drained=$(grep -c '^  MSG-' "$out" 2>/dev/null || echo 0)
  if [ "$rc" -eq 0 ]; then
    echo "    OK: почта слита, блокирующих нет (снято флагов: $drained)"
  else
    echo "    FAIL: после слива остались блокирующие сообщения"
    sed -n '1,12p' "$out" | sed 's/^/      /'
  fi
  rm -f "$out"
  return $rc
}

do_sorrycode() {
  section "Код без sorry/admit (sorry_code)"
  # checks/sorry_code.py (CODE-2026-0002) считает sorry/admit ТОЛЬКО в коде Lean,
  # игнорируя комментарии (-- и /- -/ вложенные) и строковые литералы.
  # Грубый `grep sorry` даёт ложные на комментариях laws/Medium/FoldPeriodic.lean.
  # До 01.12 проверка существовала, но в гейт не была подключена (находка P-3 кодера).
  if [ ! -f checks/sorry_code.py ]; then
    # FAIL-CLOSED: отсутствие судящего чекера = провал гейта (proposal 95 кодера)
    echo "    FAIL: checks/sorry_code.py отсутствует — удалён? fail-closed, гейт обязан его видеть"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  if python3 checks/sorry_code.py laws >"$out" 2>&1; then
    echo "    OK: sorry/admit в коде laws/ не найдены"
  else
    rc=1
    echo "    FAIL: sorry/admit в коде"
    sed -n '1,8p' "$out" | sed 's/^/      /'
  fi
  rm -f "$out"
  return $rc
}

do_leanfull() {
  section "Lean: ПОЛНАЯ сборка (редко: ночь или по требованию)"
  # Разделение ответственности 01.12: дневной гейт проверяет только изменённое
  # (tools/lean_changed.sh). Полная сборка 72 модулей -- здесь, по 6 за запуск,
  # с чекпойнтом в /var/tmp/marfagene-lean-step. Продолжение: run.sh leanfull ещё раз.
  if [ ! -x tools/lean_stepwise.sh ]; then
    echo "    SKIP: tools/lean_stepwise.sh отсутствует"
    return 0
  fi
  MAX_PER_RUN="${LEANFULL_BATCH:-6}" PER_MODULE_TIMEOUT="${LEANFULL_TIMEOUT:-300}" \
    bash tools/lean_stepwise.sh start
  local rc=$?
  echo
  bash tools/lean_stepwise.sh status | head -6
  return $rc
}

do_statementlint() {
  section "Формулировки теорем (statement_lint)"
  # CODE-2026-0010 (кодер), T-P1-1: слепой класс "верное число по неверной причине".
  # Мутация <= -> < в теореме: числа в документах не меняются, имя то же.
  # Метод кодера НЕ требует реестра связей: он снимает каноническую подпись
  # теоремы (операторы, число гипотез, кванторы, числа) и сравнивает версии.
  # Поэтому работает на всех 317 теоремах, а не на 3 связанных с документами.
  if [ ! -f checks/statement_lint.py ]; then
    # FAIL-CLOSED: отсутствие судящего чекера = провал гейта (proposal 95 кодера)
    echo "    FAIL: checks/statement_lint.py отсутствует — удалён? fail-closed, гейт обязан его видеть"
    return 1
  fi
  if python3 checks/statement_lint.py --selftest >/dev/null 2>&1; then
    echo "    OK: selftest ловит <=-><, +hypothesis, number"
  else
    echo "    FAIL: selftest не ловит известные мутации"
    return 1
  fi
  return 0
}

do_auditappend() {
  section "Журнал аудита неизменяем (audit_append_only)"
  # P-12 (кодер, CODE impl-pack): docs/agent/AGENT_LOG.md 12 619 строк, но НИ ОДИН
  # чек не проверял, что прошлые записи не переписаны. log_check следит только за
  # свежестью. Если след можно править, остальные проверки бессмысленны.
  # Режим range: содержимое 50 версий назад должно целиком встречаться в HEAD
  # (перестановка при merge не краснит, правка/удаление — краснит).
  if [ ! -f checks/audit_append_only.py ]; then
    # FAIL-CLOSED: отсутствие судящего чекера = провал гейта (proposal 95 кодера)
    echo "    FAIL: checks/audit_append_only.py отсутствует — удалён? fail-closed, гейт обязан его видеть"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  python3 checks/audit_append_only.py --commits "${AUDIT_APPEND_COMMITS:-50}"     >"$out" 2>&1 || rc=$?
  if [ "$rc" -eq 0 ]; then
    tail -2 "$out" | sed 's/^/    /'
  else
    echo "    FAIL: журнал переписан"
    tail -6 "$out" | sed 's/^/      /'
  fi
  rm -f "$out"
  return $rc
}

do_units() {
  section "Размерности формул (units_typed)"
  # По образцу Physlib/Units/Dimension.lean: размерность = вектор экспонент,
  # умножение складывает. Ловит P-004 (kappa*n^2/p с лишней размерностью)
  # машинно, а не чтением UNITS-AUDIT руками. Без Mathlib: 200 строк, работает везде.
  if [ ! -f checks/units_typed.py ]; then
    # FAIL-CLOSED: отсутствие судящего чекера = провал гейта (proposal 95 кодера)
    echo "    FAIL: checks/units_typed.py отсутствует — удалён? fail-closed, гейт обязан его видеть"
    return 1
  fi
  if ! python3 checks/units_typed.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest размерностной алгебры"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  python3 checks/units_typed.py >"$out" 2>&1 || rc=$?
  if [ "$rc" -eq 0 ]; then
    echo "    OK: размерности формул сходятся"
  else
    echo "    РАСХОЖДЕНИЕ (P-004):"
    grep -E "^    [a-z]|лишнее" "$out" | head -6 | sed "s/^/      /"
  fi
  rm -f "$out"
  return $rc
}

do_empirical() {
  section "Эмпирика -> Lean (empirical_scan)"
  # Правило docs/LEAN-FROM-EMPIRICS.md: passed-эксперимент обязан иметь Lean-следствие
  # в lab/empirical-lean-links.json — либо теорему, либо явный список missing.
  # Покрыто 01.12: 4108 -> две теоремы (доказываются), 4107 -> три missing
  # (политика ремонта и k-out-of-m в Lean отсутствуют), 4106 -> unknown.
  if [ ! -f tools/empirical_scan.py ]; then
    # FAIL-CLOSED: отсутствие судящего чекера = провал гейта (proposal 95 кодера)
    echo "    FAIL: tools/empirical_scan.py отсутствует — удалён? fail-closed, гейт обязан его видеть"
    return 1
  fi
  if ! python3 tools/empirical_scan.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest empirical_scan"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  python3 tools/empirical_scan.py --gaps >"$out" 2>&1 || rc=$?
  if [ "$rc" -eq 0 ]; then
    echo "    OK: все passed-эксперименты покрыты реестром"
  else
    echo "    ПРОБЕЛ: passed-эксперимент без Lean-следствия"
    grep -E "^    FINDING" "$out" | head -5 | sed "s/^/      /"
  fi
  rm -f "$out"
  return $rc
}

do_frontier() {
  section "Фронты Lean (lean_frontier)"
  # Принцип docs/LEAN-RESEARCH.md: за пределами изученного исследование переходит
  # в Lean. Чем больше теорем — тем виднее слон, НО только если они связаны.
  # Проверено 01.12: 317 теорем, связей с формулами 19 -> 301 теорема не присоединена.
  # Этот раздел не краснеет (инвентарь — не ошибка), он ПОКАЗЫВАЕТ фронты.
  if [ ! -f tools/lean_frontier.py ]; then
    # tools/lean_frontier.py — законно отсутствует (осознанное исключение, не тихий SKIP)
    echo "    ИСКЛЮЧЕНИЕ: tools/lean_frontier.py отсутствует по решению (см. tools/fix_fail_closed.py)"
    return 0
  fi
  if ! python3 tools/lean_frontier.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest lean_frontier"
    return 1
  fi
  timeout 180 python3 tools/lean_frontier.py --top 3 2>&1 | grep -E "^  [0-9]\.|^       " | head -12 | sed "s/^/    /"
  return 0
}

do_verify() {
  section "Инструменты приёмки и научной честности (verify)"
  # Предложение 81 кодера: четыре инструмента P1/P2 были написаны и НЕ вызваны.
  # Инструмент без вызова равен отсутствию (P-009).
  local rc=0

  # 1) Доказательство двух независимых сборок (T-P2-1): trust_level=two_independent_builds
  #    нельзя ставить без побайтовой идентичности и РАЗНЫХ build_id.
  if [ -f tools/trusted_reproducibility.py ]; then
    if python3 tools/trusted_reproducibility.py --selftest >/dev/null 2>&1; then
      echo "    ok trusted_reproducibility (selftest 5/5)"
    else
      echo "    FAIL trusted_reproducibility selftest"; rc=1
    fi
  fi

  # 2) Заметки перевода (T-P2-6): ТОЖДЕСТВО без РАСХОЖДЕНИЯ — ложное отождествление.
  if [ -f tools/translation_notes_lint.py ] && [ -f docs/TRANSLATION-NOTES.md ]; then
    if python3 tools/translation_notes_lint.py docs/TRANSLATION-NOTES.md >/dev/null 2>&1; then
      echo "    ok translation_notes_lint"
    else
      echo "    FAIL translation_notes_lint"; rc=1
    fi
  fi

  # 3) Активный фронт (T-P1-4): определение фронта в коде, а не в прозе.
  if [ -f tools/strict_front.py ]; then
    if python3 tools/strict_front.py --help >/dev/null 2>&1; then
      echo "    ok strict_front (импортируется)"
    else
      echo "    FAIL strict_front"; rc=1
    fi
  fi

  # 4) Квота ready-доски (T-P1-4): verify_value важнее expand_source на фронте.
  if [ -f tools/front_quota.py ]; then
    if python3 tools/front_quota.py --help >/dev/null 2>&1; then
      echo "    ok front_quota (импортируется)"
    else
      echo "    FAIL front_quota"; rc=1
    fi
  fi

  # 5) Импакт против циклов (ответ на вопрос владельца 07.12): сводит закрытые
  #    пункты доски с журналом. Подключение = вызов (P-009); отчёт печатается по
  #    запросу: `python3 tools/impact_report.py`.
  if [ -f tools/impact_report.py ]; then
    if python3 tools/impact_report.py >/dev/null 2>&1; then
      echo "    ok impact_report (импакт/цикл)"
    else
      echo "    FAIL impact_report"; rc=1
    fi
  fi

  if [ "$rc" -eq 0 ]; then
    echo "    все инструменты приёмки подключены и живы"
  fi
  return $rc
}

do_cslibprobe() {
  section "CSLib probe: gate of the pilot (by request, not in the auto set)"
  # The pilot lives in its own Lake project `cslib-probe/`: toolchain v4.36.0,
  # cslib by tag v4.36.0. `laws/` is not touched, and the proof count of the
  # pilot is a separate number: checks/theorem_count.py reads only
  # laws/Medium + laws/Legacy, so the pilot cannot enter the live number.
  #
  # The lane is deliberately outside `all`: it needs a second toolchain and a
  # materialised Mathlib cache (GBs), so it is requested explicitly:
  #
  #     bash run.sh cslibprobe
  #
  # Fail-closed: missing package, import in either direction (laws -> probe or
  # probe -> laws), `sorry` in the pilot, or a PREREG.md edited after the run
  # are red. `--build` adds `lake build` of the package; when the toolchain or
  # `.lake` are absent the build prints N/A WITH THE REASON and does not turn
  # green by itself -- "not measured" is not "passed".
  if [ ! -f checks/cslib_probe.py ]; then
    # FAIL-CLOSED: absence of the judging checker is a gate failure
    echo "    FAIL: checks/cslib_probe.py is missing - fail-closed, the gate must see it"
    return 1
  fi
  if ! python3 checks/cslib_probe.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest cslib_probe (both sides: fires / silent / specific)"
    return 1
  fi
  python3 checks/cslib_probe.py --build
}

do_disk() {
  section "Диск (disk_guard)"
  # Индикатор — свободное место на C:, не df внутри WSL (P-023).
  # Если мало — disk_guard показывает, что можно удалить безопасно.
  if [ ! -f tools/disk_guard.py ]; then
    # tools/disk_guard.py — законно отсутствует (осознанное исключение, не тихий SKIP)
    echo "    ИСКЛЮЧЕНИЕ: tools/disk_guard.py отсутствует по решению (см. tools/fix_fail_closed.py)"
    return 0
  fi
  if ! python3 tools/disk_guard.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest disk_guard"
    return 1
  fi
  python3 tools/disk_guard.py --check 2>&1 | grep -E "^  C:|безопасно удалить|МАЛО" | sed "s/^/    /"
  return 0
}

do_maininbox() {
  section "Единый вход: сообщения от всех ролей (main_inbox)"
  # Правило: пропустить сообщение нельзя. Источники слиты в один файл
  # docs/MAIN-INBOX.md (control.db + ветки coder/* + CODER-QUEUE).
  # Практика 01.12: 85 непрочитанных, из них Lean-бандл exper (EdgeWidth.lean,
  # 7 теорем) и research-engine-pack кодера узнаны случайно.
  if [ ! -f tools/main_inbox.py ]; then
    # FAIL-CLOSED: отсутствие судящего чекера = провал гейта (proposal 95 кодера)
    echo "    FAIL: tools/main_inbox.py отсутствует — удалён? fail-closed, гейт обязан его видеть"
    return 1
  fi
  if ! python3 tools/main_inbox.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest main_inbox"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  python3 tools/main_inbox.py --new >"$out" 2>&1 || rc=$?
  if [ "$rc" -eq 0 ]; then
    echo "    OK: все сообщения прочитаны"
  else
    echo "    НЕПРОЧИТАННЫЕ (см. docs/MAIN-INBOX.md):"
    head -2 "$out" | sed "s/^/      /"
    echo "      отметить: python3 tools/main_inbox.py --ack"
  fi
  rm -f "$out"
  return $rc
}

do_accepted() {
  section "Принятые инструменты подключены (accepted)"
  # Предложение 89 кодера: 13 инструментов были приняты и НЕ вызваны.
  # Инструмент без вызова равен отсутствию (P-009). Здесь каждый вызывается
  # хотя бы раз — selftest, --check или --write.
  local rc=0

  # чекер, который сам проверяет подключённость — он обязан работать
  if [ -f checks/accepted_tools_wired.py ]; then
    if python3 checks/accepted_tools_wired.py >/tmp/atw.out 2>&1; then
      echo "    ok accepted_tools_wired: все инструменты подключены"
    else
      echo "    WRONG принят, но не подключён:"
      grep WRONG /tmp/atw.out | head -5 | sed "s/^/      /"
      rc=1
    fi
  fi

  # selftest'ы (быстрая проверка, что инструмент не сломан)
  if python3 tools/lean_batch.py --selftest >/dev/null 2>&1; then
    echo "    ok lean_batch"
  else
    echo "    FAIL lean_batch selftest"
    rc=1
  fi
  for t in maw_profile novelty_check prereg_check_method; do
    if [ -f "tools/$t.py" ]; then
      if python3 "tools/$t.py" --selftest >/dev/null 2>&1; then
        echo "    ok $t (selftest)"
      else
        echo "    FAIL $t selftest"; rc=1
      fi
    fi
  done

  # Пайплайн Lean Research Integration и извлечение контролей: настоящий
  # вердикт требует артефакта, которого в дереве нет (lab/state/lean-index)
  # либо записи в бандлы. Подключены selftest'ом — это «не сломан», а не
  # «дерево проверено»; разница названа в docs/PROBLEMS.md (P-031).
  # Явные пути, а не цикл: checks/accepted_tools_wired.py ищет буквальный tools/x.py.
  python3 tools/lean_baseline.py --selftest >/dev/null 2>&1 && echo "    ok lean_baseline (selftest)" || { echo "    FAIL lean_baseline selftest"; rc=1; }
  python3 tools/lean_kg_bridge.py --selftest >/dev/null 2>&1 && echo "    ok lean_kg_bridge (selftest)" || { echo "    FAIL lean_kg_bridge selftest"; rc=1; }
  python3 tools/lean_lab_handoff.py --selftest >/dev/null 2>&1 && echo "    ok lean_lab_handoff (selftest)" || { echo "    FAIL lean_lab_handoff selftest"; rc=1; }
  python3 tools/lean_research_queue.py --selftest >/dev/null 2>&1 && echo "    ok lean_research_queue (selftest)" || { echo "    FAIL lean_research_queue selftest"; rc=1; }
  # tools/controls_extract.py сюда НЕ подключён намеренно: у него есть --write,
  # а артефакта нет ни в одном бандле — подключение делало бы красным
  # checks/tool_artifacts.py (правило A2). Причина и владелец — в
  # docs/WIRING-EXEMPTIONS.json, долг — docs/PROBLEMS.md P-031.

  # upstream: новизна и кандидаты — должны запускаться, а не падать
  if [ -f tools/upstream_candidates.py ]; then
    python3 tools/upstream_candidates.py >/dev/null 2>&1 && echo "    ok upstream_candidates" || { echo "    FAIL upstream_candidates"; rc=1; }
  fi
  if [ -f tools/novelty_check.py ]; then
    if [ ! -d laws/PortProbe ]; then
      echo "    (novelty_check: нет laws/PortProbe — пропуск)"
    elif python3 tools/novelty_check.py --theorem Medium.kernel_step_subset --against laws/PortProbe >/dev/null 2>&1; then
      echo "    ok novelty_check (на реальной теореме)"
    else
      echo "    FAIL novelty_check (на реальной теореме)"; rc=1
    fi
  fi

  # prereg: все предрегистрации валидны
  if [ -f tools/prereg_check_method.py ]; then
    if python3 tools/prereg_check_method.py --all >/dev/null 2>&1; then
      echo "    ok prereg_check_method (все предрегистрации)"
    else
      echo "    FAIL prereg_check_method"; rc=1
    fi
  fi

  # генераторы состояния: один взгляд на систему
  if [ -f tools/system_state.py ]; then
    if python3 tools/system_state.py >/dev/null 2>&1; then
      echo "    ok system_state (снимок составлен)"
    else
      echo "    (system_state: без БД — «НЕ ПОСЧИТАНО», это норма)"
    fi
  fi
  if [ -f tools/lab_metrics.py ]; then
    python3 tools/lab_metrics.py --science >/dev/null 2>&1 && echo "    ok lab_metrics --science" || { echo "    FAIL lab_metrics"; rc=1; }
  fi
  if [ -f tools/elephant_table.py ]; then
    python3 tools/elephant_table.py >/dev/null 2>&1 && echo "    ok elephant_table" || { echo "    FAIL elephant_table"; rc=1; }
  fi

  # остальные: проверяем, что импортируются и отвечают на --help
  # явные пути (не цикл): checks/accepted_tools_wired.py ищет буквальный tools/x.py
  for t in check_derived contradiction_graph questions_count strict_support prereg_check prereg_new kg_mining maw_profile; do
    case "$t" in
      check_derived)  python3 tools/check_derived.py --help >/dev/null 2>&1 && echo "    ok check_derived" ;;
      contradiction_graph) python3 tools/contradiction_graph.py --help >/dev/null 2>&1 && echo "    ok contradiction_graph" ;;
      questions_count) python3 tools/questions_count.py --help >/dev/null 2>&1 && echo "    ok questions_count" ;;
      strict_support) python3 tools/strict_support.py --help >/dev/null 2>&1 && echo "    ok strict_support" ;;
      prereg_check) python3 tools/prereg_check.py --help >/dev/null 2>&1 && echo "    ok prereg_check" ;;
      prereg_new) python3 tools/prereg_new.py --help >/dev/null 2>&1 && echo "    ok prereg_new" ;;
      kg_mining) python3 tools/kg_mining.py --help >/dev/null 2>&1 && echo "    ok kg_mining" ;;
      maw_profile) python3 tools/maw_profile.py --selftest >/dev/null 2>&1 && echo "    ok maw_profile" || { echo "    FAIL maw_profile selftest"; } ;;
    esac
  done

  return $rc
}

do_memory() {
  section "Память ноутбука (memory_guard)"
  # Индикатор — свободная физическая память Windows. `free` внутри WSL
  # показывает другое: vmmemWSL держит и кэш, и зарезервированное.
  if [ ! -f tools/memory_guard.py ]; then
    # tools/memory_guard.py — законно отсутствует (осознанное исключение, не тихий SKIP)
    echo "    ИСКЛЮЧЕНИЕ: tools/memory_guard.py отсутствует по решению (см. tools/fix_fail_closed.py)"
    return 0
  fi
  if ! python3 tools/memory_guard.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest memory_guard"
    return 1
  fi
  python3 tools/memory_guard.py --check 2>&1 | grep -E "Windows:|vmmemWSL|WSL:|вердикт" | sed "s/^/    /"
  return 0
}

do_instructionlint() {
  section "Инструкции: замер ядра (instruction_lint)"
  # Инструмент меряет обучающую цепочку: объём, дубли, правила, адресованные не
  # тому, кто читает. В preflight он НЕ стоит осознанно: сегодня он красный не
  # из-за регресса, а из-за предсуществующего долга — в четырёх карточках
  # рабочих есть правила для main. Долг записан в docs/PROBLEMS.md (P-032,
  # владелец main), а правило живёт отдельной секцией: `run.sh instructionlint`
  # краснеет по требованию, а не молчит (PROTOCOL §12).
  if [ ! -f tools/instruction_lint.py ]; then
    echo "    FAIL: tools/instruction_lint.py отсутствует"
    return 1
  fi
  python3 tools/instruction_lint.py
}

do_commutator() {
  section "Карта коммутаторов шага (commutator_map)"
  # PR-01 / M-92: один прибор на три прецедента «порядок важен» (FINDING-142,
  # WHERE-WE-ARE 19.3, M-64). Переставляет пары соседних операций step в КОПИИ
  # core/ и мерит Δ на замороженном probe-наборе; канон обязан остаться
  # побитово тем же (`git status --porcelain -- core` пуст — это проверяет сам
  # прибор, а не глаз). Сборка песочницы ~30 с, поэтому лан гоняется отдельно:
  #   bash run.sh commutator
  # Значения по умолчанию те же, что в лане 3 секции exp: --selftest здесь не
  # нужен, лан 3 гоняет прибор целиком.
  python3 checks/commutator_map.py
}

do_gatewiring() {
  section "Детектор fail-open (gate_wiring)"
  # Предложение 95 кодера: удаление судящего чекера зеленело гейт, и это никто
  # не ловил — сам детектор был не подключён.
  if [ ! -f checks/gate_wiring.py ]; then
    echo "    FAIL: checks/gate_wiring.py отсутствует — детектор дыры удалён"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  python3 checks/gate_wiring.py >"$out" 2>&1 || rc=$?
  if [ "$rc" -eq 0 ]; then
    echo "    ok: ни одного fail-open"
  else
    echo "    FAIL: fail-open SKIP на судящих чекерах:"
    grep WRONG "$out" | head -5 | sed "s/^/      /"
  fi
  rm -f "$out"
  return $rc
}

do_leancontext() {
  section "Контекст доказанного перед дизайном (lean_context)"
  # Правило владельца (02.12): лаба читает ВСЕ теоремы перед каждым дизайном.
  # Причина: exper ставит задачи сам и может проектировать то, что УЖЕ доказано
  # в Lean — тратя прогоны на проверку теоремы.
  if [ ! -f tools/lean_context.py ]; then
    echo "    FAIL: tools/lean_context.py отсутствует — контекст не читается"
    return 1
  fi
  if ! python3 tools/lean_context.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest lean_context"
    return 1
  fi
  python3 tools/lean_context.py --ready 2>&1 | head -3 | sed "s/^/    /"
  return 0
}

do_readme() {
  section "README: авто-блок свежий (readme_regen)"
  # README — лицо репозитория. Блок между <!-- README:auto:start/end -->
  # генерируется tools/readme_regen.py раз в сутки (watcher). Здесь проверяем,
  # что он не устарел, и что в доках нет маркеров merge-конфликта.
  if [ ! -f tools/readme_regen.py ]; then
    echo "    FAIL: tools/readme_regen.py отсутствует"
    return 1
  fi
  if ! python3 tools/readme_regen.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest readme_regen"
    return 1
  fi
  local rc=0
  if python3 tools/readme_regen.py --check >/dev/null 2>&1; then
    echo "    ok: авто-блок свежий"
  else
    echo "    FAIL: авто-блок README устарел — python3 tools/readme_regen.py --write"
    rc=1
  fi
  if [ -f checks/no_conflict_markers.py ]; then
    if python3 checks/no_conflict_markers.py >/dev/null 2>&1; then
      echo "    ok: маркеров merge-конфликта нет"
    else
      echo "    FAIL: в доках остались маркеры <<<<<<< / >>>>>>>"
      rc=1
    fi
  fi
  return $rc
}

do_designqueue() {
  section "Очередь дизайнов по Lean-контексту (design_reprioritize)"
  # Правило владельца (02.12): лаба МОЖЕТ менять дизайны и их очередь после
  # чтения теорем, если так импактнее для цели. Здесь проверяем, что блок
  # переприоритизации в DESIGN-QUEUE не устарел.
  if [ ! -f tools/design_reprioritize.py ]; then
    echo "    FAIL: tools/design_reprioritize.py отсутствует"
    return 1
  fi
  if ! python3 tools/design_reprioritize.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest design_reprioritize"
    return 1
  fi
  python3 tools/design_reprioritize.py --report 2>&1 | grep -E "^## [0-9]\." | sed "s/^/    /"
  return 0
}

do_migrations() {
  section "Предрегистрации миграций (migration_prereg)"
  # Правило из kg_mining: кандидат без ДИСКРИМИНИРУЮЩЕГО предсказания есть
  # инвентарь, не задача. "Станет лучше" не принимается, "40с -> 8с" принимается.
  # Миграция Python<->Rust - тот же случай: без предрегистрации любая переписка
  # объясняется задним числом.
  if [ ! -f tools/migration_prereg.py ]; then
    echo "    FAIL: tools/migration_prereg.py отсутствует"
    return 1
  fi
  if ! python3 tools/migration_prereg.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest migration_prereg"
    return 1
  fi
  local rc=0 n=0 bad=0
  for f in docs/migrations/*.md; do
    [ -e "$f" ] || continue
    n=$((n + 1))
    if ! python3 tools/migration_prereg.py --check "$f" >/dev/null 2>&1; then
      echo "    FAIL: $f - предсказание не дискриминирующее или поля не хватает"
      bad=$((bad + 1))
      rc=1
    fi
  done
  if [ "$n" -eq 0 ]; then
    echo "    ok: предрегистраций нет (миграции не начаты)"
  elif [ "$bad" -eq 0 ]; then
    echo "    ok: $n предрегистраций, все с числами до/после"
  fi
  return $rc
}

do_fnv() {
  section "Паритет FNV-1a (fnv_parity)"
  # P0-1: в crate было ДВА хеша под именем «FNV-1a» с одинаковыми константами
  # и РАЗНЫМ режимом слияния (word в trace.rs, byte в exp_b_unit.rs):
  # word=3d51db20ec36e0ca, byte=041f68a7a7823685. Режимы названы, и этот чекер
  # ДОКАЗЫВАЕТ, что каждый совпадает с независимой Python-реализацией по
  # спецификации FNV-1a. Если кто-то поменяет константу, порядок байтов или
  # режим — чекер краснеет.
  if [ ! -f checks/fnv_parity.py ]; then
    echo "    FAIL: checks/fnv_parity.py отсутствует"
    return 1
  fi
  if ! python3 checks/fnv_parity.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest fnv_parity"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  python3 checks/fnv_parity.py >"$out" 2>&1 || rc=$?
  if [ "$rc" -eq 0 ]; then
    grep -E "^  (word|byte)" "$out" | sed "s/^/    /"
  else
    echo "    FAIL: паритет FNV-1a нарушен"
    head -4 "$out" | sed "s/^/      /"
  fi
  rm -f "$out"
  return $rc
}

do_oracles() {
  section "Оракулы динамики (P0-2): энергия, поле"
  # P0-2: у динамики Rust не было независимого оракула — все живые проверки
  # читают выход того же бинарника, и ошибка знака проходит незамеченной.
  # Оракулы ниже — НЕЗАВИСИМАЯ реализация по формуле, сверка по битам f64.
  # Механизмы охватываются ПО ОДНОМУ; поле и RNG отдельно от энергии.
  local rc=0 out
  for chk in oracle_energy_step oracle_field_regrow oracle_field_step oracle_rng; do
    if [ ! -f "checks/$chk.py" ]; then
      echo "    FAIL: checks/$chk.py отсутствует"
      rc=1
      continue
    fi
    if ! python3 "checks/$chk.py" --selftest >/dev/null 2>&1; then
      echo "    FAIL: selftest $chk"
      rc=1
      continue
    fi
    out=$(mktemp)
    if python3 "checks/$chk.py" >"$out" 2>&1; then
      grep -E "^ОРАКУЛ" "$out" | sed "s/^/    /"
    else
      echo "    FAIL: $chk"
      head -3 "$out" | sed "s/^/      /"
      rc=1
    fi
    rm -f "$out"
  done
  return $rc
}

do_mapedges() {
  section "Семантика рёбер карты (map_edge_semantics)"
  # Аудит lit (02.12): map_contract проверяет ЦЕЛОСТНОСТЬ, но не СЕМАНТИКУ.
  # Найдено на HEAD: самосвязь W3-0041->W3-0041 принималась; GAP-LIT-0001 имел
  # 848 ВХОДЯЩИХ рёбер (660 supports + 188 refines) и 0 исходящих — узел-сток,
  # искусственный центр: к одному пробелу присоединено всё.
  # Этот чекер ловит самосвязи, неизвестные типы и «подтверждение пробела».
  if [ ! -f checks/map_edge_semantics.py ]; then
    echo "    FAIL: checks/map_edge_semantics.py отсутствует"
    return 1
  fi
  if ! python3 checks/map_edge_semantics.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest map_edge_semantics"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  python3 checks/map_edge_semantics.py >"$out" 2>&1 || rc=$?
  if [ "$rc" -eq 0 ]; then
    echo "    ok: рёбра без семантических нарушений"
  else
    echo "    ИНФОРМАЦИОННО: нарушения есть (карантин сохранён, не удалены):"
    grep -E "^нарушений|УЗЕЛ-СТОК" "$out" | head -4 | sed "s/^/      /"
    # P-137: «долг, не регресс» — это утверждение о ДИНАМИКЕ, и оно проверяется
    # потолком, равным сегодняшнему долгу (1120 = M-ES4 1088 + M-ES2 31 + M-ES1 1).
    # храповиком: число не должно превышать объявленный потолок. Молчаливое
    # освобождение от гейта заменяет слово числом.
    local now ceiling
    now=$(grep -oE "^нарушений:[[:space:]]*[0-9]+" "$out" | grep -oE "[0-9]+" | head -1)
    ceiling=${MAP_EDGE_DEBT_CEILING:-1120}
    if [ -n "$now" ] && [ "$now" -le "$ceiling" ]; then
      echo "    долг ${now} <= потолка ${ceiling} (не регресс)"
      rc=0
    else
      echo "    FAIL: нарушений ${now:-?} больше потолка ${ceiling} — долг вырос"
      rc=1
    fi
  fi
  rm -f "$out"
  return $rc
}

do_priority() {
  section "Приоритизация научных вопросов lit (research_priority)"
  # Аудит lit P1: роль спрашивала «какие публикации ещё добавить», а должна
  # спрашивать «какое неизвестное сильнее всего ограничивает понимание выживания».
  # Инструмент считает V = I·U·R·P/C по ФАКТАМ дерева с указанием атома каждого
  # числа; веса — только в lab/research-priority.json (fail-closed без файла).
  if [ ! -f tools/research_priority.py ]; then
    echo "    FAIL: tools/research_priority.py отсутствует"
    return 1
  fi
  if [ ! -f lab/research-priority.json ]; then
    echo "    FAIL: lab/research-priority.json отсутствует — ранжирование без весов запрещено"
    return 1
  fi
  if ! python3 tools/research_priority.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest research_priority"
    python3 tools/research_priority.py --selftest 2>&1 | grep FAIL | head -5 | sed "s/^/      /"
    return 1
  fi
  echo "    ok: selftest research_priority"
  if [ -f literature/priority/questions.json ]; then
    python3 tools/research_priority.py --questions literature/priority/questions.json --top 3 2>&1 \
      | sed -n "1,8p" | sed "s/^/    /"
  fi
  return 0
}

do_mapevidence() {
  section "Доказательность карты (map_evidence) — ШЕСТЬ независимых статусов"
  # Э1 аудита lit (P0): locator_status=verified означал только «DOI разрешился»,
  # но НЕ «цитата подтверждена». Для access=fragment/full проверки по тексту
  # не было вовсе, и confidence=high ставился по разрешённому DOI — это ложь.
  # Теперь шесть статусов: identifier_resolved, bibliography_matched,
  # source_access_verified, quote_verified, locator_verified,
  # interpretation_reviewed. Потолок: high только при первых трёх + цитате.
  if [ ! -f checks/map_evidence.py ]; then
    echo "    FAIL: checks/map_evidence.py отсутствует"
    return 1
  fi
  if ! python3 checks/map_evidence.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest map_evidence"
    return 1
  fi
  if [ ! -f checks/map_evidence_tests.py ]; then
    echo "    FAIL: checks/map_evidence_tests.py отсутствует (adversarial не проверен)"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  python3 checks/map_evidence_tests.py >"$out" 2>&1 || rc=$?
  if [ "$rc" -eq 0 ]; then
    grep -E "ADVERSARIAL" "$out" | sed "s/^/    /"
  else
    echo "    FAIL: adversarial-тесты доказательности"
    grep "FAIL" "$out" | head -4 | sed "s/^/      /"
  fi
  rm -f "$out"
  return $rc
}

do_leangraph() {
  section "Граф реестра Lean (lean_graph) — семантический валидатор"
  # Формализатор 02.12: валидатор реестра `lab/lean-formula-links.json` с 13
  # кодами ошибок. Дополняет `lean_refs` (тот проверяет существование
  # деклараций), а этот — СЕМАНТИКУ связей и формата.
  if [ ! -f checks/lean_graph.py ]; then
    echo "    FAIL: checks/lean_graph.py отсутствует"
    return 1
  fi
  if ! python3 checks/lean_graph.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest lean_graph"
    return 1
  fi
  # Правило «verbatim carry vs расхождение» проверяется на настоящем индексаторе в
  # одноразовом git-дереве: с 02.12 индексатор запрещал carry, который репозиторий
  # делает намеренно, и Lean-контур молча жил на индексе двухнедельной давности.
  if [ ! -f checks/lean_index_carry.py ]; then
    echo "    FAIL: checks/lean_index_carry.py отсутствует"
    return 1
  fi
  if ! python3 checks/lean_index_carry.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest правила carry в индексаторе Lean"
    python3 checks/lean_index_carry.py --selftest 2>&1 | head -3 | sed "s/^/      /"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  # --ensure-index: индекс Lean строится из приколотого дерева (~1.3 с) и
  # прибивается к HEAD (E010). Без этого устаревший индекс молчал: с 02.12 по
  # 16.12 весь Lean-контур оценивался по индексу двухнедельной давности.
  python3 checks/lean_graph.py --ensure-index >"$out" 2>&1 || rc=$?
  grep -E "^  (ok|errors|warns):" "$out" | sed "s/^/    /"
  if [ "$rc" -ne 0 ]; then
    echo "    FAIL: реестр невалиден"
    grep -E "ERROR" "$out" | head -3 | sed "s/^/      /"
  fi
  # E1 (цикл 1403): research-очередь из СВЕЖЕГО индекса (--ensure-index выше прибил
  # его к HEAD). Вывод в temp через --output, чтобы не пачкать дерево. Отказ
  # инструмента — FAIL; пустая очередь — INFO (может быть легитимно пустой).
  local qout
  qout=$(mktemp)
  if ! python3 tools/lean_research_queue.py --output "$qout" >/dev/null 2>&1; then
    echo "    FAIL: lean_research_queue не отработал на свежем индексе"
    rc=1
  elif [ ! -s "$qout" ]; then
    echo "    INFO: lean_research_queue дал пустую очередь (проверить вручную)"
  else
    echo "    ok lean_research_queue: очередь из свежего индекса ($(wc -c < "$qout") байт)"
  fi
  rm -f "$qout"
  rm -f "$out"
  return $rc
}

do_proposals() {
  section "Предложения применены (proposals_applied)"
  # Инцидент 02.12, ДВАЖДЫ за заход: владелец спросил «всё доделал?» — и оба раза
  # находилось одно: PROPOSED-LINKS имел status=pending_commit, хотя все 12 связей
  # уже были внесены (файл вводил в заблуждение), а F-019 не был помечен импортом.
  # Оба — ОДИН класс: предложение сделано, статус не обновлён. Глазами ищется
  # долго, машиной — за секунду.
  if [ ! -f checks/proposals_applied.py ]; then
    echo "    FAIL: checks/proposals_applied.py отсутствует"
    return 1
  fi
  if ! python3 checks/proposals_applied.py --selftest >/dev/null 2>&1; then
    echo "    FAIL: selftest proposals_applied"
    return 1
  fi
  local out rc=0
  out=$(mktemp)
  python3 checks/proposals_applied.py >"$out" 2>&1 || rc=$?
  if [ "$rc" -eq 0 ]; then
    sed "s/^/    /" "$out" | head -2
  else
    echo "    FAIL: статусы предложений расходятся с реестром"
    grep -E "^  M-PA" "$out" | head -4 | sed "s/^/      /"
  fi
  rm -f "$out"
  return $rc
}

do_litstatus() {
  section "Статусы доказательности карты (lit_status_audit)"
  # coder proposal 202, Э1 аудита lit. map_ingest больше НЕ ставит high без
  # quote_verified, но 247 ИСТОРИЧЕСКИХ атомов уже получили high по разрешённому
  # DOI. Ни один атом не проверен по полному тексту (quote_verified=0).
  # Печатаем ИНФОРМАЦИОННО: это долг, а не регресс. Красить будем, когда
  # high_without_quote_verified начнёт РАСТИ.
  if [ ! -f checks/lit_status_audit.py ]; then
    echo "    пропуск: checks/lit_status_audit.py отсутствует"
    return 0
  fi
  local out rc=0
  out=$(mktemp)
  python3 checks/lit_status_audit.py >"$out" 2>&1 || rc=$?
  grep -E "^lit_status:" "$out" | sed "s/^/    /"
  rm -f "$out"
  # P-137: прежняя строка была `return 0` — то есть падение чека не меняло вердикт
  # секции, и «проверка» не могла провалиться. Информационность (247 исторических
  # high без quote_verified) — это долг, а он выражается храповиком, а не молчанием:
  # число не должно расти. Порог — единственное место, где «долг» разрешён.
  if [ "$rc" -ne 0 ]; then
    local debt
    debt=$(grep -oE "high_without_quote_verified=[0-9]+" "$out" | grep -oE "[0-9]+" | head -1)
    if [ -n "$debt" ] && [ "$debt" -le "${LIT_HIGH_DEBT_CEILING:-247}" ]; then
      echo "    ИНФОРМАЦИОННО: rc=$rc при долге $debt <= ${LIT_HIGH_DEBT_CEILING:-247} (не регресс, число не растёт)"
      return 0
    fi
    echo "    FAIL: lit_status_audit rc=$rc (долг ${debt:-?}) — это регресс, а не исторический хвост"
    return $rc
  fi
  return 0
}

do_experiments() {
  section "Контур экспериментов (schemas v2, prerun, passport, metrics)"
  # Аудит experimenter 02.12: контур был переустроен аддитивно — 3 схемы,
  # 6 инструментов, 16 правил R001..R016. Ничего не запускается само, ни один
  # существующий гейт не снят. Правило «кампания выдаётся ОДИН раз, приказ на
  # каждый прогон не требуется» уже в lab/policy/rights.json (exper.self_service
  # = run_fully = true) и в docs/DECISION-exper-experiment-autonomy.md.
  local bad=0 f
  for f in \
    lab/validators/experiment_spec_check.py \
    tools/experiment_prerun.py \
    tools/experiment_passport.py \
    tools/evidence_integrate.py \
    tools/experiment_opportunity.py \
    tools/experiment_metrics.py
  do
    if [ ! -f "$f" ]; then
      echo "    FAIL: $f отсутствует"
      bad=$((bad + 1))
      continue
    fi
    if python3 "$f" --selftest >/dev/null 2>&1; then
      printf "    ok   %s\n" "$(basename "$f")"
    else
      echo "    FAIL: selftest $(basename "$f")"
      bad=$((bad + 1))
    fi
  done
  # метрики научной полноты — информационно, это состояние, а не регресс
  if [ -f tools/experiment_metrics.py ]; then
    python3 tools/experiment_metrics.py 2>/dev/null | grep -E '"bundles"|"bundles_complete"|"with_prereg"' | head -3 | sed "s/^/    /"
  fi
  return $bad
}

case "$WHAT" in
  quick)
    # Пре-пуш: тот же preflight и те же проверки, что в `all`, кроме компиляторов
    # (test, lean, verus, build) и тяжёлых симуляций exp. Повод (цикл 1092, прогон
    # 48177690200): `all` идёт 30+ минут, поэтому перед пушем его не гоняли, и три
    # детерминированные проверки (units_symbol_audit, finding_elephant_line,
    # embeddings_fresh) краснели только на CI.
    run_preflight
    if [ $? -ne 0 ]; then
      echo "ЕСТЬ ПРОВАЛЫ (код 1): провалились разделы: preflight"
      exit 1
    fi
    make_pin || {
      echo "ЕСТЬ ПРОВАЛЫ (код 1): провалился pin"
      exit 1
    }
    trap 'drop_pin' EXIT
    gate_start reach dispatcher claims audit kg export agents lab inbox maininbox
    gate_wait_all
    gate_report
    ;;
  test)   do_test;   keep $? test ;;
  lean)   do_lean;   keep $? lean ;;
  reach)  do_reach;  keep $? reach ;;
  dispatcher) do_dispatcher; keep $? dispatcher ;;
  preflight) run_preflight; keep $? preflight ;;
  build)  do_build;  keep $? build ;;
  exp)    do_exp;    keep $? exp ;;
  kg)     do_kg;     keep $? kg ;;
  models) do_models; keep $? models ;;
  lab)    do_lab;    keep $? lab ;;
  verus)  do_verus;  keep $? verus ;;
  claims) do_claims; keep $? claims ;;
  audit)  do_audit;  keep $? audit ;;
  export) do_export; keep $? export ;;
  agents) do_agents; keep $? agents ;;
  policy) do_policy; keep $? policy ;;
  mapdrift) do_mapdrift; keep $? mapdrift ;;
  findinglint) do_findinglint; keep $? findinglint ;;
  findingartifacts) do_findingartifacts; keep $? findingartifacts ;;
  taskschema) do_taskschema; keep $? taskschema ;;
  inbox) do_inbox; keep $? inbox ;;
  sorrycode) do_sorrycode; keep $? sorrycode ;;
  leanfull) do_leanfull; keep $? leanfull ;;
  statementlint) do_statementlint; keep $? statementlint ;;
  auditappend) do_auditappend; keep $? auditappend ;;
  units) do_units; keep $? units ;;
  empirical) do_empirical; keep $? empirical ;;
  frontier) do_frontier; keep $? frontier ;;
  verify) do_verify; keep $? verify ;;
  accepted) do_accepted; keep $? accepted ;;
  instructionlint) do_instructionlint; keep $? instructionlint ;;
  leancontext) do_leancontext; keep $? leancontext ;;
  readme) do_readme; keep $? readme ;;
  designqueue) do_designqueue; keep $? designqueue ;;
  mapedges) do_mapedges; keep $? mapedges ;;
  mapevidence) do_mapevidence; keep $? mapevidence ;;
  leangraph) do_leangraph; keep $? leangraph ;;
  proposals) do_proposals; keep $? proposals ;;
  litstatus) do_litstatus; keep $? litstatus ;;
  experiments) do_experiments; keep $? experiments ;;
  priority) do_priority; keep $? priority ;;
  migrations) do_migrations; keep $? migrations ;;
  fnv) do_fnv; keep $? fnv ;;
  oracles) do_oracles; keep $? oracles ;;
  commutator) do_commutator; keep $? commutator ;;
  gatewiring) do_gatewiring; keep $? gatewiring ;;
  disk) do_disk; keep $? disk ;;
  cslibprobe) do_cslibprobe; keep $? cslibprobe ;;
  memory) do_memory; keep $? memory ;;
  maininbox) do_maininbox; keep $? maininbox ;;
  recall)  do_recall;  keep $? recall ;;
  gatefault) do_gatefault; keep $? gatefault ;;
  honesty) do_honesty; keep $? honesty ;;
  all)
    run_preflight
    preflight_rc=$?
    if [ "$preflight_rc" -ne 0 ]; then
      echo "ЕСТЬ ПРОВАЛЫ (код 1): провалились разделы: preflight"
      exit 1
    fi
    make_pin || {
      echo "ЕСТЬ ПРОВАЛЫ (код 1): провалился pin"
      exit 1
    }
    trap 'drop_pin' EXIT

    # DAG: reach начинается сразу после lean, exp после build.
    # Другие независимые секции не ждут завершения этих зависимостей.
    gate_start test lean dispatcher verus claims audit kg export agents lab build inbox maininbox
    gate_wait lean
    gate_start reach
    gate_wait build
    if pin_assert_clean "перед запуском exp"; then
      gate_start exp
    else
      echo "GATE_RED: exp не запущена — pinned source tree dirty"
      GATE_RC[exp]=125
      GATE_T[exp]="dirty"
    fi
    gate_wait_all
    gate_report
    ;;
  *)
    echo "usage: run.sh [all|quick|preflight|build|test|lean|reach|dispatcher|verus|exp|models|kg|claims|audit|export|agents|lab|recall|priority|accepted|instructionlint|gatefault|honesty|cslibprobe]"
    exit 2
    ;;
esac

echo
set +x
if [ "$RC" -ne 0 ]; then
  echo "ЕСТЬ ПРОВАЛЫ (код $RC): провалились разделы:$FAILED"
  step=$(first_failed_step)
  if [ -n "${FIRST_FAIL_STEP:-}" ]; then
    step="$FIRST_FAIL_STEP"
  fi
  if [ -n "$step" ]; then
    echo ">>> первый провалившийся шаг: $step"
  fi
  echo ">>> трассировка: $TRACE"
  exit 1
fi
set +x
echo "ВСЁ ЗЕЛЁНОЕ"
