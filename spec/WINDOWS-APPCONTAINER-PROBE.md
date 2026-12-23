# Windows AppContainer suspended-launch probe

**Status: experimental H4-P probe only. Not an approved sandbox and not wired into ACP.**

## Purpose

Prove a narrow Windows launch sequence on the Windows CI runner:
1. Create a unique disposable AppContainer profile with no requested capabilities.
2. Create a Job Object with kill-on-last-handle-close.
3. Attach both AppContainer security capabilities and the Job Object list through STARTUPINFOEX process attributes.
4. Launch a copy of the probe apphost from a disposable workspace with CREATE_SUSPENDED.
5. Before resuming, inspect the child token and verify AppContainer status, exact package SID, and expected Job Object membership.
6. Resume only after every check passes; the child must read and write its workspace and receive access-denied for read/write attempts against a protected sibling directory. Wait for successful exit, close handles, and delete the disposable profile.

The child receives a sorted minimal Unicode environment block with the AppContainer-local LOCALAPPDATA path (Packages/<profile>/AC), TEMP/TMP redirected to that profile's Temp directory, and only PATH/SystemRoot/WINDIR otherwise. This is required for Windows AppContainer process initialization; omitting LOCALAPPDATA can make CreateProcessW fail with ERROR_ENVVAR_NOT_FOUND (203). No inherited handles, broker endpoint or network capability grant is provided.

The ACL test creates a unique disposable root under the current user's temporary directory. The package SID receives traversal/read access to the root and modify access only to the workspace child. A protected sibling is assigned an explicit DACL containing the current user, SYSTEM and Administrators but no AppContainer package SID. The child apphost and its build outputs are copied into the package-readable workspace so executable loading is not accidentally dependent on the repository checkout ACL. The hostile test child must read a marker and create a file inside its workspace, then receive Win32 ERROR_ACCESS_DENIED (5) for both reading a protected sibling file and creating a file there. The parent independently checks the report and absence of the attempted outside write.

Microsoft references: [Launch an AppContainer](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer) and [CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw).

## Non-goals

This probe does not implement LPAC, restricted tokens, general filesystem/registry/network/credential/UI isolation, broker IPC, process mitigations, or a complete adversarial escape suite. The workspace ACL test is a narrow positive/negative access check, not proof against reparse points, hard links, alternate data streams, rename races or arbitrary path traversal. It does not replace ACP and does not authorize real harness execution. A successful result is evidence only for the tested Windows build and fixed child, not H4-A approval.

## Fail-closed behavior

The primary thread is not resumed unless the observed token is an AppContainer token with the exact requested profile SID and the child is already in the expected Job Object. Any failure terminates the suspended process or closes the kill-on-close job and fails the probe. The profile name is unique per run and cleanup is attempted after process termination.

## Validation

Run from Windows PowerShell 7 with .NET 10:

    pwsh ./scripts/verify-windows-isolation-probe.ps1

The repository run.ps1 verify command invokes this as a Windows-only required check. A GitHub Actions result does not imply local Windows 11 validation.


## Per-run application profile paths (2026-12-24)

The ACP AppContainer context now creates dedicated package-owned directories for roaming APPDATA and USERPROFILE in addition to LOCALAPPDATA and TEMP. The native process launcher supplies APPDATA, LOCALAPPDATA, USERPROFILE, TEMP and TMP from this per-run context; callers cannot override these protected paths through EnvironmentOverrides. The roaming data directory is below the package-local AC root, and the synthetic user profile is below the per-run workspace. Both receive explicit package-SID modify ACLs; neither points at the runner user's real profile.

This was required by the real Goose ACP probe: Goose's Windows session/log storage defaults to APPDATA and otherwise attempted to create data under the runner user's AppData tree, correctly receiving ACCESS_DENIED from the AppContainer boundary. Harness-specific GOOSE_PATH_ROOT is additionally pinned to a subdirectory inside the workspace. This keeps both generic profile locations and Goose's own data root within disposable run-owned storage.

Acceptance evidence is limited to the explicit path containment assertions and the exact native harness probe. It does not prove that every Windows known-folder API or every third-party application honors these environment variables; a harness that bypasses them and accesses a user-profile known folder must fail closed under the OS ACL boundary.
