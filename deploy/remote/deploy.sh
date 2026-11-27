#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REMOTE_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$REMOTE_ROOT"
# shellcheck source=../config.sh
source "$REMOTE_ROOT/deploy/config.sh"

log() { printf '[deploy] %s\n' "$*"; }
die() { printf '[deploy] ERROR: %s\n' "$*" >&2; exit 1; }

if [ "$(id -u)" -eq 0 ]; then
    DOCKER=(docker)
else
    DOCKER=(sudo docker)
fi

log "启动数据库"
if ! "${DOCKER[@]}" compose up -d --pull never db; then
    log "本地没有 MySQL 镜像，尝试拉取"
    "${DOCKER[@]}" compose up -d db
fi

log "等待数据库健康检查"
db_id="$("${DOCKER[@]}" compose ps -q db)"
[ -n "$db_id" ] || die "数据库容器没有启动"
for i in $(seq 1 60); do
    status="$("${DOCKER[@]}" inspect -f '{{.State.Health.Status}}' "$db_id" 2>/dev/null || true)"
    if [ "$status" = "healthy" ]; then
        break
    fi
    if [ "$i" -eq 60 ]; then
        "${DOCKER[@]}" compose logs --tail=100 db || true
        die "数据库健康检查超时"
    fi
    sleep 2
done

log "构建镜像"
"${DOCKER[@]}" compose build

log "初始化数据库"
"${DOCKER[@]}" compose run --rm app python scripts/init_db.py

log "初始化管理员"
"${DOCKER[@]}" compose run --rm -e ADMIN_PASSWORD="${ADMIN_PASSWORD:-}" app python scripts/init_admin.py

log "初始化云资源"
"${DOCKER[@]}" compose run --rm -e CLOUD_INIT_ENABLED="${CLOUD_INIT_ENABLED:-0}" app python scripts/init_cloud.py

log "启动应用"
"${DOCKER[@]}" compose up -d app

log "等待应用健康检查"
for i in $(seq 1 30); do
    if curl -fsS --max-time 3 "http://127.0.0.1:${APP_PORT}/healthz" 2>/dev/null | grep -q '"status":"ok"'; then
        log "应用已就绪"
        "${DOCKER[@]}" compose ps
        exit 0
    fi
    if [ "$i" -eq 30 ]; then
        "${DOCKER[@]}" compose logs --tail=100 app || true
        die "应用健康检查超时"
    fi
    sleep 2
done
