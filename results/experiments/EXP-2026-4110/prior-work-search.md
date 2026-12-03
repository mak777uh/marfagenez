# prior-work-search — EXP-2026-4110 (D-Q7s)

## Линия D-Q7 (ε_res / c_R экстраполяция, линия porog)
- D-Q7j..D-Q7q: серия точек h на gb={0.2,0.4,0.8}; результаты в lab/workcells/experiments/results/DQ7*/
- D-Q7o: atlas_summary.json — c(h) при gb=0.2 на грубых сетках; O1 FAIL 1/3 (border), selection bias 40% discard задокументирован
- D-Q7o follow-up (POSTHOC): h=3.125e-5 gb=0.2 → c2=2.591377070170662e-07 (post-hoc, раскрыто)
- D-Q7p: recon_2166.json → c_eig=2.596499299515834e-07 (точные GH-320 моменты, spectral)
- D-Q7q: FINDING-DQ7q.md:29 — "Ричардсон-экстраполяция NOT-CLAIMED: только две сетки … третьей нет" → прямой мотив D-Q7s
- exper D-Q7r: gb=0.4/0.8, h-сетка; результаты вне git (/root/exper-work/dq7r/)

## Дизайн-галерея
- docs/designs/: EXP-DQ12-F1, EXP-DQ13-G1, EXP-DQ8-N1 (draft, prereg=None), EXP-DQ7S-F1 (этот, prereg frozen)
- lab/policy/spec-v2-example.json — пример v2 (сам не проходит строгую схему)

## Проверки перед дизайном
- experiment_spec_check EXP-DQ7S-F1: PASS R001-R016 (после фикса R008 theorem assumptions)
- experiment_prerun: всё PASS кроме G002 in_scope=False (P-054) до review; после review G003/G010 PASS
- Независимое review: 3 раунда, APPROVED (review.json)
- Коллизий с exper (D-Q7r gb=0.4/0.8) нет: D-Q7s — единственная третья сетка при gb=0.2
