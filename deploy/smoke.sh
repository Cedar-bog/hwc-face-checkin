#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

main() {
    require_cmd curl
    load_config
    load_env
    validate_env
    load_secrets
    detect_remote_sudo

    log "检查健康接口"
    local body
    body="$(curl -fsS --max-time 10 "http://$DEPLOY_HOST:$APP_PORT/healthz")" || die "健康接口访问失败"
    printf '%s' "$body" | grep -q '"status":"ok"' || die "健康接口返回异常: $body"

    log "检查远端数据库"
    local docker
    docker="$(docker_cmd)"
    ssh_run "cd '$REMOTE_DIR' && $docker compose exec -T app python scripts/selfcheck.py"

    log "检查通过"
}

main "$@"
