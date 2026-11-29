# §15 Prior-work search — EXP-2026-4108 v2 (confirmatory run)

Дата поиска: 2026-11-29 (UTC). Исполнитель поиска: main (по правилу lab/MAIN.md §15, main применяет его и к main-owned задачам).

## 1. Научный граф проекта (kg/INSIGHTS/формулы/Q-NNN)

- kg/nodes.jsonl (на базе задачи 1d99f8b0): узел F-024 «Ядро выживания и его граница» (V(K), дискретная аппроксимация, полоса alpha) — родственная формализация границ выживания, не проверяет upkeep-семантику F-032. I-018/I-019 в kg/nodes.jsonl на базе отсутствуют (задокументировано в limitations задачи), берутся из docs/INSIGHTS.md: «## I-018 — supported» (стр. 302), «## I-019 — supported» (стр. 319).
- Обновление графа уже исполнено main коммитом 861cp (ec1467d2, после базы задачи, до прогона): узел F-032 «Стационарная ёмкость ремонта: порог и доступность upkeep» (latex dC/dt=(C0-C)/tau-gamma*d*C, C*=C0/(1+tau*gamma*d), gamma*=(C0-Cmin)/(tau*d*Cmin), cR<=E*(1+tau*gamma*d)/C0) и клейм C-009 (preregistered для EXP-2026-4108 v2, task_version_sha256=477beb67...) со связью derived_from F-032 и явным prior_work_decision.
- docs/FORMULA-REPAIR-CAPACITY.md (sha256 38ce8266... в inputs задачи) — полная формулировка F-032; docs/QUESTIONS.md Q-021 — вопрос о двух смертях (голод upkeep vs коллапс способности).
- Прежние findings: SUB-S3-formulas-v2-1 (F-032 derived, integrated, bundle bf5e408e...) — формула выведена и закрыта по форме; transient-модель I-019 (dD/dt, dC/dt, dE/dt) НЕ реплицируется этой задачей (узкий детерминированный тест алгебры).

## 2. Научные работы (EuropePMC, 2026-11-29)

Запросы (pageSize=8, resultType=core; сырые ответы сохранены в prior-work/epmc-q1..q4.json):
- q1 «repair capacity upkeep affordability protein» — релевантного прямого приоритета нет (термины размываются медициной).
- q2 «proteome maintenance energy cost chaperone» — ближе всего: 42849757 «Protein damage and repair in aging: Mechanisms, homeostasis and disease» (2026); 42685135 «Synergies and trade-offs in the heat shock response mechanism» (2026); 42817640 «Proteostasis and ageing dissidence» (2026). Тема стоимости протеомного обслуживания подтверждена как живая, но никто не тестировал разделение «коллапс способности» vs «голод от непосильного upkeep» в явной двухграничной постановке.
- q3 «protein damage repair rate growth trade-off» — 42602676 «Toward engineered microbial chassis for growth-production balancing» (2027); 42025458 «Energy constraint on human health» (2026) — торговля рост/поддержка узнаваема, постановка F-032 не воспроизведена.
- q4 «stationary maintenance vs growth allocation bacteria» — 42879477 «Global proteolysis during starvation governs proteome remodeling and a survival-regrowth trade-off» (2026); 42017685 «Synergistic interactions between glycogen and trehalose... stationary phase» (2026); 43092461 «The Molecular Basis of Fitness Costs...» (2026) — стационарное распределение ресурсов рост/ремонт изучается эмпирически; алгебраический тест порога gamma* и условия доступности cR отсутствует.

## 3. Решение (до прогона)

Продолжаем без изменения дизайна, с обоснованием новизны: задача — узкая детерминированная валидация алгебры собственной формулы F-032 (клойм C-009 уже в графе, preregistered), НЕ репликация чужого результата и НЕ новая биологическая механика. Прямого приоритета, дублирующего постановку (две границы: C*<=Cmin и cR*C*>E), ни в графе, ни в EuropePMC не найдено. Литература (стоимость proteostasis, trade-off рост/ремонт) не противоречит постановке и не требует изменения дизайна; связь с ней зафиксирована через lit_ref клейма C-009 (B9-03-0001, B8-05-0002 и др.).
