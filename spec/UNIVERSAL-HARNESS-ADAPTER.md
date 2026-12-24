# UNIVERSAL HARNESS ADAPTER — контракт v0

**Статус:** спецификация универсального подключения; не привязана к имени harness. Основа: DEC-0010, DEC-0009, аудиты 004/005.

## 1. Идея

Ядро Marfagenez не знает «Codex», «Goose», «DSH» или «OpenCode». Оно знает **harness profile** и общий внешний контракт. Профиль — данные/конфигурация; адаптер — небольшой мост (MCP/CLI/ACP/API/desktop) к этому контракту. Замена harness не требует изменения ядра.

## 2. HarnessProfile

```json
{
  "id": "h-...",
  "name": "human-readable name",
  "transports": ["mcp_stdio", "cli", "acp", "api", "desktop"],
  "status": "candidate | installed_unverified | installed_provider_blocked | verified | failed",
  "version": "pinned version or null",
  "notes": "capabilities/limitations/auth state",
  "workspace": "local workspace path or remote",
  "model": "optional model identifier",
  "capabilities": {
    "session_create": true,
    "session_resume": false,
    "session_fork": false,
    "cancel": true,
    "mcp_attach": true,
    "artifacts": true
  }
}
```

В Workbench v0 хранится `harness_profile(id,name,transports_json,status,version,notes,created_at,updated_at)`; `capabilities` можно добавить в notes/JSON позже.

## 3. Обязательный внешний контракт

Любой harness (через адаптер) должен уметь:

1. получить `mzf bootstrap --cabinet <id>` — роль, workspace, главная цель, очередь, work items, inbox;
2. claim-ить назначенный WorkItem (`work claim`) и heartbeat;
3. читать/отправлять сообщения (`msg inbox/send/ack`);
4. читать/записывать артефакты (`artifact put/get`), evidence, checkpoint;
5. завершить/провалить/отменить WorkItem;
6. восстановиться после перезапуска: тот же cabinet_id/workspace, состояние из SQLite/CAS, без истории чата.

Не требуется, чтобы harness сам умел всё это нативно: адаптер может вызывать CLI/MCP от его имени. Не требуется собственный agent loop.

## 4. Транспорты

- **MCP stdio** — предпочтительный локальный; один процесс на клиента, состояние в общей SQLite/CAS.
- **CLI** — универсальный fallback: harness может выполнять `mzf` команды.
- **ACP** — опционально для lifecycle (create/resume/cancel); не заменяет Workbench state.
- **API/desktop** — для облачных/desktop harnesses (Devin и др.); adapter-specific.
- **Streamable HTTP** — позже при измеренной потребности; localhost + Origin check.

## 5. Конформанс (чек-лист)

Перед статусом `verified`:

- [ ] `adapter add` профиль; статус/версия/транспорт/notes заполнены.
- [ ] bootstrap видит project_goal + goals + role + workspace.
- [ ] claim WorkItem ровно один раз; вторая попытка/другой кабинет отклоняется.
- [ ] send/inbox/ack; дубликат idempotency не создаёт второе сообщение.
- [ ] artifact put/get: SHA-256 round-trip.
- [ ] checkpoint + event chain.
- [ ] done/fail; lease/heartbeat.
- [ ] restart/reopen: bootstrap восстанавливает состояние без истории чата.
- [ ] большие/маленькие эксперименты: resource choice, optimization attempt, run manifest.

## 6. Текущее наблюдение окружения (2026-12-24)

- **DeepSeek Harness**: установлен (app version 44.11.5); Main работает в нём; Workbench CLI вызывается из DSH. Это первая реальная проверка harness→CLI→Workbench, но формальный конформанс-протокол ACP/MCP не прогонялся.
- **Kilo Desktop/CLI**: установлен; bundled `kilo.exe` 7.8.40, `kilo models` перечисляет модели, `kilo run` возвращает `403 Forbidden` от провайдера (аутентификация/доступ не подтверждены). Статус `installed_provider_blocked`; реальный прогон не подтверждён.
- **Devin Desktop**: установлен; CLI/API не проверены. Статус `installed_unverified`.
- **OpenCode**: в PATH/Start Menu CLI не найден; найден только `opencode-browser-engine.exe`. Модели по подписке владельца могут быть доступны через отдельный API/интерфейс; статус `candidate_unverified`.
- **Codex**: установлен, но по решению владельца (DEC-0009) не используется в текущем контуре.

## 7. Правило

Не называть harness в коде ядра; не считать документацию/наличие бинарника доказательством conformance. `verified` ставится только после реального прогона чек-листа на pinned версии. `installed_provider_blocked` — честный статус, а не провал архитектуры.
