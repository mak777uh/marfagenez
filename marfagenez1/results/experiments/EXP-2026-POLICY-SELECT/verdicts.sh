#!/bin/bash
# Per-test verdict under the planted defect: does each test redden by name?
B=/root/wt/policy/core/target/release/deps/policy_select-0db2edfc19895dc9
for t in \
  sustains_does_not_depend_on_policy_nor_on_step \
  without_mutation_the_policy_is_inherited_exactly \
  without_mutation_no_policy_appears_that_was_not_there \
  selection_does_not_move_policy_shares_beyond_the_neutral_arm \
  the_birth_cap_does_not_explain_the_absent_selection_signal \
  policy_mutation_has_no_neutral_point_of_its_own
do
  out=$("$B" "$t" --exact --test-threads=1 2>&1)
  rc=$?
  verdict=$(echo "$out" | grep -oE "test result: (ok|FAILED)" | head -1)
  if [ -z "$verdict" ]; then verdict="ABORTED (rc=$rc)"; fi
  line=$(echo "$out" | grep -E "^test $t" | head -1)
  printf '%-64s %-22s %s\n' "$t" "$verdict" "$line"
done
