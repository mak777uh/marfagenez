# Next Cycle 3 — System/Main

**Goal:** Separate external lab handoffs from internal warnings

**Action/result:** Modified SystemBrief health: unacked_messages counts internal cabinets, external_handoff_messages counts cab-lab unacked handoffs separately; 4 lab handoffs remain visible; health became ok after internal ack.

**Review / tuning:** Avoids treating external lab dependency as internal defect; lab not impersonated.

