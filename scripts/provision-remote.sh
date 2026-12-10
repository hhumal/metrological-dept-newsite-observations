#!/usr/bin/env bash
set -euo pipefail

# One-shot VPS provisioning run from the local machine (Git Bash).
# Requires: ssh/scp, gh authenticated with admin on the repository.
#
# Usage:
#   KEY_PATH=New_VPS/id_rsa bash scripts/provision-remote.sh
#
# Stage 1 installs packages, creates the meteo user and generates a deploy key.
# Stage 2 adds that key to GitHub and finishes clone, config, timer and bootstrap.

REPO_SLUG="${REPO_SLUG:-hhumal/metrological-dept-newsite-observations}"
VPS_HOST="${VPS_HOST:-ubuntu@129.80.125.193}"
KEY_PATH="${KEY_PATH:-New_VPS/id_rsa}"
REMOTE_TMP="/tmp/meteo-install.sh"
KEY_TITLE="${KEY_TITLE:-meteo-collector-vps}"

cd "$(dirname "$0")/.."

if [[ ! -f "$KEY_PATH" ]]; then
  echo "missing SSH key: $KEY_PATH (set KEY_PATH)" >&2
  exit 1
fi

SSH=(ssh -i "$KEY_PATH" -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new "$VPS_HOST")
SCP=(scp -i "$KEY_PATH" -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new)

echo "1/4 copying installer to $VPS_HOST"
"${SCP[@]}" scripts/install.sh "$VPS_HOST:$REMOTE_TMP"

echo "2/4 first pass: packages, user and deploy key (stops before the key exists on GitHub)"
"${SSH[@]}" "sudo NONINTERACTIVE=1 bash $REMOTE_TMP" || true

echo "3/4 adding the deploy key to GitHub"
"${SSH[@]}" "sudo cat /home/ubuntu/.ssh/meteo_observations_deploy.pub" > /tmp/meteo_deploy.pub
gh repo deploy-key add /tmp/meteo_deploy.pub -R "$REPO_SLUG" --title "$KEY_TITLE" --allow-write \
  || echo "deploy key not added (already present?); continuing"
rm -f /tmp/meteo_deploy.pub

echo "4/4 second pass: clone, config, timer, bootstrap"
"${SSH[@]}" "sudo NONINTERACTIVE=1 bash $REMOTE_TMP"

echo "provisioning complete; check: ssh -i $KEY_PATH $VPS_HOST 'systemctl list-timers meteo-collector.timer'"
