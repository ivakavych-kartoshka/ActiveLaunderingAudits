#!/usr/bin/env bash
# Full EC2 campaign. Resumable: each stage skips steps whose outputs exist, and finished
# stages are recorded in outputs/campaign_done.txt. Logs go to outputs/logs/.
# Manual gates: provider rewrites between 'prepare' and 'run'; RQ3 ratings; external baselines.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH=src
mkdir -p outputs/logs
DONE=outputs/campaign_done.txt; touch "$DONE"
python - <<'PY' > outputs/logs/campaign_plan.txt
import yaml
for e in yaml.safe_load(open("configs/ec2/campaign.yaml"))["campaign"]:
    for s in e["stages"]:
        print(e["config"], s)
PY
while read -r cfg stage; do
  key="$cfg $stage"
  if grep -qxF "$key" "$DONE"; then echo "skip $key"; continue; fi
  log="outputs/logs/$(basename "$cfg" .yaml)_${stage}.log"
  echo "run $key -> $log"
  if python scripts/run_experiment.py --config "$cfg" --stage "$stage" >"$log" 2>&1; then
    echo "$key" >> "$DONE"
  else
    echo "stopped at $key (see $log). Provision the missing input and rerun this script."; exit 1
  fi
done < outputs/logs/campaign_plan.txt
echo "campaign complete"
