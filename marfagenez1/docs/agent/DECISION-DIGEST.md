# DECISION DIGEST — что ждёт решения main

сгенерировано: `2026-12-01T10:42:06Z` · `python3 tools/decision_digest.py`

> T-P0-7: consent agenda и отчёт unacked. Генерируется, не редактировать руками.

## Proposals published — ОДОБРЕНЫ, ждут не решения, а исполнителя

> `published` — терминальный статус (v2_ops.review_proposal): решение уже принято.
> Такие proposals превращаются в задачи через publish_task; если задача не создана —> это работа main, если создана и не берётся — работа исполнителя.

| proposal | ждёт, ч |
|---|---|
| `PROP-DEVIN-S7-INGEST-1` | 116 |
| `PROP-EXPER-DQ4-20261126-2319` | 109 |
| `PROP-EXPER-DQ5-20261126-2319` | 109 |
| `PROP-EXPER-DQ6-20261126-2319` | 109 |
| `PROP-EXPER-HSPACE-20261126-2319` | 109 |
| `PROP-EXPER-DQ4-UNBLOCK-20261127-01` | 109 |
| `PROP-EXPER-DQ5-DRIVER-FIX-20261127-01` | 108 |
| `PROP-EXPER-DQ6-DRIVER-FIX-20261127-01` | 108 |
| `PROP-KNOW-S7-BACKLOG-20261127-01` | 106 |
| `PROP-EXPER-DQ5-CLOSEOUT-20261127-02` | 104 |
| `PROP-EXPER-DQ6-CONTROLS-V3-20261127-02` | 104 |
| `PROP-EXPER-F032-COMPARTMENT-20261129-01` | 47 |
| `PROP-EXPER-4108-V2-STATIONARY-20261129-01` | 46 |
| `PROP-EXPER-4108-KG-CELLS-20261129-01` | 45 |

## Обязательные сообщения без ack (ACK-SLA 24 ч)

| сообщение | от | кому | ждёт, ч | блокирует claim | SLA |
|---|---|---|---|---|---|
| `MSG-MAIN-CODER-CUTOVER-20261201-01` | main | coder | 6 | нет | ok |
| `MSG-MAIN-CODER-OPS-20261201-01` | main | coder | 6 | нет | ok |
| `MSG-MAIN-CODER-WELCOME-20261201-01` | main | coder | 6 | нет | ok |
| `MSG-MAIN-WORKER-WELCOME-20261201-01` | main | coder | 4 | нет | ok |
| `MSG-MAIN-WORKER-START-20261201-02` | main | coder | 4 | нет | ok |
| `MSG-MAIN-CODER-TASK1-20261201-03` | main | coder | 3 | нет | ok |
| `MSG-MAIN-CODER-TASK2-20261201-04` | main | coder | 2 | нет | ok |
| `MSG-EXPER-S3-A13-PROBE-LEASE-20261201-01` | exper | main | 2 | нет | ok |
| `MSG-MAIN-OBLIG-CODER-20261201-05` | main | coder | 0 | нет | ok |

## Последние решения (10)

- `DEC-d6e6ad9f17194197` — 2026-11-30T04:08
- `DEC-f18f65e680d34008` — 2026-11-30T04:08
- `DEC-4c26414067c64e83` — 2026-11-30T02:41
- `DEC-5793a6ef5cf647eb` — 2026-11-30T02:41
- `DEC-89867c639bc74688` — 2026-11-30T02:41
- `DEC-fbe3419e96a142a8` — 2026-11-29T16:54
- `DEC-f59e22a5605d4547` — 2026-11-29T16:02
- `DEC-34caa37d143443e9` — 2026-11-29T13:04
- `DEC-40b513bc3cc045a9` — 2026-11-29T13:04
- `DEC-cf5a6a7fa9294968` — 2026-11-29T10:51
