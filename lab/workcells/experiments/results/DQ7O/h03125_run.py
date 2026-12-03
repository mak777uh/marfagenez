# post-hoc follow-up of D-Q7o O1 (border FAIL at gb=0.2): one refinement point
# h=0.00003125, same frozen method (rate_H from atlas_run.py), delta=0.001, p=0.01.
# POST-HOC: started AFTER verdicts_dq7o.json; will be reported as post-hoc refinement,
# not as confirmatory. Goal: does |c(h=0.00003125) - c(h=0.0000625)|/c(h=0.0000625) <= 5%?
import json, sys, time
sys.path.insert(0, '/root/exper-work/dq7o')
from atlas_run import rate_H
t0 = time.time()
print('START h=0.00003125 gb=0.2', flush=True)
r = rate_H(0.01, 0.2, 0.001, 0.00003125)
r['c'] = r.get('H', float('nan')) * 1e-4 if 'H' in r else None
r['posthoc'] = True
r['note'] = 'D-Q7o O1 border refinement, gb=0.2 only, started after verdicts frozen'
r['wall_total_s'] = round(time.time() - t0, 1)
with open('/root/exper-work/dq7p/h03125_result.json', 'w') as f:
    json.dump(r, f, indent=2)
print('RESULT', json.dumps(r), flush=True)
