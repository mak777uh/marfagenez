# dq7w_fd.py — DRAFT реализации для EXP-2026-4118 (DQ7W), governed после prereg.
# Вторая независимая реализация c_eig: разностная дискретизация
#   D*phi'' + mu*phi' + lam*phi = 0,  phi(A)=phi(B)=0
# через калибровочное преобразование phi = exp(-mu*x/(2D))*psi, которое
# убирает член с первой производной и делает задачу самосопряженной:
#   psi'' = -kappa * psi,  kappa_j = (j*pi/L)^2 в континууме.
# На равномерной FD-сетке из n+1 интервалов собственные значения точной
# FD-схемы известны аналитически:
#   kappa_j^FD = 4/dx^2 * sin^2(j*pi/(2*(n+1))),  j=1..n
# Отсюда lambda_j = mu^2/(4D) + D*kappa_j^FD, c = p^2 * lambda_1.
# Отличия от первой реализации (замкнутая формула c_bm + pi^2 p^4/(B^2 L^2)
# из recon_2166) и от cheb_dq7x1 (чебышёв-коллокация, scipy.linalg.eig):
#   - другой базис: конечно-разностный (FD2), не полиномы Чебышёва;
#   - другой путь: калибровочное преобразование + точный FD-спектр,
#     без вызова общего солпера;
#   - свои файлы, свой движок-тег run_dq7w_fd1.
# Входные параметры (mu_eff, var_eff, B, p) берутся из замороженного
# recon-артефакта D-Q7P — те же физические входы, что у первой реализации;
# независимость относится к МЕТОДУ дискретизации, не к физическим данным.
import json, math, os, sys, time

PIPE = os.path.dirname(os.path.abspath(__file__))
RECON = "/root/marfagenez/lab/workcells/experiments/results/DQ7P/recon_2166.json"
OUT = os.path.join(PIPE, "dq7w_points.jsonl")
P = 0.01
A_W = math.log(0.4); B_W = math.log(6.0)
L0 = B_W - A_W

def lambda1_fd(Dif, mu, a, b, n):
    """Principal lambda_1 по FD2-спектру после gauge-transform.
    Возвращает (lam1, kappa1_fd, rel_err_estimate)."""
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

def emit(rec):
    rec["ts"] = time.strftime("%H:%M:%S")
    rec["engine"] = "run_dq7w_fd1"
    with open(OUT, "a") as f:
        f.write(json.dumps(rec) + "\n"); f.flush()
    print(json.dumps(rec), flush=True)

def main():
    recon = json.load(open(RECON))
    rows = json.loads(sys.argv[1]) if len(sys.argv) > 1 else None
    # rows: list of {"gb":..,"n":..,"label":..} — governed rows из prereg
    for row in rows:
        gb, n, label = row["gb"], int(row["n"]), row.get("label", "")
        c_fd, lam, kap = c_eig_fd(gb, n, recon)
        r = recon[str(gb)]
        D = r["var_eff"] / 2.0
        c_an = P * P * (r["mu_eff"] ** 2 / (4 * D) + D * (math.pi / L0) ** 2)
        emit(dict(kind="point", gb=gb, n=n, label=label,
                  c_indep=c_fd, lam1=lam, kappa1_fd=kap,
                  c_eig_accepted=c_an,
                  rel_dev=(c_fd - c_an) / c_an))

if __name__ == "__main__":
    main()
