#!/usr/bin/env python3
# DOI-audit helper: fetch OpenAlex abstract for a DOI, load atoms for a DOI group,
# score quote/claim matches. For audit waves.
import json, re, sys, urllib.request, time

def norm(s):
    s = s.lower()
    s = re.sub(r"[^a-z0-9а-яё]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def oa_abstract(doi):
    url = "https://api.openalex.org/works/https://doi.org/" + urllib.parse.quote(doi, safe="")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "lit-audit/1.0 (mailto:lit@example.org)"})
        w = json.load(urllib.request.urlopen(req, timeout=30))
    except Exception as e:
        return None, str(e)
    inv = w.get("abstract_inverted_index")
    if not inv:
        return None, "no abstract"
    pos = {}
    for word, idxs in inv.items():
        for i in idxs:
            pos[i] = word
    return " ".join(pos[i] for i in sorted(pos)), w.get("display_name","")

def load_atoms(doi):
    out = []
    for line in open("literature/map/atoms.jsonl", encoding="utf-8"):
        line = line.strip()
        if not line: continue
        a = json.loads(line)
        for w in a.get("works", []):
            if (w.get("doi") or "").lower() == doi.lower():
                out.append((a, w))
    return out

def check_quote(quote, text):
    if not quote: return "no-quote"
    n_q, n_t = norm(quote), norm(text)
    if n_q and n_q in n_t: return "exact"
    # word-overlap: fraction of quote words present contiguously-ish
    qw = n_q.split()
    tw = n_t.split()
    if not qw: return "empty"
    hits = sum(1 for i in range(len(tw)-len(qw)+1) if tw[i:i+len(qw)]==qw)
    if hits: return "exact-norm"
    # longest common substring of words
    best=0
    for L in range(len(qw),3,-1):
        for i in range(len(qw)-L+1):
            frag=" ".join(qw[i:i+L])
            if frag in n_t:
                return "partial-%d/%d" % (L, len(qw))
    return "MISS"

if __name__ == "__main__":
    doi = sys.argv[1]
    abs_, title = oa_abstract(doi)
    print("DOI:", doi)
    print("TITLE:", title)
    if abs_ is None:
        print("ABSTRACT: NONE", title)
    else:
        print("ABSTRACT:", abs_[:1200])
    print("--- atoms ---")
    for a, w in load_atoms(doi):
        print(a["atom"], "| access:", w.get("access"), "| locator:", w.get("locator"))
        print("  STMT:", a["statement"][:200])
        q = w.get("quote")
        if q:
            print("  QUOTE:", q[:250])
            if abs_: print("  MATCH:", check_quote(q, (title or "") + " " + abs_))
