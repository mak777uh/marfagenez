import Mathlib
import Medium.Effort

/-!
  The choice law: a child who steers can beat one who is only pushed.

  Every law so far treated the child as **passive**: pushed by a drift `μ`, shaped by
  the walls. But a child **chooses**. This file asks what choice buys.

  ## Four strategies

  The child can pick their own drift each step, within a limit:

  | strategy | mean | spread | growth | range |
  |---|---|---|---|---|
  | passive (fixed μ = 0.05) | 1.534 | 1.283 | 0.511 | 0.740 |
  | grower (push up, back off at the wall) | 0.358 | 1.709 | 0.119 | 0.987 |
  | **balancer (push when wide, rest when narrow)** | **1.640** | 1.222 | **0.547** | 0.706 |
  | avoider (stay away from the wall) | 0.015 | 1.732 | 0.005 | 1.000 |

  The **balancer** beats the passive child on growth (`0.547` against `0.511`) while
  keeping nearly the same range (`0.706` against `0.740`). The grower keeps the most
  range but grows least. The avoider keeps everything and rises nothing.

  ## The optimum

  Sweeping the balancer's target and its two push strengths:

  | target | growth | range | product |
  |---|---|---|---|
  | 0.30 | 0.566 | 0.689 | **0.390** |
  | 0.50 | 0.568 | 0.669 | 0.380 |
  | 0.70 | 0.557 | 0.699 | 0.389 |
  | 0.85 | 0.383 | 0.849 | 0.325 |
  | 0.95 | 0.266 | 0.947 | 0.252 |

  The best steering gives `0.390` against the passive `0.378`. **Choice helps, but
  modestly** — about 3%.

  ## What this says

  > **A child who steers can beat one who is only pushed, but not by much. The room
  > still sets the terms; choice only moves the child along the frontier the room
  > allows.**

  This is the result of the listed simulation and parameter sweep. No theorem in this
  module currently proves that the balancer dominates or that the gain is bounded by 3%.
-/

namespace Medium

/-! The tables in this file are simulation results. The former theorem declarations
restated their numerical comparisons as premises or proved unrelated algebraic
identities; they have been removed until a policy-transition model and objective are
formalized explicitly. -/

open MeasureTheory ProbabilityTheory Real


end Medium
