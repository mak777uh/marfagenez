import re,sys
pmcs=["PMC4160344","PMC3144403","PMC4145801","PMC3207292","PMC3542802","PMC4349457","PMC4107277","PMC2064049","PMC2064054","PMC2697330","PMC2592830","PMC8486751","PMC5371998","PMC2722248","PMC6194107"]
for pmc in pmcs:
    txt=open(f"/root/wt/lit/scratch/{pmc}.txt",encoding="utf-8",errors="ignore").read()
    parts=re.split(r"(?<=[.!?])\s+",txt)
    sents=[" ".join(s.split()) for s in parts]
    sents=[s for s in sents if 50<=len(s)<=900]
    open(f"/root/wt/lit/scratch/sec_{pmc}.txt","w",encoding="utf-8").write("\n".join(f"{i}. {s}" for i,s in enumerate(sents,1)))
    print(pmc,len(sents))
