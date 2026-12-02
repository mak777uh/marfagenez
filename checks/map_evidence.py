"""Шесть независимых статусов доказательности для ячейки литературной карты.

Зачем отдельный модуль, а не код внутри `tools/map_ingest.py`: `tools/` — рабочие
инструменты, `checks/` — судящие. Статус, который решает `confidence`, обязан быть
проверяемым чекером (`checks/map_evidence_tests.py`) и воспроизводимым без сети.
Поэтому единственный источник правила — здесь, а ingest только вызывает его.

Разделение, которое раньше было смешано в одном поле `locator_status`:

    identifier_resolved     DOI/PMID/arXiv найден в реестре (OpenAlex)
    bibliography_matched    названия/года во входе и в реестре согласованы
    source_access_verified  сохранённый артефакт исходника с таким же sha256
    quote_verified          цитата найдена В ИСХОДНОМ тексте работы (не в любой статье)
    locator_verified        локатор (страница/рисунок/таблица/раздел) подтверждён
    interpretation_reviewed утверждение-толкование прочитано человеком

    DOI разрешился  ≠  цитата подтверждена  ≠  интерпретация верна

Правило `confidence` (fail-closed):

    high    identifier_resolved AND bibliography_matched AND quote_verified
    medium  identifier_resolved AND bibliography_matched
    low     всё остальное

Заявленную в партии уверенность инструмент может только ПОНИЗИТЬ: поднять её выше
потолка шести статусов нельзя ничем.

Отдельно: `access` уровня `fragment_read`/`full_text_examined` (и любой legacy alias —
`fragment`, `full`, `fulltext`) заявляет чтение ИСХОДНИКА. Цитата, совпавшая с
аннотацией, такой уровень не подтверждает: нужен сохранённый полный текст.
Иначе цитата из аннотации выдавала бы себя за проверенный полный текст.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata

try:  # работает и как `python checks/map_evidence.py`, и как импорт из tools/
    from .access_levels import normalize_access_level
except ImportError:  # pragma: no cover - прямой запуск скриптом
    from access_levels import normalize_access_level

FIELDS = (
    "identifier_resolved",
    "bibliography_matched",
    "source_access_verified",
    "quote_verified",
    "locator_verified",
    "interpretation_reviewed",
)

# Поля, которые ДОКАЗЫВАЮТ статус работой с текстом; остальные — операторские.
EVIDENCE_FIELDS = ("identifier_resolved", "bibliography_matched", "source_access_verified",
                   "quote_verified", "locator_verified")

# Уровни доступа, при которых ячейка утверждает чтение исходника, а не метаданных.
READ_LEVELS = ("fragment_read", "full_text_examined")

# Локаторы, которые обязаны быть физически привязаны к артефакту (страница/кусок файла).
STRUCTURAL_LOCATOR = re.compile(
    r"\b(?:p{1,2}\.|p\.\s*\d|pages?\b|с\.\s*\d|стр\.?|fig(?:ure)?s?\.?|рис\.?"
    r"|tables?\b|табл\.|eq\.?|equations?|уравн|sections?\b|sect\.|раздел|§"
    r"|supplementary|appendix|приложени)",
    re.I,
)

_TRUE_STRINGS = {"true", "1", "yes", "да", "ok", "verified"}
_FALSE_STRINGS = {"false", "0", "no", "нет", "unverified", "", "none", "null"}

# Отрицания, потеря которых меняет смысл фразы на противоположный.
NEGATIONS = ("не", "нет", "без", "not", "no", "never", "without", "cannot", "ни")

# Пары, у которых подмена одного слова на другое уверенно инвертирует утверждение.
INVERSIONS = (
    ("увеличивает", "снижает"), ("снижает", "увеличивает"),
    ("растёт", "падает"), ("падает", "растёт"),
    ("ускоряет", "замедляет"), ("замедляет", "ускоряет"),
    ("повышает", "понижает"), ("понижает", "повышает"),
    ("increases", "decreases"), ("decreases", "increases"),
    ("higher", "lower"), ("lower", "higher"),
    ("positive", "negative"), ("negative", "positive"),
    ("больше", "меньше"), ("меньше", "больше"),
)

# Маркеры оговорки: если они есть в исходнике, а в цитате нет — возможно, цитата
# вырвана из контекста. Это сигнал для ручного ревью, не автоматический вердикт.
HEDGES = ("perhaps", "possibly", "may", "might", "could", "suggest", "appears", "likely",
          "в известной степени", "возможно", "вероятно", "может", "могут", "по-видимому",
          "кажется", "лишь", "только", "up to", "at most", "at least", "при условии",
          "нужно учитывать", "caveat", "assume", "при допущении")


class EvidenceError(Exception):
    """Контролируемый отказ: статус нельзя вычислить, а не «по умолчанию true»."""


def _as_bool(value: object) -> bool:
    """Строго: только явный носитель истины даёт True, всё остальное — False."""
    if value is True:
        return True
    if isinstance(value, str):
        return value.strip().casefold() in _TRUE_STRINGS
    return False


def sha256_text(text: str | None) -> str:
    if not text:
        return ""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def blank(field: str) -> dict:
    return {"ok": False, "how": "", "at": ""}


def blank_status() -> dict:
    return {field: blank(field) for field in FIELDS}


def make_status(**overrides: dict) -> dict:
    status = blank_status()
    for field, value in overrides.items():
        if field not in FIELDS:
            raise EvidenceError(f"неизвестный статус доказательности: {field}")
        if not isinstance(value, dict):
            raise EvidenceError(f"статус {field} должен быть объектом {{ok, how, at}}")
        status[field] = {
            "ok": _as_bool(value.get("ok")),
            "how": str(value.get("how") or ""),
            "at": str(value.get("at") or ""),
        }
    return status


# ---------------------------------------------------------------------------
# Адаптер старых ячеек
# ---------------------------------------------------------------------------

def legacy_identifier_only(atom: dict, note: str = "") -> dict:
    """Старый `locator_status` = только «DOI разрешился». Больше НИЧЕГО.

    Миграция старых ячеек не выполняется: все 2432 ячейки читаются через этот
    адаптер, и `locator_status: verified` НЕ поднимает ни один из пяти остальных
    статусов. Иначе старые `high` без проверенной цитаты остались бы `high`.
    """
    if not isinstance(atom, dict):
        raise EvidenceError("ячейка должна быть JSON-объектом")
    status = blank_status()
    resolved = atom.get("locator_status") == "verified"
    status["identifier_resolved"] = {
        "ok": resolved,
        "how": "legacy locator_status=" + str(atom.get("locator_status") or "нет"),
        "at": str(atom.get("at") or ""),
    }
    if resolved and note:
        status["identifier_resolved"]["how"] += "; " + note
    return status


def effective_status(atom: dict) -> dict:
    """Статус ячейки: новый `evidence_status`, иначе адаптер старого формата."""
    if not isinstance(atom, dict):
        raise EvidenceError("ячейка должна быть JSON-объектом")
    raw = atom.get("evidence_status")
    if raw is None:
        return legacy_identifier_only(atom)
    if not isinstance(raw, dict):
        raise EvidenceError("evidence_status должен быть объектом из шести статусов")
    unknown = sorted(set(raw) - set(FIELDS))
    if unknown:
        raise EvidenceError("evidence_status: неизвестные статусы " + ", ".join(unknown))
    status = blank_status()
    for field in FIELDS:
        value = raw.get(field)
        if value is None:
            continue  # отсутствующий статус — false, не «унаследуй от соседа»
        if not isinstance(value, dict):
            raise EvidenceError(f"evidence_status.{field} должен быть объектом {{ok, how, at}}")
        status[field] = {
            "ok": _as_bool(value.get("ok")),
            "how": str(value.get("how") or ""),
            "at": str(value.get("at") or ""),
        }
    return status


# ---------------------------------------------------------------------------
# Правило confidence
# ---------------------------------------------------------------------------

_RANK = {"low": 0, "medium": 1, "high": 2}


def required_confidence(status: dict) -> str:
    """Потолок уверенности по шести статусам (fail-closed)."""
    ident = bool(status.get("identifier_resolved", {}).get("ok"))
    biblio = bool(status.get("bibliography_matched", {}).get("ok"))
    quote = bool(status.get("quote_verified", {}).get("ok"))
    if ident and biblio and quote:
        return "high"
    if ident and biblio:
        return "medium"
    return "low"


def cap_confidence(claimed: object, status: dict) -> tuple[str, bool]:
    """Заявленную уверенность можно ТОЛЬКО понижать. Возвращает (итог, понижено_ли)."""
    ceiling = required_confidence(status)
    if claimed not in _RANK:
        return ceiling, True
    if _RANK[claimed] > _RANK[ceiling]:
        return ceiling, True
    return claimed, False


# ---------------------------------------------------------------------------
# Сравнение текстов: нормализация и защита от подмены смысла
# ---------------------------------------------------------------------------

def normalize(text: str | None) -> str:
    """Casefold + NFKC + без пунктуации: сравнение по словам, а не по пробелам."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", str(text)).casefold()
    text = text.replace("ё", "е")
    text = re.sub(r"[^0-9a-zа-я\s]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _tokens(text: str | None) -> list[str]:
    return normalize(text).split()


def contains_quote(text: str | None, quote: str | None, min_words: int = 4) -> bool:
    """Цитата — ДОСЛОВНОЕ окно исходного текста, а не набор слов.

    Fail-closed: пустая или слишком короткая цитата не подтверждается никогда,
    даже если формально входит подстрокой (иначе «the» подтверждается везде).
    """
    if not quote or not text:
        return False
    words = _tokens(quote)
    if len(words) < min_words:
        return False
    haystack = " " + normalize(text) + " "
    return (" " + " ".join(words) + " ") in haystack


def _canonical_doi(value: object) -> str:
    if not isinstance(value, str):
        return ""
    doi = value.strip().casefold()
    doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", doi)
    return doi


def _doi_in(text: str | None, doi: str) -> bool:
    if not text or not doi:
        return False
    return _canonical_doi(doi) in str(text).casefold()


def _work_doi(work: dict) -> str:
    return _canonical_doi(work.get("doi"))


def _abstract_of(meta: dict | None) -> str | None:
    if not isinstance(meta, dict):
        return None
    value = meta.get("abstract")
    return value if isinstance(value, str) and value.strip() else None


def registry_view(meta: dict | None, work: dict) -> dict | None:
    """Ответ реестра в виде, где «есть ли текст на самом деле» выражено явно.

    OpenAlex НЕ отдаёт полный текст. Аннотация переехала в `available_text` с
    признаком `kind`, чтобы `check_work` не спутал её с исходником и не выдал
    `quote_verified` для `access=fragment`, цитата которого совпала с аннотацией.
    """
    if not meta:
        return None
    abstract = _abstract_of(meta)
    view = {
        "title": meta.get("title") or "",
        "year": meta.get("publication_year", meta.get("year")),
        "abstract": abstract,
        "available_text": ({"kind": "abstract", "text": abstract} if abstract else None),
        "sha256": sha256_text(abstract),
    }
    if meta.get("openalex"):
        view["openalex"] = meta["openalex"]
    return view


def corpus_of(work: dict, meta: dict | None) -> list[dict]:
    """Тексты, против которых можно честно сверять цитату ОДНОЙ работы.

    Только (1) явно переданный `source_text` работы и (2) аннотация из реестра,
    помеченная как аннотация. Ничего больше: «похожий текст» — не доказательство.
    """
    out = []
    doi = _canonical_doi(work.get("doi"))
    text = work.get("source_text")
    if isinstance(text, str) and text.strip():
        out.append({"doi": doi, "tier": work.get("source_tier") or "primary",
                    "kind": "full", "text": text})
    abstract = _abstract_of(meta)
    if abstract:
        out.append({"doi": doi, "tier": "primary", "kind": "abstract", "text": abstract})
    return out


def find_in_corpus(corpus: list[dict] | None, quote: str | None, min_words: int = 4) -> dict | None:
    """Первая статья корпуса, где цитата встречается дословно. None — нигде."""
    for item in corpus or []:
        if isinstance(item, dict) and contains_quote(item.get("text"), quote, min_words):
            return item
    return None


def same_sense(quote: str | None, source_text: str | None) -> tuple[bool, str]:
    """Смысл цитаты в статье не инвертирован.

    Это НЕ доказательство интерпретации (то — `interpretation_reviewed`, человек).
    Это ловушка, которая ловит обрезанную цитату:
      1. отрицание потеряно (статья: «не увеличивает», цитата: «увеличивает»);
      2. инверсия пары («increases» → «decreases»).
    Потеря оговорки («возможно», «may») при дословной цитате смысла не меняет —
    её отмечает отдельный `interpretation_risks`.
    """
    if not quote or not source_text:
        return False, "нет текста для проверки смысла"
    q = " " + normalize(quote) + " "
    s = " " + normalize(source_text) + " "
    for neg in NEGATIONS:
        token = " " + neg + " "
        if token in s and token not in q:
            return False, f"в исходнике есть отрицание «{neg}», в цитате его нет"
    for a, b in INVERSIONS:
        if (" " + a + " ") in s and (" " + a + " ") not in q and (" " + b + " ") in q:
            return False, f"инверсия: исходник говорит «{a}», цитата «{b}»"
    return True, ""


def interpretation_risks(quote: str | None, source_text: str | None) -> list[str]:
    """Признаки того, что цитата может искажать интерпретацию. Не вердикт, а сигнал."""
    risks = []
    if not quote or not source_text:
        return risks
    q = " " + normalize(quote) + " "
    s = " " + normalize(source_text) + " "
    for hedge in HEDGES:
        token = " " + hedge + " "
        if token in s and token not in q:
            risks.append(f"оговорка «{hedge}» есть в исходнике и потеряна в цитате")
            break
    return risks


# ---------------------------------------------------------------------------
# Проверка одной работы
# ---------------------------------------------------------------------------

def _title_matches(claimed: object, resolved: object) -> tuple[bool, str]:
    if not isinstance(claimed, str) or not claimed.strip():
        return False, "нет заявленного названия"
    if not isinstance(resolved, str) or not resolved.strip():
        return False, "реестр не вернул название"
    a, b = normalize(claimed), normalize(resolved)
    if not a or not b:
        return False, "название пустое после нормализации"
    if a == b:
        return True, "название совпало"
    # «Подзаголовок опущен» допускается только при явном префиксе от 12 символов.
    if len(a) >= 12 and len(b) >= 12 and (b.startswith(a) or a.startswith(b)):
        return True, "название совпало по началу"
    return False, "названия различаются"


def _year_matches(claimed: object, resolved: object) -> tuple[bool, str]:
    try:
        want = int(str(claimed).strip())
        got = int(str(resolved).strip())
    except (TypeError, ValueError):
        return False, "нет года для сверки"
    if want == got:
        return True, "год совпал"
    return False, f"годы различаются: {want} против {got}"


def check_work(work: dict, meta: dict | None, corpus: list[dict] | None,
               artifact: dict | None, now: str = "") -> dict:
    """Вычислить шесть статусов для ОДНОЙ работы.

    meta      — ответ реестра в форме `registry_view` (OpenAlex): title, year, abstract
    corpus    — [{doi, tier, kind, text}], kind ∈ {"full", "abstract"}
    artifact  — {"sha256": ...} сохранённого полного текста или None
    """
    if not isinstance(work, dict):
        raise EvidenceError("работа должна быть JSON-объектом")
    status = blank_status()
    doi = _work_doi(work)
    source_tier = "primary" if work.get("source_tier") in (None, "", "primary") else str(work["source_tier"])
    access = normalize_access_level(work.get("access"))
    claims_reading = access in READ_LEVELS

    # 1. identifier_resolved — только по ответу реестра.
    if meta and (doi or meta.get("openalex")):
        status["identifier_resolved"] = {"ok": True, "how": "OpenAlex API", "at": now}
    else:
        status["identifier_resolved"] = {
            "ok": False,
            "how": "DOI не разрешён" if doi else "нет DOI для проверки",
            "at": now,
        }

    # 2. bibliography_matched — название И год СОГЛАСОВАНЫ. Нет данных — false.
    if meta:
        title_ok, title_how = _title_matches(work.get("title"), meta.get("title"))
        year_ok, year_how = _year_matches(work.get("year"), meta.get("year"))
        if title_ok and year_ok:
            status["bibliography_matched"] = {"ok": True, "how": title_how + " + " + year_how, "at": now}
        else:
            parts = ([title_how] if not title_ok else []) + ([year_how] if not year_ok else [])
            status["bibliography_matched"] = {"ok": False, "how": "; ".join(parts), "at": now}
    else:
        status["bibliography_matched"] = {
            "ok": False, "how": "нет ответа реестра — сверять не с чем", "at": now,
        }

    # 3. source_access_verified — только сохранённый артефакт с тем же sha256.
    sha = str(work.get("fulltext_sha256") or "").strip().lower()
    art_sha = str((artifact or {}).get("sha256") or "").strip().lower()
    abstract = _abstract_of(meta)
    if sha and art_sha and sha == art_sha:
        status["source_access_verified"] = {
            "ok": True, "how": "артефакт сохранён, sha256 совпал", "at": now,
        }
    elif sha and not art_sha:
        status["source_access_verified"] = {
            "ok": False, "how": "у работы записан sha256, а артефакта на диске нет", "at": now,
        }
    elif claims_reading:
        status["source_access_verified"] = {
            "ok": False, "how": "артефакт исходника не сохранён (sha256 нет)", "at": now,
        }
    else:
        how = "исходник не заявлен (access=" + str(work.get("access")) + ")"
        if abstract:
            how += "; аннотация получена, sha256=" + str((meta or {}).get("sha256") or "")[:16]
        status["source_access_verified"] = {"ok": False, "how": how, "at": now}

    # 4. quote_verified — цитата в ИСХОДНИКЕ, дословно, у ТОЙ ЖЕ работы.
    #
    # Цитата, совпавшая с АННОТАЦИЕЙ, подтверждает только abstract_read. Ячейка,
    # заявившая fragment_read/full_text_examined, утверждает больше: ей нужен
    # сохранённый полный текст (kind="full"), иначе статус остаётся false.
    quote = work.get("quote")
    if not quote:
        status["quote_verified"] = {"ok": False, "how": "цитаты нет", "at": now}
    else:
        same = [c for c in (corpus or []) if isinstance(c, dict) and c.get("text")
                and ((doi and _canonical_doi(c.get("doi")) == doi)
                     or (not c.get("doi") and _doi_in(c.get("text"), doi)))]
        hit = None
        hit_kind = ""
        for item in same:
            if str(item.get("tier") or "primary") == "secondary":
                continue  # обзор цитирует первичную работу — не доказательство первичной
            if not contains_quote(item.get("text"), quote):
                continue
            kind = str(item.get("kind") or "abstract")
            if claims_reading and kind != "full":
                if hit is None:
                    hit, hit_kind = item, kind
                continue
            hit, hit_kind = item, kind
            break
        if hit is not None and not (claims_reading and hit_kind != "full"):
            ok, why = same_sense(quote, hit.get("text"))
            if ok:
                status["quote_verified"] = {
                    "ok": True,
                    "how": ("дословно найдено в полном тексте этой работы" if hit_kind == "full"
                            else "дословно найдено в аннотации этой работы (abstract_read)"),
                    "at": now,
                }
            else:
                status["quote_verified"] = {"ok": False, "how": why, "at": now}
        elif source_tier != "primary":
            status["quote_verified"] = {
                "ok": False, "how": "работа-обзор: цитата обзора не равна первичной", "at": now,
            }
        elif claims_reading and hit is not None:
            status["quote_verified"] = {
                "ok": False,
                "how": "цитата совпала с аннотацией, а не с полным текстом — access="
                       + str(work.get("access")) + " заявляет чтение исходника",
                "at": now,
            }
        elif claims_reading:
            status["quote_verified"] = {
                "ok": False, "how": "полный текст не открыт — цитату не сверить", "at": now,
            }
        else:
            elsewhere = find_in_corpus(corpus, quote)
            if elsewhere is not None:
                status["quote_verified"] = {
                    "ok": False,
                    "how": "цитата из ДРУГОЙ статьи: "
                           + (_canonical_doi(elsewhere.get("doi")) or "без DOI"),
                    "at": now,
                }
            else:
                status["quote_verified"] = {
                    "ok": False, "how": "цитаты нет в доступном тексте работы", "at": now,
                }

    # 5. locator_verified — только привязкой к артефакту. Иначе false, без догадок.
    locator = str(work.get("locator") or "").strip()
    bound = bool(work.get("locator_verified_by"))
    if not locator:
        status["locator_verified"] = {"ok": False, "how": "локатора нет", "at": now}
    elif bound:
        status["locator_verified"] = {
            "ok": True, "how": "привязка: " + str(work.get("locator_verified_by")), "at": now,
        }
    elif STRUCTURAL_LOCATOR.search(locator):
        status["locator_verified"] = {
            "ok": False, "how": "структурный локатор без привязки к артефакту", "at": now,
        }
    else:
        status["locator_verified"] = {
            "ok": False, "how": "локатор не проверен (нужен текстовый поиск или ручная сверка)", "at": now,
        }

    # 6. interpretation_reviewed — ТОЛЬКО человек. Бот не ставит true сам себе.
    review = work.get("interpretation")
    by = str((review or {}).get("by") or "").strip() if isinstance(review, dict) else ""
    if (isinstance(review, dict) and review.get("ok") is True
            and by.casefold() not in ("", "bot", "agent", "auto", "инструмент")):
        status["interpretation_reviewed"] = {
            "ok": True, "how": "ревью " + by, "at": str(review.get("at") or now),
        }
    else:
        status["interpretation_reviewed"] = {"ok": False, "how": "", "at": ""}
    return status


# ---------------------------------------------------------------------------
# Проверка ячейки
# ---------------------------------------------------------------------------

STAGES = ("ingest", "claim", "quote", "access", "locator", "review")

_STAGE_FIELD = {
    "ingest": "identifier_resolved",
    "claim": "bibliography_matched",
    "quote": "quote_verified",
    "access": "source_access_verified",
    "locator": "locator_verified",
    "review": "interpretation_reviewed",
}


def _stage_required(stage: str) -> str:
    if stage not in _STAGE_FIELD:
        raise EvidenceError(f"неизвестный этап: {stage}")
    return _STAGE_FIELD[stage]


def check_atom(atom: dict, resolved: dict[str, dict] | None = None,
               corpus: list[dict] | None = None,
               artifacts: dict[str, dict] | None = None,
               now: str = "") -> dict:
    """Пересчитать `evidence_status` ячейки и вернуть результат.

    Никогда не угадывает: отсутствующий ответ реестра, артефакт или цитата дают false.
    """
    if not isinstance(atom, dict):
        raise EvidenceError("ячейка должна быть JSON-объектом")
    resolved = resolved or {}
    artifacts = artifacts or {}
    works = [w for w in (atom.get("works") or []) if isinstance(w, dict)]
    if not works:
        status = blank_status()
        status["bibliography_matched"] = {
            "ok": False, "how": "у ячейки нет работ — сверять не с чем", "at": now,
        }
        return status
    per_work = []
    for work in works:
        doi = _work_doi(work)
        meta = resolved.get(doi) if doi else None
        view = registry_view(meta, work)
        own_text = work.get("source_text")
        texts = corpus_of(work, meta)
        if isinstance(own_text, str) and own_text.strip():
            texts = [{"doi": doi, "tier": work.get("source_tier") or "primary",
                      "kind": "full", "text": own_text}] + [
                t for t in texts if t.get("kind") != "full"]
        if corpus is not None:
            shared = [c for c in corpus if isinstance(c, dict)
                      and c not in texts and (
                          (doi and _canonical_doi(c.get("doi")) == doi)
                          or (not c.get("doi") and _doi_in(c.get("text"), doi)))]
            texts = texts + shared
        per_work.append(check_work(work, view, texts, artifacts.get(doi), now))
    return aggregate(per_work)


def aggregate(per_work: list[dict]) -> dict:
    """Все работы должны подтвердить статус. Одна не подтвердила — статус ячейки false."""
    if not per_work:
        raise EvidenceError("нет работ: статус ячейки не из чего сложить")
    status = {}
    for field in FIELDS:
        oks = [bool(w.get(field, {}).get("ok")) for w in per_work]
        if all(oks):
            how = str(per_work[0].get(field, {}).get("how") or "")
        else:
            hows = [str(w.get(field, {}).get("how") or "")
                    for w in per_work if not w.get(field, {}).get("ok")]
            how = "; ".join(h for h in hows if h) or "не подтверждено"
        ats = [str(w.get(field, {}).get("at") or "") for w in per_work]
        status[field] = {"ok": all(oks), "how": how, "at": max(ats) if ats else ""}
    return status


def apply_stage_evidence(atom: dict, stage: str, how: str, at: str = "") -> dict:
    """Отметить этап как ВЫПОЛНЕННЫЙ этим прогоном.

    Ставить можно только то, что реально проверено. `interpretation_reviewed`
    здесь не ставится никогда: это человеческое суждение.
    """
    field = _stage_required(stage)
    if field not in EVIDENCE_FIELDS:
        raise EvidenceError(f"этап {stage} не может быть закрыт автоматически ({field})")
    status = effective_status(atom)
    status[field] = {"ok": True, "how": how, "at": at}
    atom["evidence_status"] = status
    return status


def summarize(atom: dict) -> dict:
    status = effective_status(atom)
    ceiling = required_confidence(status)
    claimed = atom.get("confidence")
    final, capped = cap_confidence(claimed, status)
    return {
        "atom": atom.get("atom"),
        "claimed": claimed,
        "ceiling": ceiling,
        "final": final,
        "capped": capped,
        "false_fields": [f for f in FIELDS if not status[f]["ok"]],
    }


def flat_projection(atom: dict) -> dict:
    """Плоское зеркало `evidence_*` для поиска/индексов. Источник — `evidence_status`."""
    status = effective_status(atom)
    return {f"evidence_{field}": status[field]["ok"] for field in FIELDS}


# ---------------------------------------------------------------------------
# selftest
# ---------------------------------------------------------------------------

def selftest() -> int:
    """Проверка самого правила, без сети и без файлов."""
    failures = []

    def expect(cond: bool, message: str) -> None:
        if not cond:
            failures.append(message)

    # правило confidence
    all_true = make_status(**{f: {"ok": True} for f in EVIDENCE_FIELDS})
    expect(required_confidence(all_true) == "high", "всё подтверждено → high")
    no_quote = make_status(identifier_resolved={"ok": True}, bibliography_matched={"ok": True})
    expect(required_confidence(no_quote) == "medium", "без цитаты → не выше medium")
    expect(cap_confidence("high", no_quote) == ("medium", True), "заявленный high без цитаты понижается")
    only_doi = make_status(identifier_resolved={"ok": True})
    expect(required_confidence(only_doi) == "low", "только DOI → low")
    expect(cap_confidence("medium", only_doi) == ("low", True), "medium без сверки библиографии понижается")
    expect(cap_confidence("low", all_true) == ("low", False), "повышать нельзя: low остаётся")
    expect(cap_confidence("bogus", all_true) == ("high", True), "мусорная уверенность → потолок")

    # строки "true"/"yes" без объекта истины
    expect(not _as_bool("maybe"), "строка maybe — не истина")
    expect(_as_bool("true") and _as_bool(True) and _as_bool("да"), "явные носители истины читаются")
    expect(not _as_bool(None) and not _as_bool(0) and not _as_bool("false"), "пустое/0/false — ложь")

    # адаптер старых ячеек
    legacy = legacy_identifier_only({"locator_status": "verified", "confidence": "high"})
    expect(legacy["identifier_resolved"]["ok"] is True, "legacy verified → identifier only")
    expect(all(not legacy[f]["ok"] for f in FIELDS if f != "identifier_resolved"),
           "legacy verified НЕ поднимает остальные пять")
    expect(required_confidence(legacy) == "low", "legacy verified → confidence не выше low")
    expect(cap_confidence("high", legacy) == ("low", True), "старый high понижается до low")
    expect(required_confidence(effective_status({"locator_status": "unverified"})) == "low",
           "legacy unverified → low")

    # цитата
    text = "Мы показали, что нагрузка повреждения НЕ увеличивает каталитическую активность протеасомы."
    expect(contains_quote(text, "нагрузка повреждения не увеличивает каталитическую активность"),
           "дословная цитата находится")
    expect(not contains_quote(text, "нагрузка повреждения увеличивает каталитическую активность"),
           "цитата без отрицания не находится дословно")
    expect(not contains_quote(text, "не"), "слишком короткая цитата не подтверждается")
    expect(not contains_quote(text, None) and not contains_quote(None, "цитата здесь"),
           "пустой вход — не подтверждение")

    # смысл
    ok, why = same_sense("нагрузка повреждения увеличивает активность",
                         "нагрузка повреждения не увеличивает активность")
    expect(not ok and "отрицание" in why, "потеря отрицания ловится")
    ok, _ = same_sense("фермент увеличивает скорость реакции", "фермент увеличивает скорость реакции")
    expect(ok, "совпадающий смысл принимается")
    ok, why = same_sense("фермент increases the rate", "фермент decreases the rate")
    expect(not ok and "инверсия" in why, "инверсия ловится")
    expect(interpretation_risks("фермент снижает темп", "фермент возможно снижает темп"),
           "потеря оговорки отмечена как риск интерпретации")

    # обзор вместо первичной работы
    status = check_work(
        {"doi": "10.1/primary", "title": "t", "year": 2020, "access": "fragment",
         "quote": "фермент снижает темп старения клетки", "locator": "p. 4"},
        {"title": "t", "year": 2020, "abstract": None, "sha256": ""},
        [{"doi": "10.1/review", "tier": "secondary", "kind": "full",
          "text": "В обзоре сказано: фермент снижает темп старения клетки."},
         {"doi": "10.1/primary", "tier": "primary", "kind": "full",
          "text": "Совсем другой текст без нужной фразы."}],
        None,
    )
    expect(not status["quote_verified"]["ok"], "цитата из обзора не подтверждает первичную работу")
    expect(not status["source_access_verified"]["ok"], "fragment без артефакта → source_access false")
    expect(required_confidence(status) != "high", "fragment без полного текста → confidence != high")

    # локатор
    status = check_work(
        {"doi": "10.1/x", "title": "t", "year": 2020, "access": "full_text_examined",
         "quote": "цитата из исходного полного текста работы", "locator": "p. 7",
         "fulltext_sha256": "abc"},
        {"title": "t", "year": 2020, "abstract": None, "sha256": ""},
        [{"doi": "10.1/x", "tier": "primary", "kind": "full",
          "text": "цитата из исходного полного текста работы и продолжение."}],
        {"sha256": "abc"},
    )
    expect(status["quote_verified"]["ok"], "цитата из верного исходника подтверждается")
    expect(not status["locator_verified"]["ok"], "p. 7 без привязки — локатор не подтверждён")
    expect(required_confidence(status) == "high", "все доказательные поля → high")

    # interpretation_reviewed автоматом не ставится
    atom = {"atom": "ID-TEST", "confidence": "high",
            "works": [{"doi": "10.1/x", "title": "t", "year": 2020, "access": "abstract",
                       "quote": "текст аннотации совпадает дословно"}]}
    resolved = {"10.1/x": {"title": "t", "publication_year": 2020,
                           "abstract": "текст аннотации совпадает дословно"}}
    status = check_atom(atom, resolved)
    expect(status["quote_verified"]["ok"], "abstract: цитата в аннотации подтверждена")
    expect(not status["interpretation_reviewed"]["ok"], "интерпретация не подтверждается ботом")
    try:
        apply_stage_evidence({"atom": "ID-TEST", "works": []}, "review", "бот")
        expect(False, "этап review нельзя закрыть автоматически")
    except EvidenceError:
        pass

    # неизвестный статус
    try:
        effective_status({"evidence_status": {"made_up": {"ok": True}}})
        expect(False, "неизвестный статус принимается")
    except EvidenceError:
        pass
    try:
        check_work({"doi": "10.1/x"}, None, None, None)
    except EvidenceError:
        failures.append("check_work упал на пустых данных")

    if failures:
        print(f"map_evidence selftest: FAIL {len(failures)}")
        for item in failures:
            print("  " + item)
        return 1
    print("map_evidence selftest: 34/34")
    return 0


if __name__ == "__main__":
    import sys

    if "--selftest" in sys.argv[1:]:
        raise SystemExit(selftest())
    print("usage: python3 checks/map_evidence.py --selftest")
    raise SystemExit(2)
