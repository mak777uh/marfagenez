# POSTHOC interruption record (D-Q7o follow-up point h=0.00003125, gb=0.2)

- Background run started 07:21 (nohup, pid 5628), same frozen method as atlas (rate_H).
- WSL instance restarted ~08:12 (owner/maintenance): the run was killed after ~50 min CPU,
  before the convergence criterion |H1-H2|/H < 1e-6 was reached. No partial output exists
  (rate_H only writes at convergence or maxiter).
- Out-of-sample forecast (posthoc_o3_dq7o.json, sha256 55678fe8e1a8cfa49bb9d53fb3a05e4b62f389bb55f775d801054430dbe75068)
  was frozen BEFORE both the first run and the restart, and stays frozen:
  point 2.459e-7, interval [2.384e-7, 2.610e-7], O1-ext criterion <= 5% vs c(0.2, 0.0000625).
- Restart: from scratch, same method, log appended below.
