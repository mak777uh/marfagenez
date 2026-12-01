# MARFAGENEZ — ОТЧЁТ «DEEP-RESEARCH»: ПЛАН ВСЕХ ПУНКТОВ

**База:** `origin/master 8d46ed7a` (2026-12-01).
**Источник:** `deep-research-report (2).md` — 3 раздела: архитектура, новые инструменты, дорожная карта.

## 1. Что уже есть в репозитории (перепроверено)

| компонент | факт |
|---|---|
| Rust + Cargo | ядро `core/`, zero-dep |
| Lean 4 + Mathlib | `laws/lean-toolchain v4.36.0-rc2`, 413 теорем |
| Verus | `VERUS_VERSION 0.2026.11.22.1ce6a59` в gate.yml |
| Python | 3.14.4 локально, 3.12 в CI; `TAB``
| Node | `TAB``
| GCC | `TAB``
| JSON/Markdown | `TAB``
| Оркестрация | `run.sh` 13 секций + preflight/recall/models/verify/frontier |
| Литература | `tools/litsearch.py`, `epmc.py`, `semantic_search.py`, `doi_cache_update.py` |
| Векторный поиск | `kg/embeddings.bin` 384 dim |

## 2. Трассировка всех пунктов отчёта

### 2.1. Раздел «Существующая архитектура»

| пункт | вердикт |
|---|---|
| Rust/Cargo ядро | ✅ есть |
| Lean 4 + Mathlib | ✅ есть |
| Verus + Z3 | ✅ есть |
| Python SymPy/NumPy/SciPy | ✅ есть |
| Node.js | ✅ есть |
| GCC/clang FFI | ✅ есть |
| JSON/Markdown | ✅ есть |
| WSL/Rust 1.85/Lean 4.36/Verus/Z3 | ✅ пины есть, но разбросаны → B-25 |
| роли агентов = компоненты | ✅ `TAB``
| AGENTS.md шесть правил | ✅ есть |

### 2.2. Раздел «Новые инструменты»

| инструмент | вердикт |
|---|---|
| LangChain DeepAgents | ❌ отклонён: LLM-вызовы, ломает INV-13 |
| OpenAI/Claude Agents SDK | ❌ отклонён: то же |
| Pydantic AI | ❌ отклонён: то же |
| CrewAI | ❌ отклонён: дублирует LangChain |
| Airflow/Dagster/Prefect | ❌ отклонён: `run.sh` уже DAG |
| Semantic Scholar/ArXiv/Crossref | ✅ уже есть: `litsearch.py` |
| Pinecone/Weaviate/pgvector | ❌ отклонён: эмбеддинги локально |
| Docker/Nix/Codespaces | ❌ отклонён: WSL-специфика |
| Jupyter/Grafana/Prometheus/n8n | ❌ отклонён: не вычислительный конвейер |
| proptest/criterion в Cargo.toml | ❌ отклонён: zero-dep |
| cargo-audit/cargo-deny | ❌ отклонён: зависимостей нет |
| LeanDojo/semgrep | ❌ отклонён: тяжелее аналогов |

### 2.3. Раздел «Дорожная карта»

| шаг | вердикт |
|---|---|
| Шаг 1: DAG + Docker + Semantic Scholar | ◐ DAG уже есть, Docker отклонён, поиск уже есть |
| Шаг 2: LLM-агент (LangChain/Pydantic) | ❌ отклонён |
| Шаг 3: многоагентная система | ❌ отклонён |
| Шаг 4: векторная память | ◐ эмбеддинги уже есть |

## 3. Что реально стоит сделать

| # | действие | патч |
|---|---|---|
| 1 | манифест окружения | B-26 |
| 2 | чек свежести + zero-dep | B-27 |
| 3 | реестр отклонённых | B-28 |

## 4. Честно

Отчёт на 90% — «уже есть» или «не применимо». Реальный дефицит — воспроизводимость среды, закрыт B-26/B-27.
Внешние числа не проверялись. `run.sh all` не гонялся.
