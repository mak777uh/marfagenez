# Literature ↔ formal ↔ empirical context and safe agent routing — cycle 1451 (2026-12-22)

### Вопрос
Как сделать так, чтобы агент, открыв формулу или эксперимент, получал не только KG-узлы, но и реальный литературный материал, который эти узлы используют, а межагентные сообщения были адресованы в соответствии с principal rights.json и не терялись на границе страницы/терминала?

### Аудит
- В репозитории уже есть kg/lit-refs.json, literature/map/atoms.jsonl и literature/map/edges.jsonl: crosswalk связывает F-/C-/другие KG IDs с атомами литературной карты.
- В агентском KG-context до этого попадали текст, evidence и relations, но не математический блок math формулы и не литературные атомы по crosswalk.
- TaskVersion schema содержит kg_refs и sources[{doi,url,locator,...}]; прежний reference collector не включал kg_refs и не превращал источники в литературу.
- Inbox scope был привязан к текущему task department, хотя principals lit и exper в rights.json имеют department=research; main должен видеть все workcells.
- Один inbox page мог скрыть общий объём backlog; полный body требовал отдельного чтения, но terminal text ещё не демонстрировал реальные научные данные.

### Изменение
- Добавлен read-only bounded literature resolver: kg/lit-refs.json → literature/map/atoms.jsonl → one-hop edges.jsonl.
- Поддержаны refs на KG IDs, atom IDs, DOI, PMID, arXiv, URL и locator. Возвращаются source SHA-256, confidence, access/locator, DOI, условия, statement, bounded quotes/notes и литература-связи.
- Ограничения: максимум 32 атома и 64 литературных ребра; явные атомы не обрезаются молча, превышение сообщает LIMIT_EXCEEDED. Полная карта никогда не помещается в prompt.
- Missing paths, symlink escape, файл больше 32 MiB, duplicate atom ID и malformed JSONL не выдаются за пустой индекс: UNAVAILABLE или INVALID_INDEX.
- Formula KG records включают bounded math (LaTeX и symbol units) и data.lit_ref; epistemic status формулы/claim не меняется.
- TaskVersion kg_refs теперь входит в строгую KG-resolution path. sources DOI/PMID/arXiv/URL/locator передаются в literature resolver и могут быть разрешены без фиктивной KG edge.
- Agent context compiler uses the combined resolver. Text context показывает bounded literature atom previews, DOI/locator/confidence/access/conditions and unresolved state.
- Inbox audience derived from rights.json: research principals see department:research plus experiments/formulas/knowledge; main sees all four workcells plus research. Optional department args can narrow but not widen scope.
- Inbox returns total counts and pagination offset across all pages. message-get stays full-body/read-only; message-read/ack preflight against direct/broadcast recipient and permitted department scope.
- Worker text now requests full body without forcing the current task department, so a research principal can read a message from another authorised research workcell.

### Проверки
- Added isolated tests for crosswalk resolution, one-hop literature edge, DOI/locator direct lookup, unmapped KG vs unknown DOI, duplicate atom ID rejection, missing index and live F-003→literature context.
- Added TaskVersion source extraction test and inbox scope/pagination coverage.
- Fast workflow now runs full research and agent-environment suites, message CLI smoke, and live research-cycle --department knowledge --ref F-003.
- This is read-only evidence retrieval. No KG atoms, formula records, scientific labels, datasets or experiment results are modified/promoted by context assembly.

### Граница
The full repository gate on the previous branch head 3290bcec8cc13d84c7c4b59ac4e16c5b1af54621 was still running at the start of this cycle. This commit triggers fresh Fast CI and full gate; no new-head CI result is claimed before the hosted runs finish. This protocol still does not launch dormant terminals or real external harness processes.
