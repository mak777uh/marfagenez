# Receipt design identity-boundary correction — 2026-12-22

- `d8676df151e2c54f5e2c9b81d0911392a52856b5` — clarify that receipt `agent_id` is compared with the agent identifier recorded in the trusted Control Plane submission and immutable task. This binds the artifact to Control Plane state but does not cryptographically authenticate the process that produced it.

No permission, task version, scientific status, or validation gate was changed.
