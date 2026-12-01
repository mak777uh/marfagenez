# ISSUE для mcdoll/DynamicalSystems — готовый текст

Состояние репозитория на 01.12: **0 открытых Issue, 6 открытых PR.** Площадка почти пустая — внимание обеспечено.

Опубликовать может **только владелец** (`mak777uh`): у main нет доступа к GitHub от этого имени.
URL для создания: https://github.com/mcdoll/DynamicalSystems/issues/new

---

## Заголовок

```
Asymptotic approach to the collapse boundary: does it belong here?
```

## Тело

```markdown
Hi Moritz,

I've been formalising a small dynamical-systems argument and your library was
the natural place to land — we already ported `Stability/Lyapunov.lean` and
`Stability/LaSalle.lean` (1673 lines, 8 files) into our project, and they
compile unmodified against Lean v4.36.0-rc2 + the Mathlib rev we pin. Only the
`public import` lines needed rewriting. Thank you for those — `exists_tendsto`
and `isInvariantOn` are doing exactly what we needed.

## What we have

A first-order capacity model

    C' = (C0 - C)/tau - gamma * d * C,      C* = C0 / (1 + tau * gamma * d)

with a floor `Cmin`. The collapse threshold is
`gamma* = (C0 - Cmin) / (tau * d * Cmin)`, i.e. the value of `gamma` for which
`C* = Cmin`.

The elementary fact `C' - C* = (C - C*) * (1 - 1/tau - gamma*d)` is what makes
this interesting: **at `gamma = gamma*` the multiplier is exactly 1**, so the
deviation is preserved and the solution approaches `Cmin` **asymptotically** —
there is no finite crossing time. Below the threshold the deviation contracts
geometrically; above it, it expands.

We checked this numerically as well (25 runs, 5/5 pre-registered gates): at
`gamma = 1.00` the trajectory sits within `1e-12` of `Cmin` at `t = 200 s` with
no crossing, `gamma = 0.99` stays alive, `gamma = 1.01` collapses with finite
crossing time; results are invariant under `dt ∈ {0.02, 0.01, 0.005, 0.0025}`.
That experiment is documented in our repo.

## The question

We can prove the algebraic facts (fixed point, contraction/expansion of the
deviation) from `capacity_step_error`, which we have in a local file. What we
are **not** sure about is the right way to state "no finite crossing" —
`isInvariantOn`-style lemmas give invariance of a set, not the absence of a
finite hitting time, and we would rather not invent a notion if your library
already has the right one.

So, two questions:

1. Is this in scope for `DynamicalSystems`? It's a concrete ODE line with a
   parameter threshold — closer to your `Stability/` material than to Mathlib's
   general analysis, but I'd rather ask than assume.
2. If it is: what is the idiomatic way to express *asymptotic* approach to a
   boundary without asserting non-existence of a hitting time? We would adapt
   our statement to your vocabulary rather than the other way around.

We are in no hurry and are not asking you to review anything yet — we would
like to know whether this is interesting and where it should live. If the
answer is "not our topic", that is genuinely useful to know too.

Context: the model comes from a project on self-maintaining systems and
mortality; everything is MIT-licensed and the Lean sources are public. Happy to
open a PR in whatever form suits you if you think it belongs.

Thanks,
<имя владельца>
```

---

## Почему именно так

| элемент | зачем |
|---|---|
| «we already ported your Lyapunov/LaSalle» | **доказательство, что мы не случайные** — мы реально используем их код |
| 1673 строки, компилируется unmodified | конкретика, а не обещания |
| **«не просим ревью»** | снимает нагрузку; отвечать легче |
| **«если "не наша тема" — тоже полезно»** | честный вопрос, не продажа |
| «we would adapt to your vocabulary» | мы подстраиваемся под них, не наоборот |
| вопрос про `isInvariantOn` vs отсутствие пересечения | **настоящая техническая неопределённость**, которую нашёл `port` |

## Что дальше

1. Опубликовать Issue.
2. Ответ записать в `docs/UPSTREAM-LOG.md`.
3. Если «интересно» — готовить PR по их конвенции.
4. Если «не наша тема» — искать `Physlib` (единицы/размерности) и репозитории про популяционную динамику на Lean.

**Не отправлять:** депозит, arXiv, Zenodo — только по явному «да» владельца.
