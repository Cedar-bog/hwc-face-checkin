#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REMOTE_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
# shellcheck source=../config.sh
source "$REMOTE_ROOT/deploy/config.sh"

log() { printf '[bootstrap] %s\n' "$*"; }
die() { printf '[bootstrap] ERROR: %s\n' "$*" >&2; exit 1; }

SUDO=""
if [ "$(id -u)" -ne 0 ]; then
    SUDO="sudo"
fi

[ -f /etc/os-release ] || die "无法识别系统"
# shellcheck source=/dev/null
. /etc/os-release
case "${ID:-}:${VERSION_ID:-}" in
    ubuntu:22.04) ;;
    ubuntu:24.04) log "检测到 Ubuntu 24.04，继续" ;;
    *) log "警告: 推荐 Ubuntu 22.04，当前 ${PRETTY_NAME:-unknown}" ;;
esac

avail_kb="$(df -Pk / | awk 'NR==2 {print $4}')"
[ "$avail_kb" -ge 5242880 ] || die "根分区可用空间不足 5 GB"

mem_mb="$(free -m | awk '/^Mem:/ {print $2}')"
[ "$mem_mb" -ge 1800 ] || die "内存不足 2 GB"

if command -v ss >/dev/null 2>&1 && ss -ltn 2>/dev/null | awk '{print $4}' | grep -qE "[:.]${APP_PORT}$"; then
    log "警告: 端口 ${APP_PORT} 已被占用，确认不是其他服务"
fi

docker_ready() {
    if [ -n "$SUDO" ]; then
        $SUDO docker compose version >/dev/null 2>&1
    else
        docker compose version >/dev/null 2>&1
    fi
}

install_docker_repo() {
    local repo="$1"

    $SUDO install -m 0755 -d /etc/apt/keyrings
    $SUDO rm -f /etc/apt/keyrings/docker.gpg
    curl -fsSL "${repo%/}/gpg" | $SUDO gpg --dearmor -o /etc/apt/keyrings/docker.gpg || return 1
    $SUDO chmod a+r /etc/apt/keyrings/docker.gpg

    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] $repo $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
        | $SUDO tee /etc/apt/sources.list.d/docker.list >/dev/null

    $SUDO apt-get update -y || return 1
    DEBIAN_FRONTEND=noninteractive $SUDO apt-get install -y \
        docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin \
        || return 1
    return 0
}

install_docker() {
    if docker_ready; then
        log "Docker 和 Compose 已安装"
        return
    fi

    log "安装 Docker Engine 和 Compose 插件"
    $SUDO apt-get update -y
    DEBIAN_FRONTEND=noninteractive $SUDO apt-get install -y ca-certificates curl gnupg

    if ! install_docker_repo "${DOCKER_APT_MIRROR:-https://download.docker.com/linux/ubuntu}"; then
        log "镜像站安装失败，改用官方源"
        install_docker_repo "https://download.docker.com/linux/ubuntu" || die "Docker 安装失败"
    fi

    $SUDO systemctl enable --now docker
}

install_docker

if [ -n "$SUDO" ]; then
    DOCKER=(sudo docker)
    $SUDO usermod -aG docker "$(id -un)" || true
else
    DOCKER=(docker)
fi

"${DOCKER[@]}" compose version >/dev/null || die "Docker Compose 不可用"
"${DOCKER[@]}" --version
"${DOCKER[@]}" compose version

normalize_mirror() {
    case "$1" in
        http://*|https://*) printf '%s' "$1" ;;
        *) printf 'https://%s' "$1" ;;
    esac
}

mirror_json=""
for mirror in ${DOCKER_REGISTRY_MIRROR:-} ${DOCKER_REGISTRY_MIRRORS:-}; do
    mirror="$(normalize_mirror "$mirror")"
    if [ -n "$mirror_json" ]; then
        mirror_json="$mirror_json, "
    fi
    mirror_json="$mirror_json\"$mirror\""
done

tmp_daemon="$(mktemp)"
cat > "$tmp_daemon" <<JSON
{
  "registry-mirrors": [$mirror_json],
  "features": {
    "containerd-snapshotter": false
  },
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
JSON

$SUDO mkdir -p /etc/docker
if ! $SUDO cmp -s "$tmp_daemon" /etc/docker/daemon.json; then
    log "更新 Docker 镜像加速和日志配置"
    chmod 644 "$tmp_daemon"
    $SUDO mv "$tmp_daemon" /etc/docker/daemon.json
    $SUDO chown root:root /etc/docker/daemon.json
    $SUDO systemctl restart docker
else
    rm -f "$tmp_daemon"
    log "Docker 配置未变化"
fi

log "系统检查完成"
