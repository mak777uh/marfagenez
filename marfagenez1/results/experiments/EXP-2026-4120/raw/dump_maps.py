import numpy as np, cwvia, os, json
OUT="/root/marfagenez/results/experiments/EXP-2026-4120/raw/kernel_maps"
os.makedirs(OUT,exist_ok=True)
idx={}
for rho in [0.0,0.5,1.0,2.0]:
    for N in [64,128,256]:
        m=cwvia.viable_map(N,rho)
        fn=f"viable_rho{str(rho).replace(chr(46),chr(95))}_N{N}.npy"
        np.save(os.path.join(OUT,fn),m)
        idx[fn]=m.shape
        print(fn,m.sum(),flush=True)
json.dump(idx,open(os.path.join(OUT,"index.json"),"w"),indent=1)
print("DONE")
