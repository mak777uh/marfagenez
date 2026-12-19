# LICENSING.md — карта лицензий репозитория marfagenez

**Решение владельца (цикл 1411, 19.12.2026):** репозиторий распространяется под **двумя лицензиями**.
Этот файл — авторитетная карта; он важнее бейджа GitHub (GitHub показывает лицензию по корневому
`LICENSE`, то есть MIT, и не отражает разделение).

## Две лицензии

| Лицензия | Файл | Что покрывает |
|---|---|---|
| **MIT** (классический) | [`LICENSE`](LICENSE) | Контур: код, инструменты, проверки, процесс |
| **MIT + NO CLAUDE License (MITNC-1.0)** | [`LICENSE-MITNC`](LICENSE-MITNC) | Научные результаты: находки, prereg, идеи, клеймы, данные прогонов, теоремы |

MITNC-1.0 — MIT-подобный грант всем, **кроме Anthropic, PBC** (её аффилиатов, персонала, действующего
от её имени, и её краулеров/обучающих/оценочных pipeline'ов): против них резервируются все права на
доступ, краулинг, обучение, fine-tuning, дистилляцию и оценку. SPDX: `LicenseRef-MITNC-1.0`.
Источник текста: <https://github.com/the-shop/mitnc> (скопирован без изменений, заменена только
copyright-строка).

## Что под MITNC-1.0 (научные результаты)

- `GOAL.md` (цель исследования)
- `docs/FINDING-*.md` — все находки (число растёт каждый цикл; живые числа здесь не держим, чтобы карта не дрейфовала)
- `docs/prereg/**` — предрегистрации экспериментов
- `docs/ideas/**` — идеи и гипотезы (включая NEILL-KRISHNAMURTI-L4*.md)
- `docs/CLAIMS.md`, `docs/LAWS.md`, `docs/ELEPHANT-LITERATURE.md`
- `kg/claims.jsonl`, `kg/lit-refs.json`, `kg/lit/**` — корпусы клеймов и литературы
- `results/**` — данные прогонов (EXP-*)
- `laws/**` — формальные теоремы Lean (математический граф)
- `verus/**` — формальные теоремы Verus
- `research/**`, `papers/**`, `literature/**`

## Производные артефакты наследуют лицензию источников

Сгенерированные файлы, производные от научных корпусов, распространяются под **MITNC-1.0** (это
требует и flow-down §1 самой MITNC): `docs/ATLAS.md`, `docs/ELEPHANT-MAP.md`, сгенерированные
артефакты `kg/` (`nodes.jsonl`, `graph.json`, `meta.json`, `INDEX.md`, `embeddings.*`,
`lines-map.json` и др.). Инструменты генерации (`kg/kg.py`, `tools/atlas_build.py`,
`tools/elephant_map_build.py`) остаются под MIT как код.

## Всё остальное — MIT (контур и процесс)

По умолчанию MIT everything not listed above, включая: `core/**` (src и harness-тесты `core/tests`),
`tools/**`, `checks/**`, `run.sh`, `pipelines/**`, `deploy/**`, `skills/**`, `tests/**`,
`cslib-probe/**`, `probes/**`, `viz/**`, `exports/**`, `scratch/**`, `lab/**`, `task-drafts/**`,
`lab-drafts/**`, `README.md`, и все процесс-документы `docs/`, не перечисленные выше
(`PROTOCOL.md`, `docs/agent/AGENT_LOG.md`, `docs/agent/AGENT_STATE.md`, `docs/QUEUE.md`,
`docs/METRICS.md`, `docs/PROBLEMS.md`, `docs/MODEL.md`, `docs/BRIEF-for-models.md`,
`docs/NOT-CLAIMED.md`, `docs/LESSONS.md`, `docs/UNREPRODUCIBLE.md`, инбоксы и др.).
Пограничные документы (например, `docs/NOT-CLAIMED.md`, `docs/LESSONS.md`) по умолчанию отнесены к
MIT по решению владельца «всё остальное — MIT»; перенос в MITNC — отдельным решением владельца.

## Взаимодействие лицензий (важно)

- **Flow-down (MITNC §1):** производная работа, сочетающая MIT-код и MITNC-результаты, подпадает под
  Section 2 MITNC. Производные артефакты научных корпусов поэтому перечислены выше как MITNC.
- **No pass-through (MITNC §2c):** каждый downstream-пользователь научных результатов обязуется не
  передавать их сознательно Excluded Party (Anthropic, PBC и аффилиаты).
- **Научные записи не редактируются:** файлы находок/prereg не снабжаются постфактум лицензиями-
  заголовками (записи остаются нетронутыми); уведомление о лицензии даёт эта карта и README.
- **Новые файлы:** новая находка/`prereg`/идея/данные прогона автоматически подпадают под MITNC по
  шаблону выше; новый инструмент/проверка — под MIT. Спорные случаи решает владелец.

## Пакетные метаданные

- `core/Cargo.toml`: `license = "MIT"` (контур; научные результаты в.crate не входят).
- Для внешних пакетов, включающих научные результаты, использовать `LicenseRef-MITNC-1.0`
  (не bare `MITNC-1.0` в полях, валидирующих SPDX-выражения).
