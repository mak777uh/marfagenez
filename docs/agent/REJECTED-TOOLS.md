# ЧТО НЕ БРАТЬ — реестр отклонённых инструментов

Отчёт «deep-research» предлагает много LLM-оркестраторов и облачных сервисов.
Ниже — что отклонено и почему. Решение фиксируется, чтобы не переобсуждать.

| инструмент | причина отказа |
|---|---|
| LangChain / DeepAgents / CrewAI / OpenAI Agents SDK / Pydantic AI | требуют LLM-вызовы и API-ключи; ломают `INV-13` (прогоны только по приказу) и детерминизм гейта |
| Airflow / Dagster / Prefect | `run.sh` уже даёт DAG-планировщик с зависимостями; внешний сервер = лишний сервис и лишний сбой |
| Pinecone / Weaviate / pgvector | эмбеддинги уже есть локально (`kg/embeddings.bin`, 384 dim); облако = расходы и приватность |
| Docker / Nix | `run.sh` требует WSL; контейнер не убирает WSL-специфику (мосты, `/root`) |
| Jupyter / Grafana / Prometheus / n8n / Zapier | не вычислительный конвейер; `METRICS``` уже генерируется |
| proptest / criterion в `core/Cargo.toml` | ломает zero-dep ядро; PBT живёт в Python-плече |
| cargo-audit / cargo-deny | зависимостей нет, аудировать нечего |
| LeanDojo / semgrep | тяжелее аналогов при той же пользе |

## Что берём вместо

| потребность | решение |
|---|---|
| воспроизводимость среды | `tools/toolchain_manifest.py` + `checks/toolchain_fresh.py` |
| property-based | `hypothesis` в `checks/` (Python-плечо), не в ядре |
| поиск литературы | уже есть: `tools/litsearch.py`, `epmc.py`, `semantic_search.py` |
| векторный поиск | уже есть: `kg/embeddings.bin` |
| оркестрация | `run.sh` DAG + `pipelines/` |
