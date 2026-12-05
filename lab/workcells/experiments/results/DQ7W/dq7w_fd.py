# dq7w_fd.py — DQ7W governed driver (engine run_dq7w_fd1), v2.
# Вторая независимая реализация c_eig: точный спектр FD2-схемы после
# gauge-transform phi = exp(-mu*x/(2D))*psi (убирает член первой
# производной, задача самосопряженная):
#   psi'' = -kappa * psi,  kappa_j^FD = 4/dx^2 * sin^2(j*pi/(2*(n+1)))
#   lambda_1 = mu^2/(4D) + D*kappa_1^FD,  c = p^2 * lambda_1.
# Метод — замкнутая FD2-спектральная формула (не сборка матрицы и не
# вызов eigensolver); независимость от первой реализации — другой
# базис/дискретизация (FD2 vs замкнутая формула/recon и Chebyshev-коллокация DQ7X).
# Входные параметры (mu_eff, var_eff, B, p) — из замороженного recon-артефакта
# D-Q7P; независимость относится к МЕТОДУ дискретизации, не к физическим данным.
# Использование:
#   python3 dq7w_fd.py '<rows-json>' [out.jsonl]   — governed прогон
#   python3 dq7w_fd.py pred [out.jsonl]           — строки из predictions_dq7W.json
import json, math, os, sys, time

PIPE = os.path.dirname(os.path.abspath(__file__))
RECON = "/root/marfagenez/lab/workcells/experiments/results/DQ7P/recon_2166.json"
PRED = os.path.join(PIPE, "predictions_dq7W.json")
OUT = os.path.join(PIPE, "dq7w_points.jsonl")
P = 0.01
A_W = math.log(0.4); B_W = math.log(6.0)
L0 = B_W - A_W

def lambda1_fd(Dif, mu, a, b, n):
    """Principal lambda_1 по точному FD2-спектру после gauge-transform.
    Возвращает (lam1, kappa1_fd)."""
    L = b - a
    dx = L / (n + 1)
    kap = 4.0 / dx**2 * math.sin(math.pi / (2.0 * (n + 1))) ** 2
    lam = mu * mu / (4.0 * Dif) + Dif * kap
    return lam, kap

def c_eig_fd(gb, n, recon=None):
    r = (recon if recon is not None else json.load(open(RECON)))[str(gb)]
    mu, var = r["mu_eff"], r["var_eff"]
    D = var / 2.0
    lam, kap = lambda1_fd(D, mu, A_W, B_W, n)
    return P * P * lam, lam, kap

def load_rows(arg):
    if arg == "pred":
        pred = json.load(open(PRED))
        return [{"gb": r["gb"], "n": int(r["n_fd"]), "label": r["label"]}
                for r in pred["rows"]]
    return json.loads(arg)

def emit(rec, out_path):
    rec["ts"] = time.strftime("%H:%M:%S")
    rec["engine"] = "run_dq7w_fd1"
    with open(out_path, "a") as f:
        f.write(json.dumps(rec) + "\n"); f.flush()
    print(json.dumps(rec), flush=True)

def main():
    recon = json.load(open(RECON))
    rows = load_rows(sys.argv[1]) if len(sys.argv) > 1 else []
    out_path = sys.argv[2] if len(sys.argv) > 2 else OUT
    if not rows:
        print("no rows"); return 2
    for row in rows:
        gb, n, label = row["gb"], int(row["n"]), row.get("label", "")
        c_fd, lam, kap = c_eig_fd(gb, n, recon)
        r = recon[str(gb)]
        c_an = r["c_eig"]  # принятое значение таблицы — не пересчёт формулой
        emit(dict(kind="point", gb=gb, n=n, label=label,
                  c_indep=c_fd, lam1=lam, kappa1_fd=kap,
                  c_eig_accepted=c_an,
                  rel_dev=(c_fd - c_an) / c_an), out_path)

if __name__ == "__main__":
    main()
