"""Сборка артефакта литературных якорей линии D-Q7 (literature/anchors/DQ7-anchors.json).

Зачем генератор, а не JSON руками. Семь дизайнов D-Q7 цитируют одни и те же две
работы (L-051, L-104) — это 14 записей. Руками такое не пишется без расхождений,
а главное: цитаты здесь не набираются заново, а ПРОВЕРЯЮТСЯ при сборке тем же
машинным поиском, что и в check_anchors.py (правило C11). Если цитаты нет в
тексте источника — генератор отказывается писать артефакт. То есть подделать
цитату нельзя, не сломав сборку.

Дизайны не правятся: они заморожены, их sha256 пишется в артефакт и сверяется
чекером (правило C8).

Usage:
    python3 literature/anchors/build_dq7_anchors.py
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import check_anchors  # noqa: E402

NOW = "2026-12-05T06:28:10Z"
BASE = "ff47c89caef337056dd9e331c66107d9e5b883f8"
OUT = HERE / "DQ7-anchors.json"

DESIGNS = [
    "docs/designs/EXP-DQ7L-F1.json",
    "docs/designs/EXP-DQ7R-F1.json",
    "docs/designs/EXP-DQ7S-F1.json",
    "docs/designs/EXP-DQ7T-F1.json",
    "docs/designs/EXP-DQ7U-F1.json",
    "docs/designs/EXP-DQ7V-F1.json",
    "docs/designs/EXP-DQ7X-F1.json",
]

XML = "papers/chao10-damage-load.xml"
PDF = "papers/chao10-plosgenet.pdf"
MCM = "papers/mcmullin04-computational-autopoiesis.pdf"

WORKS = {
    "L-051": {
        "authors": ["Chao, Lin"],
        "year": 2010,
        "title": "A model for damage load and its implications for the evolution of bacterial aging",
        "venue": "PLoS Genetics 6(8)",
        "pages": "e1001076",
        "doi": "10.1371/journal.pgen.1001076",
        "pmid": "20865171",
        "pmc": "PMC2928801",
        "url": "https://doi.org/10.1371/journal.pgen.1001076",
        "source_artifact": XML,
        "source_artifact_sha256": "c3415b4c9b29e3d7e0d55b6993ee146eaa586ada6b4eafa31059e773855b93af",
        "other_artifacts": [
            {
                "path": PDF,
                "sha256": "28a06c1eef3c6e33f22a8a6dc71e942ebf26fe7d4a283d47a027456b305402f9",
                "kind": "издательский PDF PLOS Genetics (10 страниц), независимый рендер того же текста",
            }
        ],
        "design_claim": "Дизайн перечисляет якорь только идентификатором узла: literature_refs[i] = L-051, текста утверждения в дизайне нет. Проверялось то утверждение, которое проект связывает с узлом: KG C-004 «Порог равновесия при симметричном делении у Chao: Πλ ≤ 1/6» (kg/claims.jsonl, kg/nodes.jsonl).",
        "quote_status": "verified",
        "quotes": [
            "A mathematical model based on microbes reveals that a cell lineage dividing symmetrically is immortal if lifetime damage rates do not exceed a threshold.",
            "If Πλ>1/6, the doubling time of a lineage never attains an equilibrium and it increases over generations until it is infinitely long (Figure 1B).",
            "The threshold of 1/6 delineates the boundary for when cell dividing by fission is mortal or immortal.",
        ],
        "locators": [
            "Аннотация (PDF p.1; в XML секция ABSTRACT)",
            "RESULTS, абзац 12825 (PDF p.3)",
            "Discussion (PDF p.9)",
        ],
        "claim_checked": "У симметричного деления есть критический порог на безразмерном произведении Πλ (минимальное время деления на темп накопления повреждения), равный 1/6: при Πλ не выше 1/6 линия бессмертна, при Πλ выше 1/6 равновесие не достигается. Слова про порог, про 1/6 и про mortal or immortal в источнике есть.",
        "not_supported": "Проект местами читает этот якорь как готовый перевод h = 1 ↔ Πλ = 1/6. У Чао величины h нет вовсе, порог стоит на Πλ, и перевод остаётся открытым долгом Q-024 (docs/prereg/D-Q7.json, context.gaps). Подтверждено существование порога, не тождество величин.",
        "statuses": {
            "identifier_resolved": (
                True,
                "DOI 10.1371/journal.pgen.1001076 разрешается в запись PLoS Genetics 6(8):e1001076 (2010); PMC2928801, PMID 20865171. Подтверждено страницей журнала journals.plos.org/plosgenetics и записью PubMed 20865171.",
            ),
            "bibliography_matched": (
                True,
                "Автор (Lin Chao), год (2010), журнал, том и выпуск (6, 8), номер статьи (e1001076) совпали в трёх записях: метаданные BioC-экспорта внутри артефакта (volume 6, issue 8, elocation e1001076, year 2010), страница PLOS Genetics, PubMed.",
            ),
            "source_access_verified": (
                True,
                "Полные тексты лежат в репозитории с sha256: papers/chao10-damage-load.xml (71241 байт, BioC-экспорт PMC2928801, sha256 c3415b4c...) и papers/chao10-plosgenet.pdf (10 страниц, sha256 28a06c1e...). sha256 XML совпадает с записью узла L-051 в kg/nodes.jsonl.",
            ),
            "quote_verified": (
                True,
                "Три цитаты найдены машинным поиском в papers/chao10-damage-load.xml (правило C11 в check_anchors.py). Ключевая фраза про порог независимо найдена и в издательском PDF (p.3 и p.9), то есть подтверждена на двух рендерах одного текста, а не на одном.",
            ),
            "locator_verified": (
                True,
                "Места проверены: аннотация — PDF p.1; порог и отсутствие равновесия выше него — PDF p.3, в XML секция RESULTS, абзац 12825; фраза про границу смертности — PDF p.9, секция Discussion.",
            ),
            "interpretation_reviewed": (
                False,
                "Независимого ревью не было. Проверено, что цитата существует и что она говорит о пороге на Πλ; НЕ проверено, что проект вправе отождествлять свой h с Πλ. Поэтому интерпретация остаётся неподтверждённой, см. not_supported.",
            ),
        },
    },
    "L-104": {
        "authors": ["McMullin, Barry"],
        "year": 2004,
        "title": "Thirty years of computational autopoiesis: a review",
        "venue": "Artificial Life 10(3)",
        "pages": "277-295",
        "doi": "10.1162/1064546041255548",
        "pmid": "15245628",
        "openalex": "W2129280699",
        "url": "https://doi.org/10.1162/1064546041255548",
        "source_artifact": MCM,
        "source_artifact_sha256": "6ab9e596d27f31e307548ba006bd1a3e58ddb90165caae9af54e4454496075e6",
        "other_artifacts": [],
        "design_claim": "Дизайн перечисляет якорь только идентификатором узла: literature_refs[i] = L-104, текста утверждения в дизайне нет. Проверялось то, что проект связывает с узлом: D-Q7 §10 «L-104 — рамка, не измерение» и kg/nodes.jsonl L-104 «вторичный источник модели Varela 1974».",
        "quote_status": "verified",
        "quotes": [
            "This paper provides an integrative overview of the sometimes disparate work in this area, and argues that Computational Autopoiesis continues to provide an effective framework for addressing key open problems in Artificial Life.",
            "but as the first English language publication of the theory of autopoiesis to an international audience, the 1974 BioSystems paper remains a key reference, which continues to be widely read and cited.",
            "The original computational model of autopoiesis was presented in the form of a detailed, natural language, algorithm [46, Appendix].",
        ],
        "locators": [
            "Abstract (авторский PDF, p.2; титул занимает p.1)",
            "Раздел 2, абзац о BioSystems 1974 (PDF p.6)",
            "Раздел 3 The Minimal Model (PDF p.6)",
        ],
        "claim_checked": "Обзор Макмаллина — рамка, а не измерение: он сам называет себя integrative overview и говорит, что CPA остаётся effective framework; модель 1974 года он передаёт как подробный алгоритм на естественном языке, а не как систему уравнений. Роль «рамка, не измерение» подтверждена дословно.",
        "not_supported": "Два места проекта этой цитатой НЕ подтверждаются и записаны как долг: (1) численная базовая линия «N₀ около 300 при γ = 0.5 — из порядка L-104-якоря» (docs/prereg/D-Q7.json, §7) — в обзоре нет ни слова empiric, ни measurement, ни числа 300 (проверяется правилом C13 по source_absent_terms); (2) формулировка kg/nodes.jsonl «McMullin & Varela 2004 ... вторичный источник уравнений Varela 1974» неточна дважды: у работы один автор — Barry McMullin (Varela предмет обзора, не соавтор; MIT Press, PubMed 15245628, ACM DL), а модель 1974 года обзор передаёт как natural language algorithm, не как уравнения.",
        "source_absent_terms": ["empiric", "measurement", "300"],
        "statuses": {
            "identifier_resolved": (
                True,
                "DOI 10.1162/1064546041255548 разрешается в статью Artificial Life 10(3):277-295 (2004), PMID 15245628, Wikidata Q35831900. Подтверждено страницей MIT Press direct.mit.edu/artl, записью PubMed 15245628 и карточкой ACM DL.",
            ),
            "bibliography_matched": (
                True,
                "Название, том, выпуск, страницы и год совпали: Artificial Life 10(3):277-295, 2004. Шапка артефакта — авторская версия с прямой оговоркой, что final version accepted for Artificial Life Vol. 10, Issue 3, Summer 2004. Расхождение заявлено честно: в шапке препринта заголовок начинается с цифры (30 Years), в печатной версии — словом (Thirty years); это одна и та же работа.",
            ),
            "source_access_verified": (
                True,
                "Авторский PDF лежит в репозитории: papers/mcmullin04-computational-autopoiesis.pdf, 216408 байт, 26 страниц, sha256 6ab9e596..., совпадает с записью узла L-104 в kg/nodes.jsonl. Текст извлекается машинно (проверено при сборке этого артефакта).",
            ),
            "quote_verified": (
                True,
                "Три цитаты найдены машинным поиском в PDF (правило C11): аннотация p.2 и разделы 2-3 на p.6. Отрицательная часть тоже проверена машинно (правило C13): терминов empiric, measurement и числа 300 в тексте нет.",
            ),
            "locator_verified": (
                True,
                "Страницы проверены по PDF: аннотация p.2, фразы про 1974 год и про natural language algorithm — p.6 (разделы 2 и 3).",
            ),
            "interpretation_reviewed": (
                False,
                "Независимого ревью не было: подтверждено, что обзор себя называет рамкой; НЕ проверено, что модель χ проекта корректно переносит эту рамку. Плюс открыт вопрос о численной базовой линии N₀, см. not_supported.",
            ),
        },
    },
}


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_work(node: str, w: dict) -> None:
    src = ROOT / w["source_artifact"]
    assert src.exists(), "нет источника: " + str(src)
    got = sha256_file(src)
    assert got == w["source_artifact_sha256"], node + ": sha256 источника не совпал: " + got
    for extra in w["other_artifacts"]:
        p = ROOT / extra["path"]
        assert p.exists(), "нет источника: " + str(p)
        assert sha256_file(p) == extra["sha256"], node + ": sha256 не совпал: " + extra["path"]
    text = check_anchors.artifact_text(src)
    assert text is not None, node + ": источник не читается машинно"
    hay = check_anchors.squeeze(text)
    for q in w["quotes"]:
        assert len(q) >= check_anchors.MIN_QUOTE, node + ": цитата короче минимума"
        assert check_anchors.squeeze(q) in hay, node + ": цитаты нет в источнике: " + q[:60]
    for term in w.get("source_absent_terms") or []:
        assert check_anchors.squeeze(term) not in hay, node + ": термин есть в источнике: " + term


def anchor(node: str, design: str, idx: int, ref_text: str) -> dict:
    w = WORKS[node]
    st = {}
    for name, (ok, how) in w["statuses"].items():
        st[name] = {"ok": ok, "how": how, "at": NOW}
    stem = design.rsplit("EXP-", 1)[-1].replace("-F1.json", "")
    out = {
        "anchor_id": "A-" + stem + "-" + ("01" if idx == 0 else "02"),
        "design": design,
        "design_ref_index": idx,
        "design_ref_text": ref_text,
        "node": node,
        "design_claim": w["design_claim"],
        "claim_checked": w["claim_checked"],
        "resolved_work": {
            "authors": w["authors"],
            "year": w["year"],
            "title": w["title"],
            "venue": w["venue"],
            "pages": w["pages"],
            "doi": w["doi"],
            "pmid": w.get("pmid"),
            "pmc": w.get("pmc"),
            "openalex": w.get("openalex"),
            "url": w["url"],
        },
        "source_artifact": w["source_artifact"],
        "source_artifact_sha256": w["source_artifact_sha256"],
        "other_artifacts": w["other_artifacts"],
        "quotes": w["quotes"],
        "locators": w["locators"],
        "quote_status": w["quote_status"],
        "confidence": "high",
        "confidence_note": "По канону §4 high = identifier_resolved + bibliography_matched + quote_verified; все три выполнены. interpretation_reviewed=false, поэтому интерпретация утверждения (а не цитата) остаётся неотревьюенной.",
        "statuses": st,
    }
    if w.get("source_absent_terms"):
        out["source_absent_terms"] = w["source_absent_terms"]
    if w.get("not_supported"):
        out["not_supported"] = w["not_supported"]
    return out


def main() -> int:
    for node, w in WORKS.items():
        verify_work(node, w)

    design_sha = {}
    anchors = []
    for design in DESIGNS:
        path = ROOT / design
        design_sha[design] = sha256_file(path)
        refs = json.loads(path.read_text(encoding="utf-8"))["context"]["literature_refs"]
        assert len(refs) == 2, design + ": ожидались две записи literature_refs"
        for idx, ref in enumerate(refs):
            assert ref in WORKS, design + ": запись " + str(ref) + " не разобрана — утверждать verified нельзя"
            anchors.append(anchor(ref, design, idx, ref))

    art = {
        "schema": "lit-anchors/v1",
        "artifact": "DQ7-anchors",
        "created_at": NOW,
        "author_role": "lit",
        "base_commit": BASE,
        "branch": "vibe/lit-m131",
        "why_this_artifact": "Нога M-131 «литературный якорь» считается по literature/anchors/*.json, а там был только аудит линии CW. Семь бандлов D-Q7 имели в манифесте literature_refs (поэтому метрика звала их unchecked), но разобранных записей не существовало. Этот артефакт разбирает ровно их.",
        "scope": {
            "designs": DESIGNS,
            "field_read": "context.literature_refs",
            "designs_untouched": True,
            "design_sha256": design_sha,
            "require_source_artifact": True,
            "why_untouched": "Дизайны заморожены; правка байтов обнулила бы регистрацию. Разбор ссылок живёт отдельным артефактом, sha256 дизайнов пишется сюда и сверяется чекером (C8).",
        },
        "canon": {
            "source": "docs/LIT-CANON.md §4 + checks/map_evidence.py",
            "statuses": [
                "identifier_resolved",
                "bibliography_matched",
                "source_access_verified",
                "quote_verified",
                "locator_verified",
                "interpretation_reviewed",
            ],
            "rule": "high = identifier_resolved AND bibliography_matched AND quote_verified; medium = identifier_resolved AND bibliography_matched; иначе low.",
            "hard_rule": "quote_verified требует дословной цитаты из полного текста, а не разрешившегося DOI. Здесь это проверяется машинно: чекер сам ищет цитату в source_artifact с записанным sha256 (правило C11).",
        },
        "anchors": anchors,
        "counters": {
            "design_entries_total": len(anchors),
            "entries_quote_verified": sum(1 for a in anchors if a["quote_status"] == "verified"),
            "entries_misattributed": 0,
            "entries_not_a_reference": 0,
        },
        "what_moves": "Семь дизайнов D-Q7 перестают быть unchecked: у каждого появляется подтверждённая дословной цитатой запись. НЕ путать с числом проверенных работ: работ две, бандлов семь, и все семь ссылаются на те же две работы. Нога в метрике считается по бандлам, поэтому рост 1 -> 8 бандлов соответствует 2 подтверждённым работам (плюс ранее подтверждённой Hordijk, Steel & Dittrich 2018 по линии CW).",
        "open_debts": [
            "Q-024: перевод h = 1 к Πλ = 1/6 не выполнен; якорь L-051 подтверждает существование порога на Πλ, а не тождество величин.",
            "kg/nodes.jsonl L-104: авторы записаны как «McMullin & Varela», верно — один автор Barry McMullin; и модель 1974 года обзор передаёт как natural language algorithm, а не как уравнения. Правка узла — не зона роли lit (kg/ собирается kg.py), поэтому дефект заявлен здесь.",
            "docs/prereg/D-Q7.json §7: численная базовая линия «N₀ около 300 при γ = 0.5 из порядка L-104-якоря» источником не поддержана (правило C13).",
            "interpretation_reviewed=false у всех 14 записей: нужен независимый агент.",
        ],
    }

    OUT.write_text(json.dumps(art, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("записан " + str(OUT.relative_to(ROOT)) + ": якорей " + str(len(anchors)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
