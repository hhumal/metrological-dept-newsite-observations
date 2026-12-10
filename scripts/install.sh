#!/usr/bin/env bash
set -euo pipefail

# Provisions a Debian/Ubuntu VPS to run the collector every 10 minutes.
# Inert until run manually on the VPS.

REPO_URL="${REPO_URL:-git@github.com:hhumal/metrological-dept-newsite-observations.git}"
INSTALL_DIR="${INSTALL_DIR:-/home/ubuntu/meteo-observations-archive}"
SERVICE_USER="${SERVICE_USER:-ubuntu}"
LOG_DIR="${LOG_DIR:-/home/ubuntu/meteo-observations-archive-logs}"
ENV_FILE="${ENV_FILE:-/home/${SERVICE_USER}/.meteo-observations-env}"
KEY_PATH="${KEY_PATH:-/home/${SERVICE_USER}/.ssh/meteo_observations_deploy}"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "run as root (sudo bash scripts/install.sh)" >&2
  exit 1
fi

apt-get update
apt-get install -y python3 git ca-certificates util-linux

if ! id "$SERVICE_USER" >/dev/null 2>&1; then
  useradd --create-home --shell /bin/bash "$SERVICE_USER"
fi

install -d -o "$SERVICE_USER" -g "$SERVICE_USER" "$LOG_DIR"
install -d -o "$SERVICE_USER" -g "$SERVICE_USER" "$(dirname "$KEY_PATH")"
chmod 700 "$(dirname "$KEY_PATH")"

if [[ ! -f "$KEY_PATH" ]]; then
  sudo -u "$SERVICE_USER" ssh-keygen -t ed25519 -N "" -C "meteo-observations-archive@$(hostname)" -f "$KEY_PATH"
fi

if [[ "${NONINTERACTIVE:-0}" != "1" ]]; then
  cat <<EOF

Add this deploy key to the repository (Settings -> Deploy keys -> Allow write access):

$(cat "${KEY_PATH}.pub")

EOF
  read -r -p "Press Enter after the key is added... " _
else
  echo "NONINTERACTIVE=1: expecting the deploy key to be added already"
  echo "$(cat "${KEY_PATH}.pub")"
fi

until sudo -u "$SERVICE_USER" env GIT_SSH_COMMAND="ssh -i $KEY_PATH -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new" git ls-remote "$REPO_URL" >/dev/null 2>&1; do
  echo "cannot reach $REPO_URL yet; check the deploy key" >&2
  if [[ "${NONINTERACTIVE:-0}" == "1" ]]; then
    exit 1
  fi
  read -r -p "Press Enter to retry... " _
done

if [[ ! -d "$INSTALL_DIR/.git" ]]; then
  install -d -o "$SERVICE_USER" -g "$SERVICE_USER" "$INSTALL_DIR"
  sudo -u "$SERVICE_USER" env GIT_SSH_COMMAND="ssh -i $KEY_PATH -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new" git clone "$REPO_URL" "$INSTALL_DIR"
fi

sudo -u "$SERVICE_USER" git -C "$INSTALL_DIR" remote set-url origin "$REPO_URL"
sudo -u "$SERVICE_USER" git -C "$INSTALL_DIR" config user.name "meteo-observations-bot"
sudo -u "$SERVICE_USER" git -C "$INSTALL_DIR" config user.email "archive@hydrology-archive"
sudo -u "$SERVICE_USER" git -C "$INSTALL_DIR" config core.autocrlf false
sudo -u "$SERVICE_USER" git -C "$INSTALL_DIR" config commit.gpgsign false

cat > "$ENV_FILE" <<EOF
METEO_REPO_DIR=${INSTALL_DIR}
METEO_PUSH=1
METEO_COMMIT_MIN=60
GIT_SSH_COMMAND='ssh -i ${KEY_PATH} -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new'
EOF
chown "$SERVICE_USER:$SERVICE_USER" "$ENV_FILE"
chmod 600 "$ENV_FILE"

install -m 0644 "$INSTALL_DIR/deploy/meteo-collector.service" /etc/systemd/system/meteo-collector.service
install -m 0644 "$INSTALL_DIR/deploy/meteo-collector.timer" /etc/systemd/system/meteo-collector.timer
install -m 0644 "$INSTALL_DIR/deploy/logrotate.conf" /etc/logrotate.d/meteo-observations-archive
systemctl daemon-reload
systemctl enable --now meteo-collector.timer

sudo -u "$SERVICE_USER" "$INSTALL_DIR/scripts/bootstrap.sh" --push || true
sudo -u "$SERVICE_USER" bash -c "cd '$INSTALL_DIR' && python3 -m collector run --no-push" || true

systemctl list-timers meteo-collector.timer --no-pager
echo "Collector installed. Logs: journalctl -u meteo-collector.service"
