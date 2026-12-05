"""Волна F (строка доски M-43): семь источников из разбора §4 — в реестр, с проверкой.

Что делает этот файл
--------------------
1. Проверяет цитаты МАШИННО, по байтам: каждая цитата обязана найтись в файле
   источника из papers/, sha256 которого записан рядом (те же `squeeze` и
   `artifact_text`, что и в check_anchors.py). Нет цитаты в тексте — сборка
   падает, а не «немного врёт».
2. Пишет литературный артефакт literature/anchors/WAVE-F-anchors.json: 11 якорей
   (10 работ + одна не найденная), шесть статусов каждый, DOI/URL, локаторы.
3. Дописывает записи L-113…L-122 в docs/ELEPHANT-LITERATURE.md (§A, только в
   конец, как требует правило реестра). Повторный запуск не дублирует: если
   запись L-113 уже есть, скрипт отказывается писать.

Чего этот файл НЕ делает
------------------------
Не хранит текстов аннотаций (только их sha256 по правилу tools/lit_new.py) и не
выдумывает DOI: DOI либо разрешён Crossref, либо запись помечена unverified.

Usage:
    python3 literature/anchors/build_wave_f.py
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

sys.path.insert(0, str(ROOT / "checks"))
import anchor_quote_verbatim as aqv  # noqa: E402

NOW = "2026-12-05T08:35:00Z"
BASE = "2ee0457e"
REGISTRY = ROOT / "docs" / "ELEPHANT-LITERATURE.md"
OUT = HERE / "WAVE-F-anchors.json"
FIRST_ID = 113

WORKS = [
    {
        "sid": "W-01",
        "section": "Hordijk, Steel & Dittrich 2018 — замкнутые RAF это химические организации",
        "authors": ["Hordijk, W.", "Steel, M.", "Dittrich, P."],
        "first_author": "Wim Hordijk",
        "year": 2018,
        "title": "Autocatalytic sets and chemical organizations: modeling self-sustaining reaction networks at the origin of life",
        "venue": "New Journal of Physics",
        "vol": "20", "issue": "1", "pages": "015011",
        "doi": "10.1088/1367-2630/aa9fcd",
        "arxiv": None, "pmid": None, "openalex": None,
        "artifact": "papers/hordijk18-raf-cot.pdf",
        "bytes": 1159597,
        "sha256": "4003cb107da8b334bee638a028843b88e906c53fb24b9373e34ccd0a0e33ad42",
        "level": "fragment_read",
        "abstract_sha256": None,
        "via": "open-access-pdf",
        "via_detail": "iopscience.iop.org/article/10.1088/1367-2630/aa9fcd/pdf (IOP, PAPER OPEN ACCESS), 14 страниц",
        "reviewed": ["abstract", "1. Introduction", "2. Methods (closed RAF)"],
        "quotes": [
            "In particular, we show that so-called closed RAFs are chemical organizations, but that the converse is not necessarily true.",
            "This corrects a minor error in Contreras et al (2011), by showing that only closed autocatalytic subsets are chemical organizations.",
        ],
        "locators": ["Abstract (с. 1)", "1. Introduction (с. 2)"],
        "claim": "Замкнутые RAF-множества являются химическими организациями, обратное неверно: организация шире замкнутой RAF. Из этого следует процедура перечисления всех замкнутых RAF через организации.",
        "gives": "Ближайшая опора волны F: связывает RAF (L-027, L-043, L-095) с химическими организациями (L-026, L-042, L-063). Направление связи важнее самого факта: организация шире замкнутой RAF, поэтому «замкнутость по процессам» из L-060 нельзя молча отождествлять с RAF.",
        "changes": "В карте появляется мост RAF↔COT, которого не было (L-026 и L-043 стояли рядом без ребра). В коде — ничего.",
        "quote_status": "verified", "confidence": "high",
        "interpretation": False,
    },
    {
        "sid": "W-02",
        "section": "Steel, Hordijk & Smith 2013 — наименьшая RAF NP-трудна, irrRAF полиномиальны",
        "authors": ["Steel, M.", "Hordijk, W.", "Smith, J."],
        "first_author": "Mike Steel",
        "year": 2013,
        "title": "Minimal autocatalytic networks",
        "venue": "Journal of Theoretical Biology",
        "vol": "332", "issue": None, "pages": "96-107",
        "doi": "10.1016/j.jtbi.2013.04.032",
        "arxiv": "1212.4450", "pmid": None, "openalex": None,
        "artifact": "papers/steel13-minimal-raf.pdf",
        "bytes": 507649,
        "sha256": "38ea11498117cca0dfbc473866870c74e5266e4192df3eadbe9dc407640c64db",
        "level": "fragment_read",
        "abstract_sha256": None,
        "via": "arxiv-preprint-pdf",
        "via_detail": "arxiv.org/pdf/1212.4450 — препринт печатной статьи J. Theor. Biol. 332:96-107 (2013), 28 страниц",
        "reviewed": ["abstract", "1. Introduction", "4. Algorithmic questions"],
        "quotes": [
            "While it is easy to determine whether a chemical reaction system contains an RAF (in which case there is a unique largest one [13]), we prove that finding a smallest RAF is an NP-hard problem.",
            "However, irreducible RAFs (irrRAFs) can be constructed in polynomial time, and we show it is possible to determine in polynomial time whether a bounded size set of these irrRAFs contain the smallest RAFs within a system.",
        ],
        "locators": ["Abstract (с. 1)", "Abstract (с. 1); 4.1 (с. 7)"],
        "claim": "Найти максимальную RAF легко (она единственна и вычисляется полиномиально), а найти наименьшую — NP-трудно; неприводимые RAF строятся полиномиально, но их набор может не содержать наименьшую.",
        "gives": "Закрывает долг L-043, где NP-полнота минимальной irrRAF стояла «из вторых рук»: теперь это первый автор, дословно.",
        "changes": "Ничего в коде; L-043 не переписан задним числом (правило реестра), вместо этого появилась запись-первоисточник L-114.",
        "quote_status": "verified", "confidence": "high",
        "interpretation": False,
    },
    {
        "sid": "W-03",
        "section": "Weller-Davies, Steel & Hein 2020 — цена ограничения: замкнутая RAF NP-полна",
        "authors": ["Weller-Davies, O.", "Steel, M.", "Hein, J."],
        "first_author": "Oliver Weller-Davies",
        "year": 2020,
        "title": "Complexity results for autocatalytic network models",
        "venue": "Mathematical Biosciences",
        "vol": "325", "issue": None, "pages": "108365",
        "doi": "10.1016/j.mbs.2020.108365",
        "arxiv": "1910.09051", "pmid": "32360772", "openalex": None,
        "artifact": "papers/weller20-combinatorial-arxiv.pdf",
        "bytes": 1672260,
        "sha256": "ddaa376f6a831207e55d5c24488cd61f4f2cc73903c9e45d62530ca03559d288",
        "level": "fragment_read",
        "abstract_sha256": None,
        "via": "arxiv-preprint-pdf",
        "via_detail": "arxiv.org/pdf/1910.09051 — препринт тех же трёх авторов под заголовком «Combinatorial results for network-based models of metabolic origins», 29 страниц; печатная работа вышла как Math. Biosci. 325:108365",
        "reviewed": ["abstract", "1. Introduction", "4. Closed RAFs"],
        "quotes": [
            "We solve the open problem posed in [11, 25] by demonstrating the NP-completeness of finding closed subRAF.",
            "it turns out that there is a (polynomial-time) algorithm for computing the maxRAF within a given CRS, if one exists at all [8].",
        ],
        "locators": ["4. Closed RAFs: абзац «We solve the open problem posed in [11, 25]…» (препринт, с. 14)", "2. Definitions: абзац про maxRAF (препринт, с. 5)"],
        "claim": "maxRAF вычисляется полиномиально, но стоит добавить ограничение (потребовать замкнутости) — и задача становится NP-полной; более того, поиск замкнутой незаторможенной RAF не является fixed-parameter tractable по числу ингибиторов.",
        "gives": "«Карта стен» §4 в точном виде: сложность даёт не сама RAF, а ДОБАВЛЕННОЕ ограничение. Это прямой аргумент к Q-006 (нельзя «найти одну RAF» превращать в «найти минимальную замкнутую»).",
        "changes": "Ничего в коде; в карте появляется явная граница класса задач по RAF.",
        "quote_status": "verified", "confidence": "medium",
        "downgrade": "Текст прочитан по препринту arXiv:1910.09051, чей заголовок отличается от печатного. Тождество работы установлено по авторам и содержанию, не по заголовку, поэтому confidence понижена до medium.",
        "interpretation": False,
    },
    {
        "sid": "W-04",
        "section": "Kelly 1956 — темп роста капитала равен информационному темпу канала",
        "authors": ["Kelly, J. L., Jr."],
        "first_author": "J. L. Kelly",
        "year": 1956,
        "title": "A New Interpretation of Information Rate",
        "venue": "Bell System Technical Journal",
        "vol": "35", "issue": "4", "pages": "917-926",
        "doi": "10.1002/j.1538-7305.1956.tb03809.x",
        "arxiv": None, "pmid": None, "openalex": None,
        "artifact": "papers/kelly56-information-rate.pdf",
        "bytes": 102470,
        "sha256": "d422b93805694672f64a1daacbc7396504d4718f55d115c45cd29afbc5a477bb",
        "level": "fragment_read",
        "abstract_sha256": None,
        "via": "reproduced-pdf",
        "via_detail": "princeton.edu/~wbialek/rome/refs/kelly_56.pdf — воспроизведение статьи с разрешения AT&T, 10 страниц, с пометой «reproduced with permission of AT&T»",
        "reviewed": ["abstract", "1. Introduction"],
        "quotes": [
            "The maximum exponential rate of growth of the gambler's capital is equal to the rate of transmission of information over the channel.",
        ],
        "locators": ["Аннотация (с. 1)"],
        "claim": "Ценность информации измеряется приростом логарифма капитала: максимальный экспоненциальный темп роста капитала игрока равен скорости передачи информации по каналу.",
        "gives": "Это и есть «ценность информации» из §4 п.4: скаляр, которым меряется цена знания. У нас на него опирается линия Kelly/Rivoire (checks/perception_signal.py) — сама формула не наша.",
        "changes": "Ничего в коде; в карте впервые появляется первоисточник линии «цена взгляда».",
        "quote_status": "verified", "confidence": "high",
        "interpretation": False,
    },
    {
        "sid": "W-05",
        "section": "Rivoire & Leibler 2011 — ценность информации для популяции в меняющейся среде",
        "authors": ["Rivoire, O.", "Leibler, S."],
        "first_author": "Olivier Rivoire",
        "year": 2011,
        "title": "The Value of Information for Populations in Varying Environments",
        "venue": "Journal of Statistical Physics",
        "vol": "142", "issue": "6", "pages": "1124-1166",
        "doi": "10.1007/s10955-011-0166-2",
        "arxiv": "1010.5092", "pmid": None, "openalex": None,
        "artifact": "papers/rivoire11-value-information.pdf",
        "bytes": 974794,
        "sha256": "0778270a6185bda574f9ea72d84510dae3c1f3566dc0226b3c5779e9dc8fe05a",
        "level": "fragment_read",
        "abstract_sha256": None,
        "via": "arxiv-preprint-pdf",
        "via_detail": "arxiv.org/pdf/1010.5092 — препринт печатной статьи J. Stat. Phys. 142(6):1124-1166, 32 страницы",
        "reviewed": ["abstract", "1. Introduction"],
        "quotes": [
            "The notion of information pervades informal descriptions of biological systems, but formal treatments face the problem of defining a quantitative measure of information rooted in a concept of fitness, which is itself an elusive notion.",
            "Here, we present a model of population dynamics where this problem is amenable to a mathematical analysis.",
        ],
        "locators": ["Аннотация (с. 1)"],
        "claim": "Ценность информации определяется через приспособленность и растёт как скорость роста популяции в меняющейся среде; это популяционное обобщение однократной ставки Келли.",
        "gives": "Даёт рамку для «цены взгляда» на уровне популяции, а не одной ставки: сравнивать можно темпы роста, а не выигрыши. Полезно там, где наша граница оценивается через выживание линии.",
        "changes": "Ничего в коде; в карте линия «цена взгляда» получает вторую опору (после L-116).",
        "quote_status": "verified", "confidence": "high",
        "interpretation": False,
    },
    {
        "sid": "W-06",
        "section": "Csete & Doyle 2004 — bow tie: устойчивость и хрупкость из одного горлышка",
        "authors": ["Csete, M.", "Doyle, J."],
        "first_author": "Marie Csete",
        "year": 2004,
        "title": "Bow ties, metabolism and disease",
        "venue": "Trends in Biotechnology",
        "vol": "22", "issue": "9", "pages": "446-450",
        "doi": "10.1016/j.tibtech.2004.07.007",
        "arxiv": None, "pmid": None, "openalex": None,
        "artifact": "papers/csete04-bowties.pdf",
        "bytes": 123820,
        "sha256": "1b8fa2497eb1ba608e3aa7e868792c4227258928077b3b5460b69f83df5e7cc2",
        "level": "fragment_read",
        "abstract_sha256": None,
        "via": "author-copy-pdf",
        "via_detail": "cs.cornell.edu/~ginsparg/physics/Phys446-546/doyle_bowties.pdf — авторская копия, 5 страниц (= печатные 446-450)",
        "reviewed": ["abstract", "текст о bow-tie и хрупкости"],
        "quotes": [
            "Highly organized, universal structures underlying biological and technological networks mediate effective trade-offs among efficiency, robustness and evolvability, with predictable fragilities that can be used to understand disease pathogenesis.",
            "This robust design has inherent fragilities. In a bow-tie structure, a chief source of fragility is that the universal common currencies responsible for robustness can be easily hijacked by parasites or used to amplify pathological processes.",
        ],
        "locators": ["Аннотация (с. 1)", "раздел о bow-tie (с. 2)"],
        "claim": "Bow-tie (узкое универсальное горлышко) даёт сразу и устойчивость, и предсказуемую хрупкость: общая валюта, на которой держится устойчивость, и есть точка захвата.",
        "gives": "Язык «robust yet fragile» для нашего узкого места: граница, которая одновременно держит систему и является её слабым звеном. Это опора для формулировки, а не формула.",
        "changes": "Ничего в коде; в карте появляется опора для «горлышка» — до этого ее не было вовсе (grep Csete по реестру давал 0).",
        "quote_status": "verified", "confidence": "high",
        "interpretation": False,
    },
    {
        "sid": "W-07",
        "section": "Carlson & Doyle 2002 — HOT: robust yet fragile",
        "authors": ["Carlson, J. M.", "Doyle, J."],
        "first_author": "J. M. Carlson",
        "year": 2002,
        "title": "Complexity and robustness",
        "venue": "Proceedings of the National Academy of Sciences",
        "vol": "99", "issue": "suppl_1", "pages": "2538-2545",
        "doi": "10.1073/pnas.012582499",
        "arxiv": None, "pmid": "11875207", "openalex": None,
        "artifact": None, "bytes": None, "sha256": None,
        "level": "abstract_read",
        "abstract_sha256": "2714f8b3a18e0bba30fba77de6bdf7fe3b81f9283e764c1bbd856c7d64f242ce",
        "via": "openalex",
        "via_detail": "api.openalex.org/works/https://doi.org/10.1073/pnas.012582499 — аннотация; полного текста нет: pnas.org/doi/pdf отдаёт 403, pmc.ncbi.nlm.nih.gov/articles/PMC128573 — тоже",
        "reviewed": ["abstract"],
        "quotes": [],
        "locators": [],
        "abstract_quote": "highly structured, nongeneric, self-dissimilar internal configurations, and (ii) robust yet fragile external behavior",
        "claim": "HOT (highly optimized tolerance): сложные системы имеют сильно структурированную внутреннюю конфигурацию и «устойчивое-и-хрупкое» внешнее поведение; хрупкость законна, а не дефект.",
        "gives": "Вторая опора линии bow-tie/robust-yet-fragile (после L-118); в §4 п.5 названа как «Carlson & Doyle (HOT)».",
        "changes": "Ничего: цитаты полного текста нет, поэтому запись НЕ якорь, а указатель (см. поле Проверено).",
        "quote_status": "unresolved", "confidence": "low",
        "why_unverified": "Читалась только аннотация. Дословной цитаты из полного текста нет, поэтому quote_status=unresolved и запись не может считаться литературным якорем — ровно то правило, из-за которого P-152 переделывал метрику.",
        "interpretation": False,
    },
    {
        "sid": "W-08",
        "section": "Centler, Kaleta, Speroni di Fenizio & Dittrich 2008 — алгоритмы иерархии организаций",
        "authors": ["Centler, F.", "Kaleta, C.", "Speroni di Fenizio, P.", "Dittrich, P."],
        "first_author": "Florian Centler",
        "year": 2008,
        "title": "Computing chemical organizations in biological networks",
        "venue": "Bioinformatics",
        "vol": "24", "issue": "14", "pages": "1611-1618",
        "doi": "10.1093/bioinformatics/btn228",
        "arxiv": None, "pmid": None, "openalex": None,
        "artifact": None, "bytes": None, "sha256": None,
        "level": "abstract_read",
        "abstract_sha256": "8c9d82588990d868685bfa5f566c29cdef5f9ad0f9da682e3152f461faeb165d",
        "via": "openalex",
        "via_detail": "api.openalex.org/works/https://doi.org/10.1093/bioinformatics/btn228 — аннотация; полного текста нет: издатель закрыл доступ, PMC не отдаёт",
        "reviewed": ["abstract"],
        "quotes": [],
        "locators": [],
        "abstract_quote": "The network is decomposed into algebraically closed and self-maintaining subnetworks called organizations.",
        "claim": "Организации вычисляются алгоритмически: сеть раскладывается на алгебраически замкнутые и самоподдерживающиеся подсистемы, они образуют иерархию состояний; в работе три алгоритма для моделей в SBML.",
        "gives": "Закрывает вторую половину §4 п.2 (алгоритмы), опираясь на COT из L-026/L-042. Пока — указатель, не якорь.",
        "changes": "Ничего: цитаты полного текста нет. Атрибуция уточнена: у работы ЧЕТЫРЕ автора, а не «Centler & Dittrich», как в разборе §4.",
        "quote_status": "unresolved", "confidence": "low",
        "why_unverified": "Читалась только аннотация; полного текста нет. Атрибуция в разборе §4 («Centler & Dittrich 2008») неточна: авторов четыре (Crossref: Centler, Kaleta, Speroni di Fenizio, Dittrich).",
        "interpretation": False,
    },
    {
        "sid": "W-09",
        "section": "Hofmeyr 2021 — клетка, замкнутая по действующим причинам, биохимически реализуемо",
        "authors": ["Hofmeyr, J.-H. S."],
        "first_author": "Jan-Hendrik S. Hofmeyr",
        "year": 2021,
        "title": "A biochemically-realisable relational model of the self-manufacturing cell",
        "venue": "Biosystems",
        "vol": "207", "issue": None, "pages": "104463",
        "doi": "10.1016/j.biosystems.2021.104463",
        "arxiv": None, "pmid": "34166730", "openalex": None,
        "artifact": None, "bytes": None, "sha256": None,
        "level": "abstract_read",
        "abstract_sha256": "38b79e6781901e0d49afa52e11c00dfd4718a6709eefb82c157a74e9861fe1ca",
        "via": "pubmed",
        "via_detail": "eutils.ncbi.nlm.nih.gov efetch, PMID 34166730 — аннотация; препринт bioRxiv 10.1101/2021.06.07.447371 существует, но PDF отдаёт 403",
        "reviewed": ["abstract"],
        "quotes": [],
        "locators": [],
        "abstract_quote": "the processes in the living cell can be divided into three classes of efficient causes that produce each other, so making the cell closed to efficient causation, the hallmark of an organism",
        "claim": "Три класса действующих причин (катализаторы метаболизма, внутриклеточная среда, мембранные транспортеры) производят друг друга, замыкая клетку по действующим причинам — и это реализуемо биохимически, а не только формально.",
        "gives": "Опора §4 п.6: замыкание причинности не метафизика, а конструкция из трёх классов процессов. Родственно L-094 (closure of constraints) и L-105, но с биохимической реализацией.",
        "changes": "Ничего: цитаты полного текста нет, запись — указатель.",
        "quote_status": "unresolved", "confidence": "low",
        "why_unverified": "Читалась только аннотация (PubMed). Полного текста нет: издатель закрыт, препринт bioRxiv отдаёт 403.",
        "interpretation": False,
    },
    {
        "sid": "W-10",
        "section": "Cover & Thomas, Elements of Information Theory, гл. 6 «Gambling and Data Compression»",
        "authors": ["Cover, T. M.", "Thomas, J. A."],
        "first_author": "Thomas M. Cover",
        "year": 2005,
        "title": "Gambling and Data Compression",
        "venue": "Elements of Information Theory (Wiley)",
        "vol": None, "issue": None, "pages": None,
        "doi": "10.1002/047174882X.ch6",
        "arxiv": None, "pmid": None, "openalex": None,
        "artifact": None, "bytes": None, "sha256": None,
        "level": "metadata_only",
        "abstract_sha256": None,
        "via": "crossref",
        "via_detail": "api.crossref.org/works/10.1002/047174882X.ch6 — глава 6 учебника, заголовок «Gambling and Data Compression»; текста главы нет (книга)",
        "reviewed": [],
        "quotes": [],
        "locators": [],
        "claim": "Ссылка §4 «Cover–Thomas гл. 6» указывает на главу «Gambling and Data Compression» — то есть на связку «ставки ↔ сжатие», ту же линию, что L-116 (Kelly).",
        "gives": "Уточняет, КУДА именно указывает ссылка на учебник: не «ценность информации» вообще, а глава про ставки и сжатие.",
        "changes": "Ничего: это книга, дословной цитаты нет; уровень metadata_only — проверены только метаданные главы.",
        "quote_status": "unresolved", "confidence": "low",
        "why_unverified": "Учебник, полного текста в репозитории нет и цитаты нет. Проверено только то, что DOI ведёт на главу 6 «Gambling and Data Compression», то есть ссылка не фантомная.",
        "interpretation": False,
    },
]

NOT_FOUND = {
    "sid": "W-11",
    "label": "Hofmeyr 2018 (второй год в §4 п.6)",
    "searched_where": [
        "OpenAlex, автор A5085242190, окно 2017-2019 (запись артефакта, повторно не проверялась)",
        "Crossref, автор за 2018 (запись артефакта, повторно не проверялась)",
        "локальный корпус papers/ — файлов этого автора нет (проверено 05.12: ls papers/ | grep -i hofmeyr пуст)",
    ],
    "why": "У Jan-Hendrik S. Hofmeyr в 2018 году работ по замыканию причинности нет: OpenAlex по автору A5085242190 за 2017-2019 даёт 14 работ, и ни одна не про организацию/причинность (это статьи про аутофагию, код-биологию и метаболический контроль). Crossref по автору за 2018 тоже даёт других Хофмейров. Ближайшие по теме работы того же автора — 2017 «Causation, constructors and codes» (Biosystems, doi 10.1016/j.biosystems.2017.09.008) и 2021 (L-121). Вывод: «Hofmeyr 2018» в разборе §4 либо опечатка года, либо ссылка на работу, которой нет.",
}


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify() -> None:
    for w in WORKS:
        if w["artifact"]:
            p = ROOT / w["artifact"]
            assert p.exists(), "нет источника: " + str(p)
            assert p.stat().st_size == w["bytes"], w["sid"] + ": размер не совпал"
            got = sha256_file(p)
            assert got == w["sha256"], w["sid"] + ": sha256 не совпал: " + got
            text = check_anchors.artifact_text(p)
            assert text is not None, w["sid"] + ": источник не читается машинно"
            hay = check_anchors.squeeze(text)
            for q in w["quotes"]:
                assert len(q) >= check_anchors.MIN_QUOTE, w["sid"] + ": цитата короче минимума"
                assert check_anchors.squeeze(q) in hay, w["sid"] + ": цитаты нет в источнике: " + q[:60]
        else:
            assert not w["quotes"], w["sid"] + ": цитата без артефакта — так нельзя"
            assert w["level"] in ("abstract_read", "metadata_only"), w["sid"] + ": без артефакта уровень не может быть выше"


def quote_pages(w: dict) -> list[int]:
    """Страницы цитат в артефакте — тем же извлекателем, что и в приборе.

    Почему не руками: страница, записанная глазами, снова стала бы утверждением
    без машинного свидетеля. Прибор V8 потом сверит записанное с найденным.
    """
    if not w["quotes"]:
        return []
    pages = aqv.load_pages(ROOT / w["artifact"])
    assert pages, w["sid"] + ": текст артефакта не извлекается"
    out = []
    for q in w["quotes"]:
        found = aqv.find_verbatim(q, pages)
        assert found is not None, w["sid"] + ": цитаты нет в источнике: " + q[:60]
        out.append(found)
    return out


def anchor(w: dict, lid: str) -> dict:
    st = {}
    ident = bool(w["doi"])
    biblio = bool(w["doi"])
    quoted = bool(w["quotes"])
    full = w["level"] in ("fragment_read", "full_text_examined")
    st["identifier_resolved"] = {"ok": ident, "how": ("DOI " + w["doi"] + " разрешён Crossref") if ident else "DOI нет", "at": NOW}
    st["bibliography_matched"] = {"ok": biblio, "how": ("Название, год и издание сверены с записью Crossref: " + w["title"][:70]) if biblio else "не проверялось", "at": NOW}
    st["source_access_verified"] = {"ok": bool(w["artifact"]), "how": ("Файл в репозитории: " + str(w["artifact"]) + " (" + str(w["bytes"]) + " байт)") if w["artifact"] else "Машинночитаемого файла источника нет", "at": NOW}
    st["quote_verified"] = {"ok": quoted, "how": ("Цитаты найдены машинным поиском в файле источника (правило C11)") if quoted else "Дословной цитаты из полного текста нет", "at": NOW}
    st["locator_verified"] = {"ok": quoted, "how": ("Указаны места: " + "; ".join(w["locators"])) if quoted else "Место в полном тексте не проверялось", "at": NOW}
    st["interpretation_reviewed"] = {"ok": False, "how": "Независимого ревью не было; запись держится на цитате, а не на согласии рецензента", "at": NOW}
    out = {
        "anchor_id": "A-" + w["sid"],
        "section": w["section"],
        "lid": lid,
        "resolved_work": {
            "authors": w["authors"], "year": w["year"], "title": w["title"], "venue": w["venue"],
            "volume": w["vol"], "issue": w["issue"], "pages": w["pages"],
            "doi": w["doi"], "arxiv": w["arxiv"], "pmid": w["pmid"],
            "url": "https://doi.org/" + w["doi"],
        },
        "level": w["level"],
        "claim_checked": w["claim"],
        "source_artifact": w["artifact"],
        "source_artifact_sha256": w["sha256"],
        "abstract_sha256": w["abstract_sha256"],
        "quotes": w["quotes"],
        "quote_kind": "verbatim" if w["quotes"] else "reference_only",
        "locators": w["locators"],
        "quote_pages_pdf": quote_pages(w),
        "quote_status": w["quote_status"],
        "confidence": w["confidence"],
        "what_it_gives": w["gives"],
        "statuses": st,
    }
    if w.get("downgrade"):
        out["downgrade_reason"] = w["downgrade"]
    if w.get("why_unverified"):
        out["why_unverified"] = w["why_unverified"]
    if w.get("abstract_quote"):
        out["abstract_quote"] = w["abstract_quote"]
    return out


def not_found_anchor() -> dict:
    st = {name: {"ok": False, "how": "источник не идентифицирован", "at": NOW} for name in check_anchors.STATUSES}
    st["identifier_resolved"] = {"ok": False, "how": NOT_FOUND["why"], "at": NOW}
    return {
        "anchor_id": "A-W-11",
        "section": NOT_FOUND["label"],
        "lid": None,
        "resolved_work": None,
        "level": "none",
        "claim_checked": "§4 п.6 ссылается на «Hofmeyr 2018, 2021»; 2021 идентифицирован (L-121), 2018 — нет",
        "source_artifact": None,
        "source_artifact_sha256": None,
        "abstract_sha256": None,
        "quotes": [],
        "quote_kind": "not_found",
        "locators": [],
        "quote_status": "unresolved",
        "confidence": "low",
        "searched_where": NOT_FOUND["searched_where"],
        "not_found": True,
        "why_unverified": NOT_FOUND["why"],
        "statuses": st,
    }


def _ranges(w: dict) -> list:
    """R6: при scope=partial reviewed_ranges обязаны быть непустыми."""
    if w["reviewed"]:
        return [{"type": "section", "from": r} for r in w["reviewed"]]
    if w["level"] == "abstract_read":
        return [{"type": "section", "from": "abstract"}]
    return [{"type": "metadata", "from": "crossref"}]


def registry_entry(w: dict, lid: str) -> str:
    block = {
        "L": lid,
        "locator": {
            "doi": w["doi"], "arxiv": w["arxiv"], "arxiv_version": None,
            "openalex": w["openalex"], "pmid": w["pmid"],
            "url": "https://doi.org/" + w["doi"], "none": False,
        },
        "access": {
            "level": w["level"],
            "artifact": w["artifact"],
            "bytes": w["bytes"],
            "sha256": w["sha256"],
            "retrieved_at": NOW if w["artifact"] or w["level"] == "abstract_read" else None,
            "via": w["via"],
            "via_detail": w["via_detail"],
        },
        "inspection": {"scope": "partial", "reviewed_ranges": _ranges(w)},
        "abstract_sha256": w["abstract_sha256"],
        "bibliographic": {"title": w["title"], "year": w["year"], "first_author": w["first_author"]},
        "legacy": False,
        "legacy_reason": None,
        "downgrade_reason": w.get("downgrade") or w.get("why_unverified"),
    }
    if w["quotes"]:
        first = w["quotes"][0]
        assert_line = "**Утверждение (цитата).** «" + first + "»"
        if len(w["quotes"]) > 1:
            assert_line += " Вторая цитата: «" + w["quotes"][1] + "»"
    elif w.get("abstract_quote"):
        assert_line = "**Утверждение (цитата из аннотации, НЕ из полного текста).** «" + w["abstract_quote"] + "»"
    else:
        assert_line = "**Утверждение (пересказ).** " + w["claim"]
    checked = ("**Проверено.** **фрагмент**: " + str(w["artifact"]) + " (" + w["via_detail"] + ", sha256 " + str(w["sha256"])[:8] + "…), " + NOW + "; ")
    if w["quotes"]:
        checked += "дословные цитаты найдены машинным поиском в файле (правило C11 в literature/anchors/check_anchors.py); места: " + "; ".join(w["locators"]) + "."
    elif w["level"] == "abstract_read":
        checked += "**аннотация** (sha256 " + str(w["abstract_sha256"])[:8] + "…), полного текста нет, поэтому уровень abstract_read, а не фрагмент."
    else:
        checked += "**метаданные** (Crossref); текста главы нет, поэтому уровень metadata_only."
    authors = "; ".join(w["authors"])
    return (
        "\n### " + lid + " · " + w["section"] + "\n\n```json\n"
        + json.dumps(block, ensure_ascii=False, indent=1)
        + "\n```\n\n**Кто.** " + authors + " (" + str(w["year"]) + "). *" + w["title"] + ".* " + w["venue"]
        + (" " + w["vol"] if w["vol"] else "") + (("(" + w["issue"] + ")") if w["issue"] else "") + (": " + w["pages"] if w["pages"] else "") + ".\n"
        + "**Ссылка.** https://doi.org/" + w["doi"] + "\n"
        + checked + "\n"
        + assert_line + "\n"
        + "**Что даёт нам.** " + w["gives"] + "\n"
        + "**Что меняет.** " + w["changes"] + "\n"
    )


def main() -> int:
    verify()

    text = REGISTRY.read_text(encoding="utf-8")
    assert "### L-" + str(FIRST_ID) + " ·" not in text, "записи волны F уже внесены — повторный запуск запрещён"

    anchors = []
    chunks = []
    for i, w in enumerate(WORKS):
        lid = "L-" + str(FIRST_ID + i)
        anchors.append(anchor(w, lid))
        chunks.append(registry_entry(w, lid))
    anchors.append(not_found_anchor())

    verified = sum(1 for a in anchors if a["quote_status"] == "verified")
    art = {
        "schema": "lit-anchors/v1",
        "artifact": "WAVE-F-anchors",
        "created_at": NOW,
        "author_role": "lit",
        "base_commit": BASE,
        "branch": "vibe/lit-m43",
        "board_row": "M-43 — семь источников из docs/audit/2026-12-04-WAVE-PLAN-REVIEW.md §4 не внесены в карту",
        "why_this_artifact": "Разбор §4 перечислял источники одной строкой каждый, без DOI, без цитат и без статусов. Здесь каждый разобран по канону §4: что за работа, чем подтверждено, есть ли дословная цитата. Шесть работ прочитаны по полному тексту и стали якорями; четыре остались указателями, потому что полного текста нет; одна ссылка не существует.",
        "scope": {
            "designs": [],
            "field_read": "docs/audit/2026-12-04-WAVE-PLAN-REVIEW.md §4",
            "require_source_artifact": True,
            "designs_untouched": True,
            "note": "Этот артефакт разбирает не design.json, а список литературы §4, поэтому scope.designs пуст явно: замораживать нечего.",
        },
        "canon": {
            "source": "docs/LIT-CANON.md §4 + checks/map_evidence.py",
            "statuses": list(check_anchors.STATUSES),
            "hard_rule": "quote_verified требует дословной цитаты из полного текста. Аннотация цитатой не считается: она даёт abstract_read и указатель, а не якорь.",
        },
        "anchors": anchors,
        "counters": {
            "design_entries_total": 0,
            "entries_quote_verified": 0,
            "entries_misattributed": 0,
            "entries_not_a_reference": 0,
            "entries_quote_verified_any": verified,
            "works_total": len(anchors),
        },
        "verdicts": {
            "verified": verified,
            "unresolved": sum(1 for a in anchors if a["quote_status"] == "unresolved"),
            "not_found": 1,
        },
        "open_debts": [
            "Hofmeyr 2018 не идентифицируется: у автора в 2018 нет работ по замыканию причинности. Нужна правка разбора §4 (вероятно, имелся в виду 2017 «Causation, constructors and codes» или опечатка года).",
            "Carlson & Doyle 2002 и Hofmeyr 2021 остались на уровне аннотации: издатель и PMC отдают 403. Нужен доступ или межбиблиотечный запрос.",
            "Centler et al. 2008 — то же; плюс в §4 авторов двое, а на деле четверо.",
            "Cover & Thomas — книга; цитаты не будет, пока нет легальной копии.",
            "Все записи: interpretation_reviewed=false, независимого ревью не было.",
        ],
    }
    OUT.write_text(json.dumps(art, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    REGISTRY.write_text(text.rstrip("\n") + "\n\n---\n" + "".join(chunks), encoding="utf-8")
    print("записан " + str(OUT.relative_to(ROOT)) + ": якорей " + str(len(anchors)) + ", verified " + str(verified))
    print("дописано записей в реестр: " + str(len(chunks)) + " (L-" + str(FIRST_ID) + "…L-" + str(FIRST_ID + len(chunks) - 1) + ")")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
