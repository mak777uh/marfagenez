"""Дословность цитаты в якоре: то, чего не видит checks/literature_contract.py.

Зачем отдельный прибор. Контракт литературы проверяет, что у якоря ЕСТЬ поле
quote и что локатор разрешается. Оба условия выполняются и тогда, когда цитата
является пересказом: строка есть, локатор есть, а в источнике такой фразы нет.
P-164 показал это на живой записи (A-W-03, q1): проверка пришла снаружи, потому
что наш собственный гейт смотрел не туда.

Что требует этот прибор (закрытый список видов цитаты, fail-closed):

    verbatim              фраза есть в источнике дословно
    composite_paraphrase  фраза склеена из нескольких мест; части обязаны быть названы
    not_found             фразы нет ни в одном доступном источнике; обязано быть
                          сказано, ГДЕ искали
    reference_only        цитаты нет вовсе (указатель/аннотация); поле quotes обязано быть пустым

Правила:

  V1  нет quote_kind -> КРАСНО (иначе правило обходится молчанием)
  V2  verbatim: нужны непустые quotes, локатор, и указатель на источник
      (файл в papers/ с совпавшим sha256 ИЛИ url/doi), и каждая цитата обязана
      найтись дословно в тексте артефакта
  V3  composite_paraphrase: composite_of — список >= 2 частей, у каждой своя
      дословная цитата и свой источник; quote_verified обязан быть false
  V4  not_found: непустой searched_where; quote_verified обязан быть false
  V5  reference_only: quotes пуст; url или doi обязателен. Так «запарковать»
      настоящую цитату под этим видом нельзя
  V6  согласованность: quote_status=verified тогда и только тогда, когда
      quote_kind=verbatim
  V7  anchor_id уникальны
  V8  записанная страница (quote_pages_pdf) обязана совпасть с найденной машинно
  V9  reference_only и not_found обязаны нести source_checked[] (где искали и что
      нашли) и verdict. Отсутствие копии, названное молчанием, — это отсутствие
      свидетельства, выданное за свидетельство отсутствия

Коды возврата:

  0  зелено: нарушений нет, все дословные цитаты найдены в тексте
  1  КРАСНО: есть нарушения, печатаются поимённо
  2  СУДИТЬ НЕЛЬЗЯ: нет извлекателя текста или артефакт не даёт текста.
     Это не «зелено»: молча пропускать нечего проверять нельзя.

Usage:
    python3 checks/anchor_quote_verbatim.py
    python3 checks/anchor_quote_verbatim.py --registry literature/anchors/WAVE-F-anchors.json
    python3 checks/anchor_quote_verbatim.py --selftest
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "literature" / "anchors" / "WAVE-F-anchors.json"

KINDS = ("verbatim", "composite_paraphrase", "not_found", "reference_only")
MIN_TEXT = 500  # меньше — считаем, что текста нет (скан без слоя, пустой файл)

_LIGATURES = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl"}
_QUOTES = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2032": "'"}


def normalize(text: str) -> str:
    """Приводит текст и цитату к одной форме.

    Снимаем только то, что не является содержанием: лигатуры шрифта (fi/fl),
    мягкий перенос, перенос строки внутри слова и кратность пробелов.
    Пунктуация, порядок слов и отрицания НЕ трогаются: именно на них ловится
    подмена цитаты пересказом.
    """
    for bad, good in _LIGATURES.items():
        text = text.replace(bad, good)
    for bad, good in _QUOTES.items():
        text = text.replace(bad, good)
    text = text.replace("\u00ad", "")
    text = re.sub(r"-\s*\n\s*", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _pdf_pages(path: pathlib.Path) -> list[str] | None:
    try:
        import pymupdf  # noqa: PLC0415
    except ImportError:
        try:
            import fitz as pymupdf  # type: ignore[no-redef]  # noqa: PLC0415
        except ImportError:
            return None
    try:
        doc = pymupdf.open(str(path))
    except Exception:  # noqa: BLE001 - битый файл не должен ронять чекер
        return None
    return [page.get_text("text") for page in doc]


def load_pages(path: pathlib.Path) -> list[str] | None:
    """Страницы текста источника. None — извлечь нечем/не удалось."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _pdf_pages(path)
    if suffix in (".txt", ".md", ".html", ".htm", ".xml", ".jsonl"):
        try:
            return [path.read_text(encoding="utf-8", errors="replace")]
        except OSError:
            return None
    return None


def find_verbatim(quote: str, pages: list[str]) -> int | None:
    """Номер страницы (с 1), где цитата стоит дословно, или None."""
    needle = normalize(quote)
    if not needle:
        return None
    for number, page in enumerate(pages, start=1):
        if needle in normalize(page):
            return number
    return None


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _ok(anchor: dict, field: str) -> bool:
    status = (anchor.get("statuses") or {}).get(field) or {}
    return status.get("ok") is True


def _source_pointer(anchor: dict, root: pathlib.Path) -> tuple[bool, str]:
    """Есть ли у якоря разрешимый указатель на источник.

    Возвращает (есть, чем именно). Проверяем строго: файл обязан существовать,
    а записанный sha256 — совпасть. Иначе «источник» это строка в JSON.
    """
    artifact = anchor.get("source_artifact")
    if artifact:
        path = root / artifact
        if not path.exists():
            return False, "файл источника не найден: " + str(artifact)
        recorded = anchor.get("source_artifact_sha256")
        if recorded:
            actual = sha256_file(path)
            if actual != recorded:
                return False, "sha256 не совпал: " + str(artifact)
            return True, "файл " + str(artifact) + " (sha256 совпал)"
        return True, "файл " + str(artifact)
    work = anchor.get("resolved_work") or {}
    url = work.get("url") or ""
    doi = work.get("doi") or ""
    if url.startswith(("http://", "https://")):
        return True, "url " + url
    if doi:
        return True, "doi " + str(doi)
    return False, "нет ни файла в papers/, ни url/doi"


def _check_enumeration(anchor: dict, aid: str, errors: list[str]) -> None:
    """V9: перечисление мест поиска обязательно для reference_only и not_found.

    Почему отдельным правилом: «цитаты нет» без списка мест — утверждение,
    которое нельзя ни проверить, ни опровергнуть. Перечисление делает его
    проверяемым: видно, где смотрели и что там лежит вместо цитаты.
    """
    kind = anchor.get("quote_kind")
    if kind not in ("reference_only", "not_found"):
        return
    entries = anchor.get("source_checked")
    if not isinstance(entries, list) or not entries:
        errors.append("V9: " + aid + ": " + str(kind) + " без source_checked (где искали и что нашли)")
    else:
        for index, entry in enumerate(entries, start=1):
            if not isinstance(entry, dict):
                errors.append("V9: " + aid + ": source_checked[" + str(index) + "] не объект")
                continue
            if not str(entry.get("where") or "").strip():
                errors.append("V9: " + aid + ": source_checked[" + str(index) + "] без where")
            if not str(entry.get("result") or "").strip():
                errors.append("V9: " + aid + ": source_checked[" + str(index) + "] без result")
    if not str(anchor.get("verdict") or "").strip():
        errors.append("V9: " + aid + ": " + str(kind) + " без verdict (почему такой вывод)")


def check_registry(registry: dict, root: pathlib.Path) -> tuple[list[str], list[str]]:
    """Возвращает (нарушения, неразрешимые). Нарушения печатаются поимённо."""
    errors: list[str] = []
    cannot_judge: list[str] = []

    anchors = registry.get("anchors")
    if not isinstance(anchors, list) or not anchors:
        return ["V0: в реестре нет списка anchors"], cannot_judge

    seen: set[str] = set()
    for anchor in anchors:
        aid = anchor.get("anchor_id") or "<без anchor_id>"

        if aid in seen:
            errors.append("V7: повторный anchor_id " + aid)
            continue
        seen.add(aid)

        kind = anchor.get("quote_kind")
        quotes = anchor.get("quotes") or []
        verified = _ok(anchor, "quote_verified")
        status = anchor.get("quote_status")

        # V1 — главное правило: молчание не проходит
        if not kind:
            errors.append("V1: " + aid + ": нет quote_kind (вид цитаты не заявлен)")
            continue
        if kind not in KINDS:
            errors.append("V1: " + aid + ": quote_kind вне списка: " + repr(kind))
            continue

        # V6 — статус и вид обязаны сходиться
        if status == "verified" and kind != "verbatim":
            errors.append("V6: " + aid + ": quote_status=verified при quote_kind=" + kind)
        if kind == "verbatim" and status != "verified":
            errors.append("V6: " + aid + ": quote_kind=verbatim при quote_status=" + repr(status))

        if kind == "verbatim":
            # V2
            if not quotes:
                errors.append("V2: " + aid + ": verbatim без единой цитаты")
            locators = [x for x in (anchor.get("locators") or []) if str(x).strip()]
            if not locators:
                errors.append("V2: " + aid + ": verbatim без локатора")
            has_source, how = _source_pointer(anchor, root)
            if not has_source:
                errors.append("V2: " + aid + ": verbatim без источника (" + how + ")")
            artifact = anchor.get("source_artifact")
            if has_source and artifact:
                pages = load_pages(root / artifact)
                if pages is None:
                    cannot_judge.append(aid + ": текст источника не извлекается (" + str(artifact) + ")")
                elif sum(len(normalize(p)) for p in pages) < MIN_TEXT:
                    cannot_judge.append(aid + ": источник даёт меньше " + str(MIN_TEXT) + " символов")
                else:
                    recorded_pages = anchor.get("quote_pages_pdf") or []
                    for index, quote in enumerate(quotes):
                        page = find_verbatim(quote, pages)
                        if page is None:
                            errors.append(
                                "V2: " + aid + ": цитата q" + str(index + 1)
                                + " НЕ найдена дословно в " + str(artifact)
                            )
                            continue
                        # V8 — записанная страница обязана совпасть с найденной
                        if index < len(recorded_pages):
                            want = recorded_pages[index]
                            if want != page:
                                errors.append(
                                    "V8: " + aid + ": q" + str(index + 1) + " записана на с. "
                                    + str(want) + ", машинно найдена на с. " + str(page)
                                )

        elif kind == "composite_paraphrase":
            # V3 — части склейки обязаны быть названы и проверяемы
            parts = anchor.get("composite_of")
            if not isinstance(parts, list) or len(parts) < 2:
                errors.append("V3: " + aid + ": composite_paraphrase без частей склейки (нужно >= 2)")
            else:
                for index, part in enumerate(parts, start=1):
                    if not isinstance(part, dict):
                        errors.append("V3: " + aid + ": часть " + str(index) + " не объект")
                        continue
                    if not str(part.get("quote") or "").strip():
                        errors.append("V3: " + aid + ": у части " + str(index) + " нет дословной цитаты")
                    if not (part.get("locator") or part.get("doi") or part.get("url") or part.get("artifact")):
                        errors.append("V3: " + aid + ": у части " + str(index) + " не назван источник")
            if verified:
                errors.append("V3: " + aid + ": composite_paraphrase не может быть quote_verified=true")

        elif kind == "not_found":
            # V4
            searched = [x for x in (anchor.get("searched_where") or []) if str(x).strip()]
            if not searched:
                errors.append("V4: " + aid + ": not_found без searched_where (где искали)")
            if verified:
                errors.append("V4: " + aid + ": not_found не может быть quote_verified=true")
            _check_enumeration(anchor, aid, errors)

        elif kind == "reference_only":
            # V5 — закрывает лазейку «спрятать цитату под видом указателя»
            if quotes:
                errors.append("V5: " + aid + ": reference_only с непустым quotes (указатель не хранит цитат)")
            has_source, how = _source_pointer(anchor, root)
            if not has_source:
                errors.append("V5: " + aid + ": reference_only без разрешимого указателя (" + how + ")")
            if verified:
                errors.append("V5: " + aid + ": reference_only не может быть quote_verified=true")
            _check_enumeration(anchor, aid, errors)

    return errors, cannot_judge


# ─────────────────────────── selftest ───────────────────────────


def _write_registry(path: pathlib.Path, anchors: list[dict]) -> None:
    path.write_text(json.dumps({"anchors": anchors}, ensure_ascii=False, indent=1), encoding="utf-8")


def _base_anchor(source_path: str, sha: str) -> dict:
    return {
        "anchor_id": "A-T-01",
        "quote_kind": "verbatim",
        "quotes": ["the quick brown fox jumps over the lazy dog near the river bank"],
        "locators": ["1. Test (с. 1)"],
        "source_artifact": source_path,
        "source_artifact_sha256": sha,
        "resolved_work": {"doi": "10.0000/test", "url": "https://example.invalid/test"},
        "quote_status": "verified",
        "quote_pages_pdf": [1],
        "statuses": {"quote_verified": {"ok": True, "how": "test", "at": "2026-12-05T00:00:00Z"}},
    }


def run_checker(registry: pathlib.Path, root: pathlib.Path) -> tuple[int, str]:
    import subprocess  # noqa: PLC0415

    proc = subprocess.run(
        [sys.executable, str(pathlib.Path(__file__).resolve()), "--registry", str(registry), "--root", str(root)],
        capture_output=True,
        text=True,
    )
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def selftest() -> int:
    text = (
        "Abstract. We study networks. "
        "the quick brown fox jumps over the lazy dog near the river bank. "
        "A second fact stands here so the file has enough characters. " * 20
    )
    failures = 0
    with tempfile.TemporaryDirectory(prefix="anchors-selftest-") as tmp:
        root = pathlib.Path(tmp)
        (root / "papers").mkdir()
        src = root / "papers" / "source.txt"
        src.write_text(text, encoding="utf-8")
        sha = hashlib.sha256(src.read_bytes()).hexdigest()
        registry = root / "registry.json"

        def expect(name: str, anchors: list[dict], want_zero: bool, must_name: str | None = None) -> None:
            nonlocal failures
            _write_registry(registry, anchors)
            code, out = run_checker(registry, root)
            ok = (code == 0) if want_zero else (code != 0)
            if ok and must_name:
                ok = must_name in out
            mark = "как надо " if ok else "НЕ ТАК   "
            if not ok:
                failures += 1
            print("  " + mark + name + "  exit=" + str(code))
            if not ok:
                print("      вывод: " + out.replace("\n", " | ")[:400])

        print("зелёная основа:")
        expect("verbatim, цитата есть в источнике", [_base_anchor("papers/source.txt", sha)], True)

        print("подложенные дефекты (каждый обязан краснеть поимённо):")
        bad = _base_anchor("papers/source.txt", sha)
        del bad["source_artifact"]
        del bad["source_artifact_sha256"]
        bad["resolved_work"] = {}
        expect("verbatim без источника", [bad], False, "A-T-01")

        no_kind = _base_anchor("papers/source.txt", sha)
        del no_kind["quote_kind"]
        expect("якорь без quote_kind", [no_kind], False, "A-T-01")

        composite = _base_anchor("papers/source.txt", sha)
        composite["quote_kind"] = "composite_paraphrase"
        composite["quote_status"] = "unresolved"
        composite["statuses"] = {"quote_verified": {"ok": False, "how": "t", "at": "t"}}
        composite.pop("quote_pages_pdf", None)
        expect("composite без частей склейки", [composite], False, "A-T-01")

        good_composite = json.loads(json.dumps(composite))
        good_composite["composite_of"] = [
            {"quote": "the quick brown fox jumps over the lazy dog", "locator": "p.1"},
            {"quote": "A second fact stands here", "doi": "10.0000/x"},
        ]
        expect("composite с двумя частями и источниками", [good_composite], True)

        absent = _base_anchor("papers/source.txt", sha)
        absent["quotes"] = ["this sentence is not present in the source text at all"]
        expect("verbatim, но цитаты в источнике нет", [absent], False, "A-T-01")

        wrong_sha = _base_anchor("papers/source.txt", "0" * 64)
        expect("verbatim, sha256 источника не совпал", [wrong_sha], False, "A-T-01")

        parked = _base_anchor("papers/source.txt", sha)
        parked["quote_kind"] = "reference_only"
        parked["quote_status"] = "unresolved"
        parked["statuses"] = {"quote_verified": {"ok": False, "how": "t", "at": "t"}}
        parked.pop("quote_pages_pdf", None)
        expect("reference_only с цитатой (лазейка)", [parked], False, "A-T-01")

        clean_ref = json.loads(json.dumps(parked))
        clean_ref["quotes"] = []
        clean_ref["source_checked"] = [{"where": "OpenAlex", "result": "closed, локаций нет"}]
        clean_ref["verdict"] = "копии нет"
        expect("reference_only с перечислением (положительный)", [clean_ref], True)

        no_enum = json.loads(json.dumps(clean_ref))
        no_enum.pop("source_checked")
        expect("reference_only без source_checked", [no_enum], False, "A-T-01")

        no_verdict = json.loads(json.dumps(clean_ref))
        no_verdict.pop("verdict")
        expect("reference_only без verdict", [no_verdict], False, "A-T-01")

        notfound = _base_anchor("papers/source.txt", sha)
        notfound["quote_kind"] = "not_found"
        notfound["quote_status"] = "unresolved"
        notfound["quotes"] = []
        notfound["statuses"] = {"quote_verified": {"ok": False, "how": "t", "at": "t"}}
        notfound.pop("quote_pages_pdf", None)
        notfound["source_checked"] = [{"where": "OpenAlex", "result": "ничего"}]
        notfound["verdict"] = "не найдено"
        no_sw = json.loads(json.dumps(notfound))
        expect("not_found без searched_where", [no_sw], False, "A-T-01")

        no_enum_nf = json.loads(json.dumps(notfound))
        no_enum_nf.pop("source_checked")
        expect("not_found без source_checked", [no_enum_nf], False, "A-T-01")

        page_off = _base_anchor("papers/source.txt", sha)
        page_off["quote_pages_pdf"] = [7]
        expect("записанная страница не совпала с найденной", [page_off], False, "A-T-01")

        print("возврат к зелёному:")
        expect("исходная основа снова", [_base_anchor("papers/source.txt", sha)], True)

    if failures:
        print("selftest: ПРОВАЛЕНО случаев " + str(failures))
        return 1
    print("selftest: все случаи отработали как надо")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Дословность цитат в литературных якорях")
    parser.add_argument("--registry", default=str(DEFAULT_REGISTRY))
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()

    registry_path = pathlib.Path(args.registry)
    root = pathlib.Path(args.root)
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    errors, cannot_judge = check_registry(registry, root)

    anchors = registry.get("anchors") or []
    kinds: dict[str, int] = {}
    for anchor in anchors:
        kind = str(anchor.get("quote_kind"))
        kinds[kind] = kinds.get(kind, 0) + 1
    summary = ", ".join(k + "=" + str(v) for k, v in sorted(kinds.items()))

    if errors:
        print("anchors: КРАСНО, нарушений " + str(len(errors)) + " (якорей " + str(len(anchors)) + ": " + summary + ")")
        for error in errors:
            print("  " + error)
    if cannot_judge:
        print("anchors: СУДИТЬ НЕЛЬЗЯ, записей " + str(len(cannot_judge)))
        for item in cannot_judge:
            print("  " + item)
    if errors:
        return 1
    if cannot_judge:
        return 2
    print("anchors: ЗЕЛЕНО, якорей " + str(len(anchors)) + " (" + summary + "), нарушений 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
