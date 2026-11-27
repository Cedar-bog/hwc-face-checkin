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

    log "检查签到页"
    curl -fsS --max-time 10 "http://$DEPLOY_HOST:$APP_PORT/" >/dev/null || die "签到页访问失败"

    log "检查管理员登录"
    local login_payload login_body
    login_payload="$(printf '{"username":"%s","password":"%s"}' "$ADMIN_USERNAME" "$ADMIN_PASSWORD")"
    login_body="$(curl -fsS --max-time 10 -H 'Content-Type: application/json' \
        -d "$login_payload" "http://$DEPLOY_HOST:$APP_PORT/api/login")" || die "管理员登录失败"
    printf '%s' "$login_body" | grep -q '"csrf_token"' || die "登录响应异常: $login_body"

    log "检查远端数据库和云服务"
    local docker
    docker="$(docker_cmd)"
    ssh_run "cd '$REMOTE_DIR' && $docker compose exec -T app python scripts/selfcheck.py"

    log "检查通过"
}

main "$@"
