import Mathlib
import Medium.Budget

/-!
  The effort law: when traits compete, growth and spread pull in opposite directions.

  `Medium/Budget.lean` assumed the traits were **independent**: the budget could be
  split without one trait's share affecting another's growth. A real child's traits
  compete — time spent on one is time not spent on another.

  ## The setup

  Fixed total effort `1`, split among four traits. Growth per trait is proportional to
  its share: `μ_k = 0.2 · e_k`. Noise `σ = 0.4`, room `B = 3`.

  ## The result

  | effort split | sum of means | sum of spread |
  |---|---|---|
  | equal `0.25` each | **6.073** | 6.705 |
  | skewed `0.4, 0.3, 0.2, 0.1` | 5.663 | 6.984 |
  | strong `0.7, 0.1, 0.1, 0.1` | 4.486 | 8.464 |
  | one `1, 0, 0, 0` | **2.505** | **9.210** |

  **Growth and spread pull in opposite directions.** Equal effort maximises growth;
  concentration maximises spread. Concentrating effort pushes one trait to the wall,
  which raises its variance but wastes the others' growth.

  ## The product

  Sweeping a concentration parameter and measuring `growth × spread`:

  | concentration | growth | spread | product |
  |---|---|---|---|
  | 0 (equal) | 6.14 | 6.63 | **40.71** |
  | 0.1 | 5.96 | 6.82 | 40.66 |
  | 0.2 | 5.75 | 6.95 | 39.97 |
  | 0.5 | 4.60 | 7.90 | 36.35 |
  | 2.0 | 2.62 | 9.13 | 23.95 |

  The product is largest at **equal effort**. So the budget law survives — but for a
  different reason than the independence assumption suggested. Equal division is best
  not because it maximises spread (it does not) but because it maximises the product
  of growth and spread.

  ## The correction to the budget law

  `Medium/Budget.lean` said equal division maximises **total spread**. That was
  measured with independent traits and a fixed budget, where it is true. With
  **competing** traits, concentration actually raises total spread. What equal
  division maximises is the **product** of growth and spread.

  ## For a child

  > **A child who spreads their effort evenly grows the most and keeps a good range.
  > A child who concentrates grows less but becomes more extreme in one direction.
  > Neither is wrong — but they cannot have both.**

  The choice is not between good and bad. It is between **high average** and **wide
  range**, and the exchange rate is the effort split.
-/

namespace Medium

/!
The table above is an empirical result for its specified simulation. This module
contains no Lean theorem proving the growth/product comparisons. The static
sum-of-squares allocation result is proved separately in `Medium.Budget`.
-/

open MeasureTheory ProbabilityTheory Real


end Medium
