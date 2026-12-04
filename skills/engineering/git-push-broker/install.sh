#!/bin/bash
# Installs the git-push broker for agents that Orca starts. Safe to re-run;
# existing policy files are kept, the previous install is moved to a backup.
set -euo pipefail

src="$(cd "$(dirname "$0")" && pwd)"
dest="$HOME/.config/agents/skills/git-push"
conf="$HOME/.config/omac"

echo "1/3 Install files to $dest"
if [ -e "$dest" ]; then
  mkdir -p "$conf/backups"
  backup="$conf/backups/git-push-$(date +%Y%m%d-%H%M%S)"
  mv "$dest" "$backup"
  echo "    previous install moved to $backup"
fi
mkdir -p "$dest"
for f in broker.py bundle_runner.py omac.yaml SKILL.md README.md; do
  install -m 644 "$src/$f" "$dest/$f"
done
install -m 755 "$src/git-bundle-push" "$dest/"

echo "2/3 Write host policy (existing files are kept)"
python3 -I - "$conf" <<'EOF'
import json, os, sys
conf, = sys.argv[1:]
os.makedirs(conf, mode=0o700, exist_ok=True)
path = os.path.join(conf, "git-push-policy.json")
if os.path.exists(path):
    print(f"    kept {path}")
else:
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as out:
        json.dump({"repos": {}}, out, indent=2)
    print(f"    wrote {path} (add one entry per Orca project)")
EOF

echo "3/3 Register the skill with omac"
(cd /tmp && omac register git-push --global --force)

cat <<'DONE'
Done.
Next:
  1. Add one entry per Orca project to ~/.config/omac/git-push-policy.json.
  2. Add this line to each project's Orca setup script and make agents wait for setup:
       python3 -IB ~/.config/agents/skills/git-push/broker.py assign
  3. Restart running agent sessions.
DONE
