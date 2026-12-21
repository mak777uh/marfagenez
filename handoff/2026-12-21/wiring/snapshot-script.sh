#!/bin/bash
# Read-only snapshot of the current WSL worktree for the owner-authorized handoff.
# Writes only beneath /mnt/c/111/wsl-bridge/handoff-20261221; never writes the repo.
export GIT_OPTIONAL_LOCKS=0
cd /root/marfagenez || exit 1
OUT=/mnt/c/111/wsl-bridge/handoff-20261221
mkdir -p "$OUT/wsl"
python3 - <<'PY'
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

root = Path('/root/marfagenez')
out = Path('/mnt/c/111/wsl-bridge/handoff-20261221')
wsl = out / 'wsl'
wsl.mkdir(parents=True, exist_ok=True)

def run(args):
    return subprocess.run(args, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)

head = run(['git', 'rev-parse', 'HEAD'])
status = run(['git', 'status', '--porcelain=v1', '-z', '--untracked-files=all'])
diff = run(['git', 'diff', '--binary', '--no-ext-diff'])
cached = run(['git', 'diff', '--cached', '--binary', '--no-ext-diff'])
(out / 'status.txt').write_bytes(status.stdout + (b'\n--- STDERR ---\n' + status.stderr if status.stderr else b''))
(out / 'worktree.patch').write_bytes(diff.stdout)
(out / 'index.patch').write_bytes(cached.stdout)

entries = []
# Porcelain v1 -z: XY space path NUL; rename entries have a second NUL path.
tokens = status.stdout.split(b'\0')
i = 0
while i < len(tokens):
    token = tokens[i]
    i += 1
    if not token:
        continue
    if len(token) < 4:
        continue
    xy = token[:2].decode('utf-8', 'replace')
    path = token[3:].decode('utf-8', 'surrogateescape')
    original = None
    if 'R' in xy or 'C' in xy:
        if i < len(tokens):
            original = tokens[i].decode('utf-8', 'surrogateescape')
            i += 1
    entries.append({'xy': xy, 'path': path, 'original_path': original})

manifest = {
    'head': head.stdout.decode().strip(),
    'head_rc': head.returncode,
    'status_rc': status.returncode,
    'worktree_diff_rc': diff.returncode,
    'index_diff_rc': cached.returncode,
    'entries': [],
}
for entry in entries:
    rel = entry['path']
    src = root / rel
    item = dict(entry)
    item['exists'] = src.exists()
    item['is_file'] = src.is_file()
    if src.is_file():
        data = src.read_bytes()
        item['size_bytes'] = len(data)
        item['sha256'] = hashlib.sha256(data).hexdigest()
        # Preserve every reported path locally; publication is a separate reviewed step.
        dest = wsl / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        item['snapshot_path'] = str(dest)
    manifest['entries'].append(item)
(out / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
print('HEAD', manifest['head'])
print('ENTRIES', len(entries))
print('FILES', sum(1 for x in manifest['entries'] if x.get('is_file')))
print('BYTES', sum(x.get('size_bytes', 0) for x in manifest['entries']))
print('OUT', str(out))
PY
rc=$?
echo "SNAPSHOT_RC=$rc"
echo '=== 3757 DONE ==='
exit $rc
