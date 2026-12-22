# Baseline

Статус: не снят. Значения целевой Windows 11 машины нельзя считать измеренными по факту наличия этого файла.

P0 должен зафиксировать harness inventory: product/version/build, binary hash, adapter/transport version, profile/config/plugin/skill digests, session persistence/resume/cancel, event coverage, permission mode, sandbox tier, credential location (без значений секретов) and child-process behavior. Harness installation alone does not count as validation.

P0 должен зафиксировать: Windows edition/build, x64, PowerShell version, .NET SDK/runtime, CPython version, Lean/Mathlib toolchain, SQLite provider/version/compile options, NTFS volume identity/free space, locale, path-length settings, CPU/RAM/VRAM, idle and loaded process counts.

Отдельные workload: один task, 1 000 tasks, 10 workers, 100 000 audit events, repeated crash/restart, deterministic replay, local CAS write/read, backup/restore. Измерять wall-time, p50/p95, CPU, peak RAM/VRAM, disk growth и recovery time.

GPU baseline: модель устройства, версия NVIDIA driver, CUDA runtime, доступная VRAM, краткий smoke-test только для профиля, который реально нужен. Не делать CUDA/PyTorch обязательным условием запуска ядра; на RTX 3070 Laptop с 8 GB VRAM scheduler должен считать VRAM ограниченным общим ресурсом.

Пока нет результата с реальной Windows 11 машины и воспроизводимого GitHub Actions run, environment acceptance остаётся UNKNOWN.