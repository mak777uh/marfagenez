"""Опора утверждения на литературу обязана нести ДОСЛОВНУЮ цитату и sha256 источника.

Зачем отдельный прибор. `checks/kg_claim_coverage.py` показал, что у четырёх
клеймов (`C-004`, `C-005`, `C-006`, `C-008`) опора ТОЛЬКО литературная, и назвал
это переносом чужого результата. Названное — не проверенное: в записи клейма
стояло `{"kind": "literature", "ref": "L-051", "strength": "strong"}`, то есть
ссылка на номер, а не свидетельство. Такую запись нельзя отличить от ссылки на
чужое слово по памяти: ни цитаты, ни адреса в источнике, ни хеша артефакта.

Что требует этот прибор (закрытый список, fail-closed):

  R1  адрес в источнике: непустой `locator` (страница/раздел) либо объявленное
      `quote_status: no_text` — молчание запрещено
  R2  либо `quote` (дословная фраза), либо `quote_status: no_text` с непустым
      `searched_where`: «цитаты нет» — это утверждение, и оно обязано быть
      проверяемым («где искал»)
  R3  `quote` требует `source` (файл внутри `papers/`), `source_sha256` (64 hex),
      существующего файла и СОВПАДЕНИЯ пересчитанного sha256 с записанным
  R4  сверка с записью литературы: если у `L-NNN` в `docs/ELEPHANT-LITERATURE.md`
      записан sha256 артефакта, он обязан совпасть с `source_sha256` клейма —
      иначе клейм ссылается на другой файл, чем литературная запись
  R5  цитата обязана стоять в артефакте ДОСЛОВНО, а записанная `quote_page`
      (целое) обязана совпасть с найденной машиной страницей
  R6  у `L-NNN` с записанным артефактом `quote_status: no_text` запрещён:
      артефакт есть — цитата обязана быть

Коды возврата:

  0  зелено: у каждой литературной опоры адрес, цитата, sha256 и дословность
  1  КРАСНО: нарушения, поимённо
  2  СУДИТЬ НЕЛЬЗЯ: нет извлекателя текста или артефакт не даёт текста.
     Это не «зелено»: пропуск нечего проверять — это выданное за проверку.

Usage:
    python3 checks/claim_evidence_quote.py
    python3 checks/claim_evidence_quote.py --claims kg/claims.jsonl
    python3 checks/claim_evidence_quote.py --selftest
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from anchor_quote_verbatim import find_verbatim, load_pages, sha256_file  # noqa: E402

CLAIMS_REL = pathlib.PurePosixPath("kg/claims.jsonl")
LIT_REL = pathlib.PurePosixPath("docs/ELEPHANT-LITERATURE.md")
PAPERS = "papers/"
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def literature_records(text: str) -> dict[str, dict]:
    """`L-NNN` -> записанный артефакт и его sha256 из литературного реестра."""
    out: dict[str, dict] = {}
    for match in re.finditer(r"^###\s+(L-\d{3})\b", text, re.MULTILINE):
        lid = match.group(1)
        block = text[match.start(): match.start() + 8000]
        fence = re.search(r"```json\n(.*?)\n```", block, re.S)
        if not fence:
            continue
        try:
            record = json.loads(fence.group(1))
        except ValueError:
            continue
        access = record.get("access") or {}
        out[lid] = {"artifact": access.get("artifact") or "",
                    "sha256": (access.get("sha256") or "").strip().lower()}
    return out


def judge_entry(entry: dict, lit: dict, root: pathlib.Path) -> tuple[list[str], str | None]:
    """Одна литературная опора. Возвращает нарушения и причину «судить нельзя»."""
    errors: list[str] = []
    ref = str(entry.get("ref") or "?").strip()
    status = str(entry.get("quote_status") or "").strip()
    quote = str(entry.get("quote") or "").strip()
    locator = str(entry.get("locator") or "").strip()
    recorded = lit.get(ref) or {}
    lit_artifact = recorded.get("artifact") or ""
    lit_sha = recorded.get("sha256") or ""

    if not locator and status != "no_text":
        errors.append(f"{ref}: нет адреса в источнике (locator) — ссылка на номер не свидетельство")

    if quote and status == "no_text":
        errors.append(f"{ref}: цитата есть, а объявлено no_text — одно из двух лишнее")
    if not quote and status != "no_text":
        errors.append(f"{ref}: нет цитаты и нет объявленного no_text с searched_where")
    if status == "no_text":
        where = str(entry.get("searched_where") or "").strip()
        if not where:
            errors.append(f"{ref}: no_text без searched_where — «не нашёл» обязано быть проверяемым")
        if lit_artifact:
            errors.append(f"{ref}: артефакт у записи литературы есть ({lit_artifact}), "
                          f"а клейм объявил no_text — цитата обязана быть")
        return errors, None

    source = str(entry.get("source") or "").strip()
    declared = str(entry.get("source_sha256") or "").strip().lower()
    if not source.startswith(PAPERS):
        errors.append(f"{ref}: source обязан быть файлом внутри {PAPERS} (сейчас {source or 'пусто'})")
        return errors, None
    if not HEX64.match(declared):
        errors.append(f"{ref}: source_sha256 не 64 hex — хеш объявлен, а не измерен")
        return errors, None
    if lit_sha and declared != lit_sha:
        errors.append(f"{ref}: sha256 источника {declared[:12]}… не совпал с записью литературы "
                      f"{lit_sha[:12]}… — клейм ссылается на другой файл")
        return errors, None

    path = root / source
    if not path.is_file():
        errors.append(f"{ref}: файла {source} нет в дереве")
        return errors, None
    actual = sha256_file(path)
    if actual != declared:
        errors.append(f"{ref}: sha256 файла {source} = {actual[:12]}…, а записано {declared[:12]}…")
        return errors, None

    pages = load_pages(path)
    if not pages:
        return errors, f"{ref}: из {source} не извлекается текст — дословность судить нельзя"
    found = find_verbatim(quote, pages)
    if found is None:
        errors.append(f"{ref}: цитаты нет в {source} дословно: «{quote[:60]}…»")
        return errors, None
    page = entry.get("quote_page")
    if not isinstance(page, int):
        errors.append(f"{ref}: цитата найдена на стр. {found}, но quote_page не записан")
    elif page != found:
        errors.append(f"{ref}: цитата стоит на стр. {found}, а записано quote_page={page}")
    return errors, None


def run(claims_path: pathlib.Path, lit_path: pathlib.Path, root: pathlib.Path) -> tuple[int, str]:
    lit = literature_records(lit_path.read_text(encoding="utf-8"))
    lines: list[str] = []
    errors: list[str] = []
    undecidable: list[str] = []
    judged = 0
    claims = 0
    for line in claims_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        claims += 1
        for entry in record.get("evidence") or []:
            if str(entry.get("kind") or "") != "literature":
                continue
            judged += 1
            found, cannot = judge_entry(entry, lit, root)
            errors.extend(f"{record.get('id')}: {message}" for message in found)
            if cannot:
                undecidable.append(f"{record.get('id')}: {cannot}")
    lines.append(f"утверждений: {claims}, литературных опор: {judged}")
    if errors:
        lines.append(f"КРАСНОЕ: нарушений {len(errors)}")
        lines.extend(f"  {message}" for message in errors)
    if undecidable:
        lines.append(f"СУДИТЬ НЕЛЬЗЯ: {len(undecidable)}")
        lines.extend(f"  {message}" for message in undecidable)
    if errors:
        return 1, "\n".join(lines)
    if undecidable:
        return 2, "\n".join(lines)
    lines.append("claim_evidence_quote: зелено — у каждой литературной опоры адрес, дословная "
                 "цитата, sha256 источника и совпавшая страница")
    return 0, "\n".join(lines)


# ---------------------------------------------------------------- selftest

def selftest() -> int:
    import tempfile

    failures: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "papers").mkdir()
        article = root / "papers" / "a.txt"
        body = ("Intro. The lifetime damage rate of P = 0.10 is less than the threshold of 1/6 "
                "(Equation 11). Tail text that is long enough to be a source. " * 12)
        article.write_text(body, encoding="utf-8")
        sha = sha256_file(article)
        (root / "docs").mkdir()
        lit = ("### L-001 · пример\n\n```json\n" + json.dumps(
            {"L": "L-001", "access": {"artifact": "papers/a.txt", "sha256": sha}}, ensure_ascii=False)
            + "\n```\n\n### L-002 · без артефакта\n\n```json\n" + json.dumps(
                {"L": "L-002", "access": {"artifact": None, "sha256": None}}, ensure_ascii=False)
            + "\n```\n")
        lit_path = root / "docs" / "ELEPHANT-LITERATURE.md"
        lit_path.write_text(lit, encoding="utf-8")

        good = {"kind": "literature", "ref": "L-001", "strength": "s",
                "locator": "abstract", "quote_page": 1, "source": "papers/a.txt",
                "source_sha256": sha,
                "quote": "is less than the threshold of 1/6 (Equation 11)"}
        no_quote = {"kind": "literature", "ref": "L-001", "strength": "s", "locator": "abstract"}
        wrong_page = dict(good, quote_page=7)
        absent_ok = {"kind": "literature", "ref": "L-002", "strength": "s",
                     "quote_status": "no_text", "searched_where": "papers/: файла нет",
                     "locator": ""}
        absent_silent = {"kind": "literature", "ref": "L-002", "strength": "s", "locator": ""}
        wrong_sha = dict(good, source_sha256="0" * 64)
        no_artifact_lie = {"kind": "literature", "ref": "L-001", "strength": "s",
                           "quote_status": "no_text", "searched_where": "не искал", "locator": ""}
        paraphrased = dict(good, quote="damage rate is below the threshold")

        cases = [
            ("цитата дословна, sha сходится", good, 0),
            ("нет цитаты и нет no_text", no_quote, 1),
            ("страница не совпала", wrong_page, 1),
            ("артефакта нет — объявлено no_text", absent_ok, 0),
            ("молчание про отсутствие", absent_silent, 1),
            ("sha256 не сошёлся", wrong_sha, 1),
            ("no_text при существующем артефакте", no_artifact_lie, 1),
            ("пересказ вместо цитаты", paraphrased, 1),
        ]
        for title, entry, expected in cases:
            claims = root / "kg_claims.jsonl"
            claims.write_text(json.dumps({"id": "C-900", "evidence": [entry]}, ensure_ascii=False)
                              + "\n", encoding="utf-8")
            code, _ = run(claims, lit_path, root)
            status = "ok" if code == expected else f"ПРОВАЛ (ждали {expected}, получили {code})"
            print(f"  {status:12s} {title}")
            if code != expected:
                failures.append(title)
    if failures:
        print(f"selftest: ПРОВАЛ {len(failures)} из {len(cases)}: {failures}")
        return 1
    print("selftest: OK")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claims", default=str(ROOT / CLAIMS_REL))
    parser.add_argument("--literature", default=str(ROOT / LIT_REL))
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    code, report = run(pathlib.Path(args.claims), pathlib.Path(args.literature), ROOT)
    print(report)
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
