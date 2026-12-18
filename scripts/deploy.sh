#!/usr/bin/env bash
set -euo pipefail

: "${DEPLOY_HOST:?}" "${DEPLOY_USER:?}" "${DEPLOY_SSH_KEY:?}" "${DEPLOY_KNOWN_HOSTS:?}" "${GITHUB_SHA:?}"

mkdir -p ~/.ssh
install -m 600 /dev/null ~/.ssh/deploy_key
printf '%s\n' "$DEPLOY_SSH_KEY" > ~/.ssh/deploy_key
printf '%s\n' "$DEPLOY_KNOWN_HOSTS" > ~/.ssh/known_hosts

ssh -i ~/.ssh/deploy_key -o BatchMode=yes -o StrictHostKeyChecking=yes "$DEPLOY_USER@$DEPLOY_HOST" bash -s -- "$GITHUB_SHA" <<'EOF'
set -euo pipefail
exec 9>>~/.tales-deploy.lock
flock 9
cd ~/tales
git fetch --quiet origin
previous=$(cat ~/.tales-deployed 2>/dev/null || true)
git checkout --quiet --detach "$1"
echo "checked out $(git rev-parse HEAD)"
sudo install -m 644 systemd/* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --quiet nightly-reboot.timer tales-up.service
sudo systemctl restart nightly-reboot.timer
if [ -n "$previous" ] && changed=$(git diff --name-only "$previous" HEAD); then
  scope=$(python3 scripts/restart_scope.py <<<"$changed")
else
  scope=all
fi
echo "restart scope: $scope"
case $scope in
  none) ;;
  alone\ *)
    read -ra services <<<"${scope#alone }"
    docker compose up --detach --build --no-deps --wait "${services[@]}" || { docker compose ps --all; exit 1; }
    ;;
  all)
    docker compose pull --quiet
    docker compose build
    scripts/announce-restart.sh 1m 30s
    docker compose stop
    docker compose up --detach --wait --wait-timeout 600 --remove-orphans || { docker compose ps --all; exit 1; }
    ;;
  *)
    echo "unknown restart scope: $scope" >&2
    exit 1
    ;;
esac
git rev-parse HEAD > ~/.tales-deployed
docker compose ps
EOF
