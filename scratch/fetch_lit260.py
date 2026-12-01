import urllib.request, re, time, os

SCR = "/root/marfagenez/scratch"
PMCS = ["PMC4160344","PMC3144403","PMC4145801","PMC3207292",
        "PMC3542802","PMC4349457","PMC4107277","PMC2064049",
        "PMC2064054","PMC2697330","PMC2592830","PMC8486751",
        "PMC5371998","PMC2722248","PMC6194107"]

def fetch(pmc):
    url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id={pmc[3:]}&retmode=xml"
    req = urllib.request.Request(url, headers={"User-Agent":"lit-agent/1.0"})
    xml = urllib.request.urlopen(req, timeout=90).read().decode("utf-8","replace")
    if "<article" not in xml and len(xml) < 5000:
        return None, len(xml)
    txt = re.sub(r"<[^>]+>", " ", xml)
    txt = re.sub(r"\s+", " ", txt)
    if len(txt) < 20000:
        return None, len(txt)
    open(os.path.join(SCR, pmc+".txt"), "w", encoding="utf-8").write(txt)
    return len(txt), len(txt)

for pmc in PMCS:
    out = os.path.join(SCR, pmc+".txt")
    if os.path.exists(out) and os.path.getsize(out) > 20000:
        print(pmc, "skip"); continue
    try:
        n, info = fetch(pmc)
        print(pmc, n if n else "FAIL", info)
    except Exception as e:
        print(pmc, "FAIL", e)
    time.sleep(0.8)
print("DONE")
