# Native harness conformance probes

**Status:** pinned Goose 1.44.0 ACP `initialize` smoke passed on exact-head Windows CI run `51472395094` for head `3e2cc145c071330b0f4ead998c6d3759803ab106` (merged PR #100). Native `session/new` remains unverified and is explicitly not claimed.

## Goose ACP smoke pin

- Product: Goose native CLI ACP server.
- Release: v1.44.0.
- License recorded by the ACP registry entry: Apache-2.0.
- Windows x64 archive: https://github.com/block/goose/releases/download/v1.44.0/goose-x86_64-pc-windows-msvc.zip
- SHA-256 pin: `50ed0ee034355036b94718b65aad5b7a2ec4fd6d80f6ae4fc7f26e623aa5b193`.
- Pin provenance: Windows x86_64 Goose distribution record in the ACP registry snapshot surfaced in the 2026-12-24 harness review. CI independently checks the downloaded bytes against this committed digest before extraction.

The pin is intentionally frozen rather than following latest. A version upgrade requires a reviewed pin update and a fresh exact-head Windows run.

## What the probe proves

`scripts/verify-native-goose-acp.ps1` downloads the pinned archive into a temporary directory, verifies SHA-256, extracts it without installing system-wide, and invokes the ACP test executable.

The test copies the application directory into a fresh per-run AppContainer workspace, launches `goose.exe acp` through the first-party `AcpProcessSession`, and requires ACP protocol version 1 negotiation plus a non-empty native agent name and version. It intentionally stops after `initialize`; it does not claim `session/new` support. The adapter supplies a zero-declared-capability AppContainer token and a filtered child environment. APPDATA, LOCALAPPDATA and USERPROFILE are mapped to per-run AppContainer-owned directories; Goose receives GOOSE_PATH_ROOT pointing to a dedicated directory inside the AppContainer workspace, and telemetry is disabled. No provider is configured, no credentials are supplied, no model prompt is sent, and no network capability is granted. This probe therefore does not depend on model inference or network access and cannot fall back to the runner user's AppData profile.

This is a real executable interoperability check for the ACP initialize handshake, not a mock-agent protocol test.

## What the probe does not prove

- Native `session/new` is not yet accepted: attempts without a reachable deterministic model/provider fixture timed out or returned an internal error. This remains an open harness-compatibility task, not a pass.
- No model/provider authentication or inference is exercised.
- No prompt/tool execution, native subagent behavior, event completeness, cancellation, resume or recovery is exercised.
- No Broker IPC, task actor binding, checkpoint routing, artifact publication or outbox integration is exercised.
- A zero-capability AppContainer smoke does not prove complete H4 isolation, including all filesystem, registry, credential, network, process, plugin and IPC attack surfaces.
- The exact pinned version passing does not certify later Goose versions or other harnesses.
- This probe does not approve unattended or untrusted execution.

## Next conformance stages

1. Resolve native `session/new` with a deterministic no-secret provider fixture that does not require unrestricted network access; until then the real-binary smoke covers initialize only.
2. Add native prompt/event/cancellation tests only after a no-secret deterministic provider fixture is available.
3. Verify session resume/load semantics and supervisor crash behavior.
4. Connect broker-issued task/agent/session authority through a trusted host API; never accept actor identity from ACP JSON.
5. Run adversarial H4 tests independently of harness protocol conformance.
6. Evaluate a second native harness against the same frozen conformance suite.

