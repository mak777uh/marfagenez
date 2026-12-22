"""Контракт артефакта литературных якорей (literature/anchors/*.json).

Зачем отдельный чекер внутри literature/, а не в checks/: по канону
docs/LIT-CANON.md §3 каталог checks/ — не зона роли lit. Поэтому судья живёт
рядом с артефактом и читает только его.

Что проверяется (все правила взяты из docs/LIT-CANON.md §4 и
checks/map_evidence.py, чтобы у нас не было двух разных правил доказательности):

  C1  схема артефакта
  C2  у каждого якоря все шесть статусов, и каждый — {ok: bool, how: str, at: str}
  C3  цитата: quote_status=verified ТОЛЬКО если есть непустые цитаты длиной >= 25
      символов. Это и есть правило «quote_verified требует цитаты, а не DOI»
  C4  обратная сторона C3: без цитаты quote_verified обязан быть False
  C5  потолок уверенности: high — только при identifier+bibliography+quote
  C6  misattributed обязан указать, какая работа подтверждает содержание
  C7  not_a_reference не может иметь resolved_work
  C8  заморозка дизайнов: sha256 двух design.json совпадают с записанными
  C9  счётчики артефакта равны пересчитанным из самих якорей
  C10 текст ссылки скопирован из дизайна дословно, а не пересказан
  C11 цитата verified обязана найтись ДОСЛОВНО в source_artifact с указанным sha256
  C12 при scope.require_source_artifact=true verified без артефакта запрещён
  C13 объявленные отсутствующими термины обязаны в источнике отсутствовать

Почему C10 важен: пересказ «своими словами» уже приводил к тому, что дизайн
ссылался на работу, которой нет. Сверка строки байт-в-байт с design.json
делает подделку ссылки видимой.

Usage:
    python3 literature/anchors/check_anchors.py [path.json]
"""

from __future__ import annotations

import hashlib
import html
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT = pathlib.Path(__file__).resolve().parent / "CW-anchors.json"
STATUSES = (
    "identifier_resolved",
    "bibliography_matched",
    "source_access_verified",
    "quote_verified",
    "locator_verified",
    "interpretation_reviewed",
)
QUOTE_STATES = ("verified", "unresolved", "misattributed", "not_a_reference")
MIN_QUOTE = 25


def squeeze(s: str) -> str:
    """Сравнительная форма текста: только буквы и цифры, нижний регистр.

    Зачем так, а не побайтово. В PDF переносы ставят дефис внутри слова
    (ef- fective), а в XML теги рвут фразу на части. Если сравнивать байты,
    настоящая цитата не совпадёт из-за вёрстки, и правило начнут обходить.
    При таком сжатии пробелы, дефисы, кавычки и точки перестают влиять, а
    замена слова (increases -> decreases) или потеря отрицания (never attains
    -> attains) ломают совпадение. Это ровно те adversarial-тесты, что
    требует docs/LIT-CANON.md §4.
    """
    return "".join(ch.lower() for ch in s if ch.isalnum())


def artifact_text(path: pathlib.Path) -> str | None:
    """Машинный текст источника; None, если прочитать нельзя (fail-closed)."""
    suf = path.suffix.lower()
    try:
        if suf in (".xml", ".html"):
            raw = path.read_text(encoding="utf-8", errors="replace")
            return html.unescape(re.sub(r"<[^>]+>", " ", raw))
        if suf == ".pdf":
            import pymupdf
            doc = pymupdf.open(str(path))
            text = "".join(page.get_text() for page in doc)
            return text.replace("ﬁ", "fi").replace("ﬂ", "fl")
        return path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fail(errors: list[str], code: str, msg: str) -> None:
    errors.append(code + ": " + msg)


def check(art: dict) -> list[str]:
    errors: list[str] = []

    # C1
    if art.get("schema") != "lit-anchors/v1":
        fail(errors, "C1", "schema != lit-anchors/v1")

    anchors = art.get("anchors") or []
    if not anchors:
        fail(errors, "C1", "нет якорей")

    # C8 — заморозка дизайнов (проверяем ДО разбора якорей: битый дизайн
    # обесценивает сверку текста ссылок)
    scope = art.get("scope") or {}
    recorded = scope.get("design_sha256") or {}
    # C8. Артефакт, разбирающий не design.json, а список литературы, замораживать нечего:
    # пустой scope.designs это ЯВНОЕ заявление «дизайнов в области нет». Молчание (нет ни
    # designs, ни design_sha256) по-прежнему краснеет, иначе правило обходится забывчивостью.
    if not recorded and scope.get("designs") != []:
        fail(errors, "C8", "нет scope.design_sha256 — заморозку нечем проверить")
    for rel, want in recorded.items():
        path = ROOT / rel
        if not path.exists():
            fail(errors, "C8", "дизайн не найден: " + rel)
            continue
        got = sha256_file(path)
        if got != want:
            fail(errors, "C8", "дизайн изменён: " + rel + " (sha256 " + got[:12] + " != " + want[:12] + ")")

    for a in anchors:
        aid = a.get("anchor_id") or "<без id>"

        # C2
        st = a.get("statuses") or {}
        for name in STATUSES:
            entry = st.get(name)
            if not isinstance(entry, dict):
                fail(errors, "C2", aid + ": нет статуса " + name)
                continue
            if not isinstance(entry.get("ok"), bool):
                fail(errors, "C2", aid + "." + name + ": ok не bool")
            if not isinstance(entry.get("how"), str) or not entry.get("how").strip():
                fail(errors, "C2", aid + "." + name + ": пустое обоснование how")

        quotes = a.get("quotes") or []
        verified = bool(st.get("quote_verified", {}).get("ok"))

        # C3
        state = a.get("quote_status")
        if state == "verified":
            if not quotes:
                fail(errors, "C3", aid + ": quote_status=verified без цитат")
            for q in quotes:
                if not isinstance(q, str) or len(q.strip()) < MIN_QUOTE:
                    fail(errors, "C3", aid + ": цитата короче " + str(MIN_QUOTE) + " символов или не строка")
            if not verified:
                fail(errors, "C3", aid + ": quote_status=verified, но quote_verified.ok=false")

        # C3 (продолжение): состояние из закрытого списка
        if state not in QUOTE_STATES:
            fail(errors, "C3", aid + ": quote_status вне списка: " + repr(state))

        # C4 — обратная сторона: без цитаты нельзя заявлять проверку
        if verified and not quotes:
            fail(errors, "C4", aid + ": quote_verified.ok=true без единой цитаты")

        # C5 — потолок уверенности (fail-closed, как в checks/map_evidence.py)
        ident = bool(st.get("identifier_resolved", {}).get("ok"))
        biblio = bool(st.get("bibliography_matched", {}).get("ok"))
        conf = a.get("confidence")
        if conf == "high" and not (ident and biblio and verified):
            fail(errors, "C5", aid + ": confidence=high не подтверждена тремя статусами")
        if conf == "medium" and not (ident and biblio):
            fail(errors, "C5", aid + ": confidence=medium без identifier+bibliography")
        if conf not in ("high", "medium", "low"):
            fail(errors, "C5", aid + ": confidence вне списка: " + repr(conf))

        # C6
        if state == "misattributed" and not a.get("claim_supported_by"):
            fail(errors, "C6", aid + ": misattributed без claim_supported_by")

        # C7
        if state == "not_a_reference" and a.get("resolved_work") is not None:
            fail(errors, "C7", aid + ": not_a_reference с resolved_work")

    # C6 (ссылочная целостность подстановки)
    ids = {a.get("anchor_id") for a in anchors}
    for a in anchors:
        sub = a.get("claim_supported_by")
        if sub and sub not in ids:
            fail(errors, "C6", str(a.get("anchor_id")) + ": claim_supported_by ссылается на несуществующий якорь " + str(sub))

    # C11-C13 — цитата обязана лежать в записанном источнике.
    # Зачем. Без этого правила quote_status=verified означает только заявление
    # агента о цитате, а не проверку: тот же класс дефекта, который P-152 нашёл
    # у метрики (считались заявки, а не проверки). Здесь текст источника лежит
    # в репозитории с sha256, и чекер сам ищет цитату в нём.
    require_src = bool((art.get("scope") or {}).get("require_source_artifact"))
    for a in anchors:
        aid = str(a.get("anchor_id") or "<без id>")
        ver = bool(((a.get("statuses") or {}).get("quote_verified") or {}).get("ok"))
        src = a.get("source_artifact")
        if require_src and ver and not src:
            fail(errors, "C12", aid + ": verified без source_artifact — цитату негде перепроверить")
        if not src:
            if a.get("source_absent_terms"):
                fail(errors, "C13", aid + ": source_absent_terms без source_artifact")
            continue
        path = ROOT / str(src)
        if not path.exists():
            fail(errors, "C11", aid + ": source_artifact не найден: " + str(src))
            continue
        want = a.get("source_artifact_sha256")
        got = sha256_file(path)
        if want != got:
            fail(errors, "C11", aid + ": sha256 источника не совпал: " + str(want)[:12] + " != " + got[:12])
        for extra in a.get("other_artifacts") or []:
            ep = ROOT / str(extra.get("path"))
            if not ep.exists():
                fail(errors, "C11", aid + ": второй артефакт не найден: " + str(extra.get("path")))
            elif sha256_file(ep) != extra.get("sha256"):
                fail(errors, "C11", aid + ": sha256 второго артефакта не совпал: " + str(extra.get("path")))
        text = artifact_text(path)
        if text is None:
            fail(errors, "C11", aid + ": источник не читается машинно — цитату проверить нечем")
            continue
        hay = squeeze(text)
        for q in a.get("quotes") or []:
            if squeeze(str(q)) not in hay:
                fail(errors, "C11", aid + ": цитаты нет в источнике дословно: " + str(q)[:70])
        for term in a.get("source_absent_terms") or []:
            if squeeze(str(term)) in hay:
                fail(errors, "C13", aid + ": термин объявлен отсутствующим, но найден: " + str(term))

    # C9 — счётчики обязаны быть пересчитываемыми
    counters = art.get("counters") or {}
    by_state: dict[str, int] = {}
    for a in anchors:
        if a.get("design_ref_index") is None:
            continue  # подстановки не являются записями дизайна
        s = a.get("quote_status")
        by_state[s] = by_state.get(s, 0) + 1
    recomputed = {
        "design_entries_total": sum(by_state.values()),
        "entries_quote_verified": by_state.get("verified", 0),
        "entries_misattributed": by_state.get("misattributed", 0),
        "entries_not_a_reference": by_state.get("not_a_reference", 0),
    }
    for key, want in recomputed.items():
        if counters.get(key) != want:
            fail(errors, "C9", "счётчик " + key + ": в артефакте " + repr(counters.get(key)) + ", пересчёт " + repr(want))

    # C9 (продолжение). Артефакт без дизайнов обязан отчитаться отдельным счётчиком
    # проверенных работ — и этот счётчик тоже пересчитывается, а не берётся на слово.
    if "entries_quote_verified_any" in counters:
        any_verified = sum(1 for a in anchors if a.get("quote_status") == "verified")
        if counters["entries_quote_verified_any"] != any_verified:
            fail(errors, "C9", "счётчик entries_quote_verified_any: в артефакте "
                 + repr(counters["entries_quote_verified_any"]) + ", пересчёт " + repr(any_verified))

    # C10 — дословная сверка текста ссылки с design.json
    for a in anchors:
        idx = a.get("design_ref_index")
        if idx is None:
            continue
        rel = a.get("design")
        path = ROOT / str(rel)
        if not path.exists():
            fail(errors, "C10", str(a.get("anchor_id")) + ": дизайн не найден: " + str(rel))
            continue
        refs = json.loads(path.read_text(encoding="utf-8")).get("context", {}).get("literature_refs") or []
        if not isinstance(idx, int) or idx < 0 or idx >= len(refs):
            fail(errors, "C10", str(a.get("anchor_id")) + ": design_ref_index вне literature_refs")
            continue
        if a.get("design_ref_text") != refs[idx]:
            fail(errors, "C10", str(a.get("anchor_id")) + ": текст ссылки не совпадает с design.json дословно")

    return errors


def main(argv: list[str]) -> int:
    """Без аргумента проверяются ВСЕ артефакты каталога, а не только CW.

    P-157: по умолчанию проверялся один `CW-anchors.json`, поэтому артефакт `DQ7-anchors.json`,
    на котором стоит нога «литературный якорь» у семи бандлов, не проверялся никем: ни
    чекером по умолчанию, ни гейтом (в `run.sh` его не вызывали вовсе).
    """
    if argv:
        paths = [pathlib.Path(argv[0])]
    else:
        paths = sorted(DEFAULT.parent.glob("*.json"))
        if not paths:
            print("anchors: КРАСНО, артефактов в " + str(DEFAULT.parent) + " нет")
            return 1
    bad = 0
    total = 0
    for path in paths:
        art = json.loads(path.read_text(encoding="utf-8"))
        errors = check(art)
        n = len(art.get("anchors") or [])
        total += n
        if errors:
            bad += len(errors)
            print("anchors: КРАСНО " + path.name + ", нарушений " + str(len(errors)))
            for e in errors:
                print("  " + e)
        else:
            print("anchors: зелено " + path.name + ", якорей " + str(n))
    if bad:
        print("anchors: КРАСНО всего, нарушений " + str(bad) + " в файлах: " + str(len(paths)))
        return 1
    print("anchors: ЗЕЛЕНО, файлов " + str(len(paths)) + ", якорей " + str(total) + ", нарушений 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
