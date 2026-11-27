#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REMOTE_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$REMOTE_ROOT"
# shellcheck source=../config.sh
source "$REMOTE_ROOT/deploy/config.sh"

if [ -f "$REMOTE_ROOT/app.env" ]; then
    set -a
    # shellcheck source=/dev/null
    source "$REMOTE_ROOT/app.env"
    set +a
fi

log() { printf '[teardown] %s\n' "$*"; }

if [ "$(id -u)" -eq 0 ]; then
    DOCKER=(docker)
else
    DOCKER=(sudo docker)
fi

log "清理 OBS 桶和 FRS 人脸库"
cleanup_status=0
set +e
"${DOCKER[@]}" compose run --rm --no-deps app python scripts/teardown_cloud.py
cleanup_status=$?
set -e
if [ "$cleanup_status" -ne 0 ]; then
    log "云资源清理未完全成功，请到控制台确认"
fi

log "停止应用和数据库"
"${DOCKER[@]}" compose down -v --remove-orphans || true

log "删除本地镜像"
"${DOCKER[@]}" compose down --rmi local || true

log "容器和数据库卷已删除"
log "OBS 桶 ${OBS_BUCKET:-未设置} 和 FRS 人脸库 ${FRS_FACE_SET_NAME:-$FACE_SET_NAME} 已尝试清理"
exit "$cleanup_status"
