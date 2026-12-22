# ADR-0001 — Windows 11 x64 as the only current platform

**Статус:** принято владельцем, 2026-12-23  
**Решение:** новая Marfagenez system is Windows-native only. No WSL/WSL2, Linux VM or Linux containers, no Docker Desktop Linux backend, no second OS target, no bash/POSIX runtime and no cross-platform CI matrix. Future migration is a separate project decision.

## Выбранный стек

- Windows 11 x64 — единственная целевая среда исполнения.
- PowerShell 7.x — системный entrypoint и orchestration CLI (`run.ps1`).
- C# / .NET 10 LTS — управляющее ядро, task lifecycle, permissions, process orchestration and durable recovery. As of 2026-12-23, .NET 10 is active LTS through 2028-11-14; .NET 11 is the shorter STS line. We choose LTS to reduce routine upgrade pressure. Source: https://dotnet.microsoft.com/en-us/platform/support/policy
- CPython 3.14 x64 — scientific computation, simulations, statistics and data tools; isolated virtual environment and lockfile. Windows uses an explicit Python distribution/Install Manager rather than assuming a system Python. Source: https://docs.python.org/3.14/using/windows.html
- GPU acceleration is an optional per-task environment profile, not part of the base kernel. PyTorch currently documents Windows support for Python 3.10–3.14; CUDA/torch/CuPy versions must be selected and smoke-tested against the workload and installed NVIDIA driver. Do not install the full CUDA Toolkit unless native compilation requires it. Source: https://pytorch.org/get-started/locally/
- Lean 4 + mathlib — formal mathematics. Windows 11 x64 is a Tier 1 platform built and tested by Lean CI. Source: https://lean-lang.org/doc/reference/latest/platforms/
- SQLite + content-addressed file store — local durable state and artifacts. One writer boundary; concurrent readers. WAL is restricted to same-host processes and must not sit on a network filesystem. Source: https://www.sqlite.org/wal.html
- Windows Job Objects — process-tree lifecycle, termination and resource limits; not a substitute for identity/ACL security. Source: https://learn.microsoft.com/windows/win32/procthread/job-objects

## Consequences

1. Remove OS portability from acceptance criteria and delete any need for POSIX compatibility layers.
2. Use Windows-native paths, ACLs, process control and local NTFS tests directly.
3. New CI has Windows runners only. The first workflow verifies the archive and platform contract; toolchain compile/tests join CI when the P1.5 solution exists.
4. Runtime DB/CAS are outside Git and outside network/cloud-synced folders. The actual path is verified on the user's machine.
5. Keep the base scientific environment small; install GPU wheels only for tasks that need them and record GPU model, driver, runtime, package versions and peak VRAM.
6. Test SQLite WAL, locking, process cancellation, process-tree cleanup, atomic publication and crash recovery on the actual NTFS target.
7. Do not disable Defender globally or apply broad exclusions to improve benchmark numbers.
8. Do not claim that Windows CI has verified the user's local Windows 11 environment.

## Deferred

No Rust-first kernel, no distributed runtime, no graph/vector database, no second OS, no UI and no AppContainer/Windows Sandbox commitment until a measured need and target-edition availability check exist.