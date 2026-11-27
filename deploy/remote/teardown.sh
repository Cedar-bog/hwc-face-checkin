#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REMOTE_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$REMOTE_ROOT"
# shellcheck source=../config.sh
source "$REMOTE_ROOT/deploy/config.sh"

log() { printf '[teardown] %s\n' "$*"; }

if [ "$(id -u)" -eq 0 ]; then
    DOCKER=(docker)
else
    DOCKER=(sudo docker)
fi

log "停止应用和数据库"
"${DOCKER[@]}" compose down -v --remove-orphans || true

log "删除本地镜像"
"${DOCKER[@]}" compose down --rmi local || true

log "容器和数据库卷已删除"
log "OBS 桶 ${OBS_BUCKET:-未设置} 和 FRS 人脸库 ${FACE_SET_NAME} 需要手工确认"
