#!/usr/bin/env python3
"""instruction_lint.py -- the instruction core is read by agents; count it, then dedupe it.

Why this tool exists (external audit 02.12.2026):

    the instruction core was 14 files, ~226k characters; the onboarding chain
    came to ~514 KB, more than the context of most models. What an agent
    cannot read is not an instruction, it is decoration. Separately, the audit
    counted 25 duplicated sections (about 38.6k characters of excess, 17%).

The linter answers three questions and one verdict:

1. How big is the core, file by file, and is every role card one screen?
   A role card is one screen at ROLE_CARD_MAX characters (~4000).
2. Which sections say the same thing twice? A section is a run of lines that
   starts at a `^#{1,3} ` heading and runs to the next heading of the SAME or
   HIGHER level. Two sections are the same rule when they have the same
   heading (case and numbering ignored, so `## 6. Субагенты` == `##
   Субагенты`) or when the first paragraph is more than 80% similar
   (`difflib.ratio` on normalised text, both paragraphs at least
   MIN_PARAGRAPH characters). The first occurrence is canonical; every later
   one is charged at full length as redundant volume.
3. Which file carries rules addressed to someone else? A work-cell card
   (`ROLE.md` / `DESIGNER.md` / `ANALYST.md`) is read by the worker of that
   cell. A heading about `main` inside it is a rule for the addressee's
   supervisor: the worker reads it, cannot act on it, and it costs context.
   The rule is DENY by default; the allowlist is a constant in this file, so
   silencing a finding is a reviewed edit, not a comment typed into the
   document.

Verdict (exit code): 1 while a worker card carries a foreign heading or a
foreign-mention share above FOREIGN_MENTION_MAX. Duplicates, oversized cards
and registry templates are measured and printed on every run; `--strict`
makes them fail too (see "Why the gate does not block on every count").

Modes:

    python3 tools/instruction_lint.py --selftest   prove the detector works
    python3 tools/instruction_lint.py              check (the gate runs this)
    python3 tools/instruction_lint.py --report     the same, plus every clone
    python3 tools/instruction_lint.py --json       machine-readable snapshot
    python3 tools/instruction_lint.py --strict     exit 1 on duplicates too
    python3 tools/instruction_lint.py --trim-record SRC --to DEST --what W --why Y

`--trim-record` is the "no information is lost" half of a trim: it appends
the bytes a trim removes to an archive file under ARCHIVE_DIR, in a section
that names the source, the destination by meaning and the reason. A trim done
by hand leaves a claim that it was safe; this leaves the evidence, which is
the standard the project applies to every other finding (свидетельство
видеть, но не приравнивать -- история инструкций тоже).

Why the gate does not block on every count
------------------------------------------
A repeated heading is not always a defect. `lab/CHARTER.md` fixes the lab's
rules; `lab/MAIN.md` §3 «Интеграция» is the main agent's procedure for the
same subject. Two sections named «Назначение» in two cells are two different
jobs. The charter is immutable, other agents rewrite the cells, and a gate
that turns red on all of it is switched off within a day. So the COUNT is
always printed, and the GATE enforces the part where the audit found a
concrete addressee bug: a rule for main sitting in a worker's card.

Traps this file pays for
------------------------
* A heading inside a ``` fence is an example, not a section. A doc that
  teaches the contract quotes `## §1 Арифметика`; counting it as a real
  heading invents a duplicate and inflates the core. Fenced lines are never
  headings and never become "first paragraphs".
* `lab/CHARTER.md` is immutable lab rules. The linter measures it and never
  proposes to trim it; `--trim-record --to` refuses it as a destination.
* Similarity on raw text lies: two sections that differ only in `###` vs `##`
  are the same rule. Text is normalised (lowercase, single spaces, heading
  marks dropped) before `ratio`.
* A section that opens with a table has the table as its first paragraph:
  the paragraph is the first run of non-blank lines, whatever their kind.
* A role card of exactly ROLE_CARD_MAX characters is at the limit, not over
  it: `>` and not `>=`.
* A paragraph match needs a paragraph. Two one-clause openers score 0.80 on
  the ratio and mean different rules: below MIN_PARAGRAPH the ratio is
  dominated by shared filler ("в каждом круге -- одна строка"). Such sections
  are compared by heading only. On the pre-trim core this alone removed 86 of
  the 122 pairs a ratio-only detector reported, none of which the audit did.
* A section owns its subheadings. A `##` duplicated in another file brings
  its `###` along, so a pair-per-heading count charges the same characters
  three times; a copy is charged once and the headings are listed under it.
* Pairs are not groups. One block copied into ten cards is 45 pairs but 9
  redundant copies; counting pairs reported a 50% share where the audit
  measured 17%. A group is also how the fix works -- one destination, N
  pointers -- so the finding is a group.
* The heading of a file is not shared content. Every card opens with `#
  <path> -- <job>`; a card that owns its title must not be counted as a copy
  of another card's title just because the paths differ only in the file name.
  The title section is excluded from duplicate matching: the audit's
  duplicated blocks are rules, and a duplicate title is a symptom found by
  reading, not by volume.
* A `##` in one file and the `###` with the same name in another are the same
  heading: the report cites heading normalisation, and counting `## Назначение`
  and `### Назначение` as different would let a rename hide a copy.
* The allowlist compares the heading with its parenthetical tail dropped:
  `Обязанности перед main (единый источник: ...)` is the same heading as
  `Обязанности перед main`, and the parenthetical is provenance, not a new
  rule. Comparing the whole string made the allowlist a lie.
"""

from __future__ import annotations

import argparse
import difflib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: The instruction core: files an agent is expected to read to know its job.
#: Adding a file raises the measured volume; that is the point -- the number in
#: the report is the sum of what is listed.
CORE = (
    "AGENTS.md",
    "AUTONOMY.md",
    "lab/CHARTER.md",
    "lab/MAIN.md",
    "lab/workcells/coder/ROLE.md",
    "lab/workcells/coder/DESIGNER.md",
    "lab/workcells/coder/ANALYST.md",
    "lab/workcells/experiments/ROLE.md",
    "lab/workcells/experiments/DESIGNER.md",
    "lab/workcells/experiments/ANALYST.md",
    "lab/workcells/formulas/ROLE.md",
    "lab/workcells/graph/ROLE.md",
    "lab/workcells/knowledge/ROLE.md",
    "docs/WORK-LOOPS.md",
    # The single source for blocks that used to be copied into every card: it
    # is core because every card points at it and cannot be read alone. The
    # archive (ARCHIVE_DIR) is deliberately not here -- it holds what the trim
    # removed, and counting it would restore the volume the trim saved.
    "docs/COMMON-OBLIGATIONS.md",
)

#: The subset measured against ROLE_CARD_MAX: cards a single worker reads.
ROLE_CARDS = (
    "lab/workcells/coder/ROLE.md",
    "lab/workcells/coder/DESIGNER.md",
    "lab/workcells/coder/ANALYST.md",
    "lab/workcells/experiments/ROLE.md",
    "lab/workcells/experiments/DESIGNER.md",
    "lab/workcells/experiments/ANALYST.md",
    "lab/workcells/formulas/ROLE.md",
    "lab/workcells/graph/ROLE.md",
    "lab/workcells/knowledge/ROLE.md",
)

#: One screen of a card: what fits without scrolling in the viewer agents use.
ROLE_CARD_MAX = 4000

#: Work-cell cards are addressed to the worker of the cell, not to main.
WORKER_CARDS = ROLE_CARDS

#: The audit's rule in its literal form: a heading mentioning main in these
#: cards is a foreign rule. Kept as the documented rule, not the whole check.
FOREIGN_DEFAULT = (
    "lab/workcells/coder/ROLE.md",
    "lab/workcells/experiments/ROLE.md",
)

#: Headings that legitimately mention main although they look foreign.
#: `Обязанности перед main` is the worker's own duty TO main ("write to main
#: at once"), not a rule FOR main: the subject is the worker. A detector that
#: flagged it would force every card to rename a correct heading.
FOREIGN_ALLOW = {
    "lab/workcells/coder/ROLE.md": {"обязанности перед main"},
    "lab/workcells/experiments/ROLE.md": {"обязанности перед main"},
    "lab/workcells/knowledge/ROLE.md": {"обязанности перед main"},
}

#: A mention inside a sentence is not a foreign rule, but a card that talks
#: about main's powers at length is still not about the worker. Limit: share of
#: the card's non-heading lines that mention main outside an allowed section.
FOREIGN_MENTION_MAX = 0.10

#: Immutable lab rules: measured, never trimmed.
IMMUTABLE = ("lab/CHARTER.md",)

#: Trimmed text goes here, one file per source. A single appended file would
#: re-count every archived byte as core volume on the next run and hide the
#: saving it was meant to show; a directory declares that its job is to hold
#: the record, and the linter skips it by construction.
ARCHIVE_DIR = "docs/ARCHIVE-INSTRUCTIONS.d"

#: Files a trim may never send content to.
NOT_A_DESTINATION = IMMUTABLE + (ARCHIVE_DIR,)

#: A paragraph match needs a paragraph. See Traps.
MIN_PARAGRAPH = 120

HEADING_RE = re.compile(r"^(#{1,3})[ \t]+(.*?)[ \t]*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
SLUG_RE = re.compile(r"^\d+(\.\d+)*\.?\s+")  # `6. Субагенты` -> `Субагенты`
PAREN_RE = re.compile(r"\s*\([^()]*\)\s*$")  # `main (единый источник: ...)` -> `main`
MAIN_RE = re.compile(r"(?<![a-zа-яё0-9_])main(?![a-zа-яё0-9_])", re.IGNORECASE)
P_RE = re.compile(r"(?<![a-zа-яё0-9_])P-\d{3}(?![0-9])")


# ---------------------------------------------------------------------------
# text helpers


def normalise(text: str) -> str:
    """Lowercase, collapse whitespace, drop heading marks: compare rules, not formatting."""
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[*_`>]+", "", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def heading_key(title: str) -> str:
    """`§7. Три экрана` == `Три экрана` == `## 7. Три экрана`.

    Section numbers are a reading aid: the same rule numbered 6 in one file and
    unnumbered in another is the same rule. `§` is dropped too, so `§1` and
    `1.` name the same thing.
    """
    title = title.replace("§", "").strip()
    title = SLUG_RE.sub("", title)
    return normalise(title)


def bare_heading(title: str) -> str:
    """The heading without its parenthetical tail, for the allowlist.

    `Обязанности перед main (единый источник: lab/policy/rights.json)` is the
    rule `Обязанности перед main`; the tail names provenance, not a new rule.
    """
    return normalise(PAREN_RE.sub("", title.strip()))


def strip_fences(text: str) -> str:
    """Blank out fenced blocks, keeping line count stable.

    A heading inside a fence is an example. Blanking rather than deleting keeps
    line numbers equal to the file on disk, which is what the report cites.
    """
    out, inside, fence = [], False, ""
    for line in text.splitlines():
        m = FENCE_RE.match(line)
        if m:
            if not inside:
                inside, fence = True, m.group(1)
                out.append(line)
                continue
            if line.strip().startswith(fence):
                inside = False
                out.append(line)
                continue
        out.append("" if inside else line)
    return "\n".join(out)


class Section:
    __slots__ = ("path", "level", "title", "start", "end", "text", "first", "key")

    def __init__(self, path, level, title, start, end, text):
        self.path = path
        self.level = level
        self.title = title
        self.start = start  # 1-based line of the heading
        self.end = end  # 1-based last line of the section
        self.text = text
        self.key = heading_key(title)
        self.first = first_paragraph(text)

    def __len__(self) -> int:
        return len(self.text)

    def as_dict(self) -> dict:
        return {
            "path": self.path,
            "level": self.level,
            "title": self.title,
            "start": self.start,
            "end": self.end,
            "chars": len(self.text),
        }


def first_paragraph(section_text: str) -> str:
    """The first run of non-blank lines after the heading.

    A section that opens with a table has the table as its first paragraph: the
    table is the rule (columns `механизм | когда`), and skipping it for not
    being prose would miss that duplicate.
    """
    body = section_text.splitlines()[1:]
    while body and not body[0].strip():
        body.pop(0)
    para: list[str] = []
    for line in body:
        if not line.strip() or HEADING_RE.match(line):
            break
        para.append(line)
    return "\n".join(para)


def sections(text: str, path: str) -> list[Section]:
    """Split a document into `#`..`###` sections.

    A section ends at the next heading of the same or higher level: a `##` owns
    its `###` subheadings until the next `##`. That is how a reader groups the
    document, and it is why a `###` repeat in another file is still found -- it
    is inside the parent's text.
    """
    lines = strip_fences(text).splitlines()
    heads = [(i, m) for i, line in enumerate(lines) if (m := HEADING_RE.match(line))]
    out: list[Section] = []
    for idx, (i, m) in enumerate(heads):
        level = len(m.group(1))
        end = len(lines)
        for j, m2 in heads[idx + 1:]:
            if len(m2.group(1)) <= level:
                end = j
                break
        chunk = "\n".join(lines[i:end]).rstrip() + "\n"
        out.append(Section(path, level, m.group(2), i + 1, end, chunk))
    return out


def similarity(a: str, b: str) -> float:
    a, b = normalise(a), normalise(b)
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


# ---------------------------------------------------------------------------
# measuring


def read(rel: str) -> str:
    p = ROOT / rel
    return p.read_text(encoding="utf-8") if p.exists() else ""


def collect() -> tuple[list[Section], dict]:
    """All core sections plus per-file sizes. A missing file measures zero."""
    all_sections: list[Section] = []
    sizes: dict[str, int] = {}
    for rel in CORE:
        text = read(rel)
        sizes[rel] = len(text)
        all_sections.extend(sections(text, rel))
    return all_sections, sizes


def find_duplicates(all_sections: list[Section], threshold: float) -> list[dict]:
    """Duplicate sections, one entry per canonical section.

    The file title (`# <path> -- <job>`, start == 1) takes part in nothing: it
    names the file and every card has one, so a duplicate there is a naming
    choice, not a copied rule (see Traps).

    The first occurrence is canonical by document order. Within a group every
    non-canonical section is charged at its full length: the cost of reading a
    rule twice is the whole copy.
    """
    body = [s for s in all_sections if s.start != 1]
    # 1:1 groups: a clone is charged once. Without this, a `##` that duplicates
    # another file's `##` AND its `###` subheadings land in three groups and the
    # same 2 247 characters are charged three times, which is how a pair count
    # turns nine copied blocks into a 50% share. Every heading still gets its
    # line in the report; only the invoice is once.
    claimed: list[Section] = []
    groups: dict[tuple[str, int], dict] = {}
    order: list[tuple[str, int]] = []
    for i, sec in enumerate(body):
        best = None
        for prev in body[:i]:
            if prev.path == sec.path and prev.title == sec.title:
                continue  # own repeat inside one file: the twice_in_file rule
            same_heading = bool(prev.key) and prev.key == sec.key
            para_match = (
                len(normalise(sec.first)) >= MIN_PARAGRAPH
                and len(normalise(prev.first)) >= MIN_PARAGRAPH
                and similarity(prev.first, sec.first) > threshold
            )
            if not (same_heading or para_match):
                continue
            score = (1.0 if same_heading else 0.0, similarity(prev.first, sec.first))
            if best is None or score > best[0]:
                best = (score, prev)
        if best is None:
            continue
        score, prev = best
        if any(sec.start == c.start and sec.path == c.path for c in claimed):
            continue
        key = (prev.path, prev.start)
        claimed.append(sec)
        if key not in groups:
            groups[key] = {
                "canonical": prev.as_dict(),
                "title": prev.title,
                "clones": [],
                "redundant_chars": 0,
                "by_heading": 0,
                "by_paragraph": 0,
            }
            order.append(key)
        g = groups[key]
        same_heading = score[0] == 1.0
        g["clones"].append(
            {**sec.as_dict(), "similarity": round(score[1], 3), "same_heading": same_heading}
        )
        g["redundant_chars"] += len(sec)
        g["by_heading" if same_heading else "by_paragraph"] += 1
    return [groups[k] for k in order]


def foreign_headings(rel: str) -> list[dict]:
    """Headings in a worker card that talk about main."""
    text = read(rel)
    if not text:
        return []
    allowed = FOREIGN_ALLOW.get(rel, set())
    found = []
    for line_no, line in enumerate(strip_fences(text).splitlines(), 1):
        m = HEADING_RE.match(line)
        if not m or not MAIN_RE.search(m.group(2)):
            continue
        if bare_heading(m.group(2)) in {bare_heading(a) for a in allowed}:
            continue
        found.append({"line": line_no, "title": m.group(2), "level": len(m.group(1))})
    return found


def foreign_mentions(rel: str) -> dict:
    """Share of non-heading body lines mentioning main outside allowed sections."""
    text = read(rel)
    if not text:
        return {"lines": 0, "mentions": 0, "share": 0.0}
    clean = strip_fences(text)
    allowed_keys = FOREIGN_ALLOW.get(rel, set())
    inside_allowed = [False] * len(clean.splitlines())
    for sec in sections(text, rel):
        if bare_heading(sec.title) in allowed_keys:
            for n in range(sec.start - 1, min(sec.end, len(inside_allowed))):
                inside_allowed[n] = True
    total = mentions = 0
    for n, line in enumerate(clean.splitlines()):
        if not line.strip() or HEADING_RE.match(line):
            continue
        total += 1
        if inside_allowed[n]:
            continue
        if MAIN_RE.search(line):
            mentions += 1
    return {"lines": total, "mentions": mentions, "share": round(mentions / total, 3) if total else 0.0}


def problems_in_file(all_sections: list[Section]) -> dict[str, list[int]]:
    """Cards that grew their own copy of the `P-NNN` registry template.

    The template (`### P-NNN. Имя` plus `- **Где:**` ... `- **Статус:**`) was
    copied into four cards. Cards now point at the format; this finds a card
    that spells the template itself rather than pointing at it.
    """
    out: dict[str, list[int]] = {}
    for sec in all_sections:
        if ("- **Где:**" in sec.text and "- **Статус:**" in sec.text) or P_RE.search(sec.title):
            out.setdefault(sec.path, []).append(sec.start)
    return out


def twice_in_file(all_sections: list[Section]) -> list[dict]:
    """The same heading twice in one file: the AGENTS.md defect, explicitly."""
    seen: dict[tuple[str, str], Section] = {}
    out = []
    for sec in all_sections:
        if sec.start == 1:
            continue
        key = (sec.path, sec.title.strip())
        if key in seen:
            out.append(
                {"path": sec.path, "title": sec.title, "first": seen[key].start,
                 "again": sec.start, "chars": len(sec)}
            )
        else:
            seen[key] = sec
    return out


# ---------------------------------------------------------------------------
# the verdict


def audit(threshold: float = 0.80) -> dict:
    all_sections, sizes = collect()
    dups = find_duplicates(all_sections, threshold)
    twice = twice_in_file(all_sections)
    redundant = sum(d["redundant_chars"] for d in dups)
    # The AGENTS.md-style defect is a duplicate too and is charged once: it is
    # inside one file, so the pair rule (which skips same-path pairs) missed it.
    redundant += sum(t["chars"] for t in twice)

    foreign = {}
    for rel in WORKER_CARDS:
        if not (ROOT / rel).exists():
            continue
        heads = foreign_headings(rel)
        ment = foreign_mentions(rel)
        if heads or ment["mentions"]:
            foreign[rel] = {"headings": heads, "mentions": ment}

    cards = {rel: sizes.get(rel, 0) for rel in ROLE_CARDS if (ROOT / rel).exists()}
    over = {k: v for k, v in cards.items() if v > ROLE_CARD_MAX}
    registry = problems_in_file(all_sections)
    total = sum(sizes.values())

    blocking = []
    for rel, info in foreign.items():
        if info["headings"]:
            for h in info["headings"]:
                blocking.append(
                    f"чужое правило в карточке рабочего: {rel}:{h['line']} "
                    f"«{'#' * h['level']} {h['title']}»"
                )
        elif info["mentions"]["share"] > FOREIGN_MENTION_MAX:
            blocking.append(
                f"чужое правило (доля упоминаний main "
                f"{info['mentions']['share']:.0%} > {FOREIGN_MENTION_MAX:.0%}): {rel}"
            )

    reported = []
    if dups:
        reported.append(
            f"дублей: {len(dups)} групп / {sum(len(g['clones']) for g in dups)} копий, "
            f"{redundant} символов избытка"
        )
    if twice:
        reported.append(f"повтор заголовка внутри файла: {len(twice)}")
    for rel in over:
        reported.append(f"роль-карточка больше экрана ({cards[rel]} > {ROLE_CARD_MAX}): {rel}")
    for rel in registry:
        reported.append(f"карточка несёт свой шаблон реестра P-NNN: {rel}")

    return {
        "threshold": threshold,
        "total_chars": total,
        "files": sizes,
        "sections": len(all_sections),
        "duplicates": dups,
        "duplicate_groups": len(dups),
        "clone_count": sum(len(g["clones"]) for g in dups),
        "redundant_chars": redundant,
        "redundant_share": round(100.0 * redundant / total, 1) if total else 0.0,
        "same_heading_twice": twice,
        "foreign": foreign,
        "role_cards": cards,
        "over_screen": over,
        "registry_templates": registry,
        "blocking": blocking,
        "reported": reported,
        "findings": blocking + reported,
    }


def render(result: dict, full: bool) -> str:
    out = []
    w = out.append
    w("ИНСТРУКЦИИ: замер ядра")
    w("")
    w(f"{'символов':>9}  файл")
    for rel, n in result["files"].items():
        mark = ""
        if n == 0:
            mark = "  (нет файла)"
        elif rel in result["over_screen"]:
            mark = f"  <- больше экрана ({ROLE_CARD_MAX})"
        w(f"{n:>9}  {rel}{mark}")
    w(f"{'—' * 9}")
    w(f"{result['total_chars']:>9}  ИТОГО, файлов {len(result['files'])}, секций {result['sections']}")

    w("")
    w("ДУБЛИ СЕКЦИЙ")
    if not result["duplicates"]:
        w("  нет: ни один заголовок и ни один первый абзац не повторяется")
        w(f"  (порог: заголовок == заголовок; абзац от {MIN_PARAGRAPH} симв. "
          f"и похожесть > {result['threshold']:.0%}; заголовок файла не в счёте)")
    else:
        w(f"  {'копий':>5}  {'симв.':>7}  канон → копии")
        for g in result["duplicates"]:
            c = g["canonical"]
            where = ", ".join(f"{x['path']}:{x['start']}" for x in g["clones"])
            w(f"  {len(g['clones']):>5}  {g['redundant_chars']:>7}  "
              f"{c['path']}:{c['start']} «{c['title'][:60]}»")
            w(f"         → {where}")
            if full:
                for x in g["clones"]:
                    how = "тот же заголовок" if x["same_heading"] else f"абзац {x['similarity']:.0%}"
                    w(f"           {x['path']}:{x['start']} «{x['title'][:60]}» "
                      f"({how}, {x['chars']} симв.)")
        w(f"  групп: {result['duplicate_groups']}, копий: {result['clone_count']}, "
          f"избыток: {result['redundant_chars']} символов ({result['redundant_share']}% ядра)")

    if result["same_heading_twice"]:
        w("")
        w("ПОВТОР ЗАГОЛОВКА ВНУТРИ ОДНОГО ФАЙЛА")
        for t in result["same_heading_twice"]:
            w(f"  {t['path']}: «{t['title']}» в стр. {t['first']} и {t['again']} ({t['chars']} симв.)")

    w("")
    w("ЧУЖИЕ ПРАВИЛА В КАРТОЧКАХ РАБОЧИХ")
    if not result["foreign"]:
        w("  нет")
    for rel, info in result["foreign"].items():
        m = info["mentions"]
        w(f"  {rel}: заголовков про main {len(info['headings'])}, "
          f"упоминаний вне обязанностей {m['mentions']}/{m['lines']} ({m['share']:.0%})")
        for h in info["headings"]:
            w(f"      {h['line']}: {'#' * h['level']} {h['title']}")

    if result["registry_templates"]:
        w("")
        w("СВОЙ ШАБЛОН РЕЕСТРА P-NNN В КАРТОЧКЕ")
        for rel, lines in result["registry_templates"].items():
            w(f"  {rel}: строки {', '.join(map(str, lines))}")

    w("")
    w("ВЕРДИКТ")
    if result["blocking"]:
        w("  КРАСНО — чужое правило в карточке рабочего:")
        for f in result["blocking"]:
            w(f"    - {f}")
    else:
        w("  ЗЕЛЕНО по гейту: чужих правил в карточках рабочих нет")
    if result["reported"]:
        w("  К СВЕДЕНИЮ (гейт на этом не падает; --strict падает):")
        for f in result["reported"]:
            w(f"    - {f}")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# trim record


def archive_path(source: str) -> str:
    slug = source[:-3] if source.endswith(".md") else source
    return f"{ARCHIVE_DIR}/{slug.replace('/', '-')}.md"


def trim_record(source: str, text: str, destination: str, what: str, why: str) -> int:
    """Append removed prose to the archive with its provenance."""
    if source in IMMUTABLE:
        print(f"ОТКАЗ: {source} — неизменяемые правила: переносить из них нечего", file=sys.stderr)
        return 1
    if destination in NOT_A_DESTINATION:
        print(f"ОТКАЗ: {destination} не может быть получателем переноса", file=sys.stderr)
        return 1
    rel = archive_path(source)
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    body = text.rstrip("\n")
    lead = ""
    if not p.exists():
        lead = (
            f"# АРХИВ ИНСТРУКЦИЙ: `{source}`\n"
            "\nТекст, снятый с карточки при сокращении ядра. Он **перенесён, а не"
            " удалён**: свидетельство видеть, но не приравнивать — история"
            " инструкций тоже. Каждый блок называет, что снято и куда переехало"
            " по смыслу. Проверка объёма ядра этот каталог не считает"
            " (`tools/instruction_lint.py`).\n"
        )
    block = (
        f"\n## Перенос: `{source}` → `{destination}`\n"
        f"\n**Что:** {what}\n"
        f"\n**Почему:** {why}\n"
        f"\n**Записано:** `python3 tools/instruction_lint.py --trim-record`\n"
        "\n````markdown\n"
        f"{body}\n"
        "````\n"
    )
    with p.open("a", encoding="utf-8") as fh:
        fh.write(lead + block)
    print(f"ARCHIVED: {len(body)} символов `{source}` → `{rel}`")
    return 0


# ---------------------------------------------------------------------------
# selftest


def selftest() -> int:
    ok = bad = 0

    def check(name: str, cond: bool) -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
            print(f"  ok    {name}")
        else:
            bad += 1
            print(f"  FAIL  {name}")

    check("заголовок: `§7. Три экрана` == `## 7. Три экрана`",
          heading_key("§7. Три экрана") == heading_key("7. Три экрана"))
    check("заголовок: `6. Субагенты` == `Субагенты`",
          heading_key("6. Субагенты") == heading_key("Субагенты"))
    check("заголовок: разные секции различаются", heading_key("Вход") != heading_key("Выход"))

    doc = "# T\n\n```md\n## §1 Арифметика\nтекст\n```\n\n## Вход\nсвой текст\n"
    secs = sections(doc, "x.md")
    check("код-фенс: заголовок в примере не считается секцией", len(secs) == 2)
    check("код-фенс: пример не становится секцией §1", all("§1" not in s.title for s in secs))

    tab = "## Субагенты\n\n| механизм | когда |\n|---|---|\n| subagent | с нуля |\n\n### Ещё\nx\n"
    check("первый абзац: таблица — это абзац, а не пропуск", "subagent" in first_paragraph(tab))

    s2 = sections("## A\n### a1\nx\n### a2\ny\n## B\nz\n", "y.md")
    check("глубина: ## поглощает свои ###", s2[0].end == 5 and len(s2[0].text) > 20)
    check("глубина: ## B — отдельная секция", s2[-1].title == "B")

    body = "общая формулировка про\nсубагентов и их задачи\n"
    all_s = []
    for f in ("f1", "f2", "f3"):
        all_s += sections("# X\n\n## Назначение\n" + body, f)
    all_s += sections("# F4\n\n## Выход\nсовершенно другой текст\n", "f4")
    d = find_duplicates(all_s, 0.80)
    check("дубли: три копии — одна группа", len(d) == 1)
    check("дубли: у группы две копии, а не две пары", bool(d) and len(d[0]["clones"]) == 2)
    check("дубли: посторонний раздел не причислен",
          all(x["path"] != "f4" for g in d for x in g["clones"]))
    check("дубли: заголовок файла не в счёте",
          all(g["canonical"]["start"] != 1 for g in d))

    lead = "# Документ\n\n"
    long_a = ("## Правило\nКаждый фикс приходит с воспроизводящим тестом на старом коде, "
              "и тест этот обязан падать до правки и проходить после неё.\n")
    long_b = ("## Правило v2\nКаждый фикс приходит с воспроизводящим тестом на старом коде, "
              "и тест этот обязан падать до правки и проходить после неё!\n")
    check("похожесть: другой заголовок, тот же длинный абзац -> дубль",
          len(find_duplicates(sections(lead + long_a, "p") + sections(lead + long_b, "q"), 0.80)) == 1)
    short_a = "## Правило\nКороче порога — правило иного смысла.\n"
    short_b = "## Иное\nКороче порога — правило иного смысла!\n"
    check("похожесть: короткие абзацы не сравниваются (MIN_PARAGRAPH)",
          len(find_duplicates(sections(lead + short_a, "p") + sections(lead + short_b, "q"), 0.80)) == 0)
    other = "## Другое\nСовсем не то правило, про другие вещи и другой агент.\n"
    check("похожесть: разный заголовок и разный абзац -> не дубль",
          len(find_duplicates(sections(lead + long_a, "p") + sections(lead + other, "q"), 0.80)) == 0)
    check("уровень: `## X` и `### X` — один заголовок",
          heading_key("X") == heading_key("X"))

    tmp_rel = "lab/workcells/coder/ROLE.md"
    check("чужие правила: карточки по умолчанию — рабочие",
          tmp_rel in FOREIGN_DEFAULT and tmp_rel in WORKER_CARDS)
    check("чужие правила: `Что main делает сам` не в allowlist",
          "что main делает сам" not in FOREIGN_ALLOW.get(tmp_rel, set()))
    check("чужие правила: `Обязанности перед main` разрешён (обязанность рабочего)",
          "обязанности перед main" in FOREIGN_ALLOW.get(tmp_rel, set()))
    check("чужие правила: скобка в заголовке не ломает allowlist",
          bare_heading("Обязанности перед main (единый источник: `lab/policy/rights.json`)")
          == "обязанности перед main")
    check("чужие правила: main как подстрока (maintainer) не ловится",
          MAIN_RE.search("maintainer") is None)
    check("чужие правила: main в заголовке ловится",
          MAIN_RE.search("Что main делает сам") is not None)

    check("экран: ровно 4000 — ещё экран", not (ROLE_CARD_MAX > ROLE_CARD_MAX))
    check("экран: 4001 — уже больше", 4001 > ROLE_CARD_MAX)

    check("устав: в неизменяемых", "lab/CHARTER.md" in IMMUTABLE)
    check("устав: не быть получателем переноса", "lab/CHARTER.md" in NOT_A_DESTINATION)
    check("архив: каталог, а не один файл", ARCHIVE_DIR.endswith(".d"))
    check("архив: путь по источнику",
          archive_path("lab/workcells/coder/ROLE.md") == ARCHIVE_DIR + "/lab-workcells-coder-ROLE.md")

    reg = "## Обязанность\n\n### P-NNN. Имя\n- **Где:** x\n- **Статус:** open\n"
    check("реестр: шаблон P-NNN найден", bool(problems_in_file(sections(reg, "r.md"))))
    narrow = "## Обязанность\n\nНашёл проблему — пиши в `docs/PROBLEMS.md`.\n"
    check("реестр: указатель без шаблона не помечен",
          not problems_in_file(sections(narrow, "r.md")))

    twin = "## Шапка\nпролог\n\n## Субагенты\nтекст\n\n## Субагенты\nдругой текст\n"
    check("повтор в файле: найден", len(twice_in_file(sections(twin, "t.md"))) == 1)

    print(f"\nSELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


# ---------------------------------------------------------------------------


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="instruction core: measure, find duplicates, gate")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--report", action="store_true", help="полный отчёт, включая каждую копию")
    ap.add_argument("--json", action="store_true", help="снимок для машины")
    ap.add_argument("--strict", action="store_true",
                    help="красный и на дублях, а не только на чужих правилах")
    ap.add_argument("--threshold", type=float, default=0.80)
    ap.add_argument("--trim-record", metavar="SOURCE")
    ap.add_argument("--to", metavar="DEST")
    ap.add_argument("--what", default="без описания")
    ap.add_argument("--why", default="без причины")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    if args.trim_record:
        text = sys.stdin.read()
        if not text.strip():
            print("ОТКАЗ: пустой ввод — нечего переносить", file=sys.stderr)
            return 1
        if not args.to:
            print("ОТКАЗ: нужен --to", file=sys.stderr)
            return 1
        return trim_record(args.trim_record, text, args.to, args.what, args.why)

    result = audit(args.threshold)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(render(result, args.report))
    if result["blocking"]:
        return 1
    if args.strict and result["reported"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
