#!/usr/bin/env bash

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG_FILE="$PROJECT_ROOT/deploy/config.sh"
ENV_FILE="$PROJECT_ROOT/.env"
SECRETS_FILE="$PROJECT_ROOT/.deploy-secrets"
TMP_DIR="$(mktemp -d)"
REMOTE_ENV_FILE="$TMP_DIR/remote.env"
REMOTE_APP_ENV_FILE="$TMP_DIR/app.env"

log() { printf '[deploy] %s\n' "$*"; }
warn() { printf '[deploy] WARN: %s\n' "$*" >&2; }
die() { printf '[deploy] ERROR: %s\n' "$*" >&2; exit 1; }

cleanup() {
    rm -rf "$TMP_DIR"
}

on_exit() {
    local status=$?
    cleanup
    if [ "$status" -ne 0 ]; then
        warn "操作失败，退出码 $status"
        if [ -n "${DEPLOY_HOST:-}" ] && [ -n "${REMOTE_DIR:-}" ]; then
            warn "查看远端日志: ssh -p ${SSH_PORT:-22} -i ${DEPLOY_SSH_KEY:-} ${DEPLOY_USER:-root}@${DEPLOY_HOST} \"cd $REMOTE_DIR && docker compose logs --tail=200\""
        fi
    fi
    exit "$status"
}
trap on_exit EXIT

require_cmd() {
    command -v "$1" >/dev/null 2>&1 || die "缺少命令: $1"
}

load_config() {
    [ -f "$CONFIG_FILE" ] || die "缺少 $CONFIG_FILE"
    # shellcheck source=/dev/null
    source "$CONFIG_FILE"
}

load_env() {
    [ -f "$ENV_FILE" ] || die "缺少 $ENV_FILE，请先执行 cp .env.example .env"
    local sanitized="$TMP_DIR/env.sanitized"
    tr -d '\r' < "$ENV_FILE" > "$sanitized"
    chmod 600 "$sanitized"
    # shellcheck source=/dev/null
    set -a
    source "$sanitized"
    set +a
}

require_var() {
    local name="$1"
    local value="${!name:-}"
    [ -n "$value" ] || die "$name 未填写"
}

validate_env() {
    require_var DEPLOY_HOST
    require_var DEPLOY_USER
    require_var DEPLOY_SSH_KEY

    if [ "${CLOUD_INIT_ENABLED:-0}" = "1" ] && { [ -z "${HUAWEICLOUD_AK:-}" ] || [ -z "${HUAWEICLOUD_SK:-}" ]; }; then
        warn "HUAWEICLOUD_AK 或 HUAWEICLOUD_SK 未填写，云端初始化会跳过，人员库和签到不可用"
    fi

    DEPLOY_SSH_KEY="${DEPLOY_SSH_KEY/#\~/$HOME}"
    [ -f "$DEPLOY_SSH_KEY" ] || die "SSH 私钥不存在: $DEPLOY_SSH_KEY"
    chmod 600 "$DEPLOY_SSH_KEY" 2>/dev/null || true
}

gen_hex() {
    openssl rand -hex "$1"
}

gen_password() {
    openssl rand -base64 24 | tr -dc 'A-Za-z0-9' | head -c 16
}

load_secrets() {
    if [ -f "$SECRETS_FILE" ]; then
        local sanitized="$TMP_DIR/secrets.sanitized"
        tr -d '\r' < "$SECRETS_FILE" > "$sanitized"
        chmod 600 "$sanitized"
        # shellcheck source=/dev/null
        set -a
        source "$sanitized"
        set +a
    fi
}

ensure_secrets() {
    SECRET_KEY="${SECRET_KEY:-$(gen_hex 32)}"
    MYSQL_ROOT_PASSWORD="${MYSQL_ROOT_PASSWORD:-$(gen_hex 16)}"
    MYSQL_PASSWORD="${MYSQL_PASSWORD:-$(gen_hex 16)}"
    ADMIN_PASSWORD="${ADMIN_PASSWORD:-$(gen_password)}"
    OBS_BUCKET="${OBS_BUCKET:-face-checkin-$(gen_hex 4)}"

    (
        umask 077
        cat > "$SECRETS_FILE" <<EOF
SECRET_KEY=$SECRET_KEY
MYSQL_ROOT_PASSWORD=$MYSQL_ROOT_PASSWORD
MYSQL_PASSWORD=$MYSQL_PASSWORD
ADMIN_PASSWORD=$ADMIN_PASSWORD
OBS_BUCKET=$OBS_BUCKET
EOF
    )
    chmod 600 "$SECRETS_FILE"
}

ssh_run() {
    ssh \
        -p "$SSH_PORT" \
        -i "$DEPLOY_SSH_KEY" \
        -o StrictHostKeyChecking=accept-new \
        -o ConnectTimeout=10 \
        -o ServerAliveInterval=30 \
        "$DEPLOY_USER@$DEPLOY_HOST" \
        "$@"
}

ssh_test() {
    log "测试 SSH 连接 $DEPLOY_USER@$DEPLOY_HOST:$SSH_PORT"
    ssh_run "true" < /dev/null || die "SSH 连接失败，检查 DEPLOY_HOST、DEPLOY_USER、DEPLOY_SSH_KEY 和安全组 22"
}

detect_remote_sudo() {
    local uid
    uid="$(ssh_run 'id -u' < /dev/null)"
    if [ "$uid" = "0" ]; then
        REMOTE_SUDO=""
    else
        if ssh_run "sudo -n true" < /dev/null >/dev/null 2>&1; then
            REMOTE_SUDO="sudo"
        else
            die "远端用户 $DEPLOY_USER 不是 root，也没有免密 sudo。请改用 root 或配置免密 sudo"
        fi
    fi
}

docker_cmd() {
    if [ -n "${REMOTE_SUDO:-}" ]; then
        printf '%s docker' "$REMOTE_SUDO"
    else
        printf 'docker'
    fi
}

prepare_remote_dir() {
    log "准备远端目录 $REMOTE_DIR"
    ssh_run "$REMOTE_SUDO mkdir -p '$REMOTE_DIR' && $REMOTE_SUDO chown '$DEPLOY_USER' '$REMOTE_DIR'" < /dev/null
}

upload_project() {
    log "上传运行时代码"
    tar -C "$PROJECT_ROOT" \
        --exclude='./.git' \
        --exclude='./.venv' \
        --exclude='./.venv-test' \
        --exclude='./.idea' \
        --exclude='./.env' \
        --exclude='./.deploy-secrets' \
        --exclude='./app.env' \
        --exclude='./tests' \
        --exclude='./docs' \
        --exclude='./data' \
        --exclude='./.pytest_cache' \
        --exclude='*/__pycache__' \
        --exclude='*.pyc' \
        -czf - . | ssh_run "tar -xzf - -C '$REMOTE_DIR'"
}

build_remote_files() {
    (
        umask 077
        cat > "$REMOTE_ENV_FILE" <<EOF
MYSQL_ROOT_PASSWORD=$MYSQL_ROOT_PASSWORD
MYSQL_DATABASE=$MYSQL_DATABASE
MYSQL_USER=$MYSQL_USER
MYSQL_PASSWORD=$MYSQL_PASSWORD
APP_PORT=$APP_PORT
TZ=$TZ
PIP_INDEX_URL=$PIP_INDEX_URL
EOF

        cat > "$REMOTE_APP_ENV_FILE" <<EOF
APP_ENV=production
TZ=$TZ
SECRET_KEY=$SECRET_KEY
DATABASE_URL=mysql+pymysql://$MYSQL_USER:$MYSQL_PASSWORD@db:3306/$MYSQL_DATABASE?charset=utf8mb4
HUAWEICLOUD_REGION=$REGION
HUAWEICLOUD_AK=${HUAWEICLOUD_AK:-}
HUAWEICLOUD_SK=${HUAWEICLOUD_SK:-}
HUAWEICLOUD_PROJECT_ID=${HUAWEICLOUD_PROJECT_ID:-}
FRS_ENDPOINT=$FRS_ENDPOINT
FRS_FACE_SET_NAME=$FACE_SET_NAME
FRS_SIMILARITY_THRESHOLD=$FRS_SIMILARITY_THRESHOLD
OBS_ENDPOINT=$OBS_ENDPOINT
OBS_PUBLIC_ENDPOINT=$OBS_PUBLIC_ENDPOINT
OBS_BUCKET=$OBS_BUCKET
EOF
    )
}

upload_remote_files() {
    log "写入远端配置"
    ssh_run "cat > '$REMOTE_DIR/.env' && chmod 600 '$REMOTE_DIR/.env'" < "$REMOTE_ENV_FILE"
    ssh_run "cat > '$REMOTE_DIR/app.env' && chmod 600 '$REMOTE_DIR/app.env'" < "$REMOTE_APP_ENV_FILE"
}

run_remote_script() {
    local script="$1"
    shift
    log "执行远端脚本 $script"
    ssh_run "cd '$REMOTE_DIR' && $* bash deploy/remote/$script" < /dev/null
}

print_summary() {
    local docker
    docker="$(docker_cmd)"

    cat <<EOF

部署完成
访问地址: http://$DEPLOY_HOST:$APP_PORT/
管理地址: http://$DEPLOY_HOST:$APP_PORT/admin
管理员: $ADMIN_USERNAME
管理员密码: $ADMIN_PASSWORD
密码也保存在: $SECRETS_FILE
查看日志: ssh -p $SSH_PORT -i $DEPLOY_SSH_KEY $DEPLOY_USER@$DEPLOY_HOST "cd $REMOTE_DIR && $docker compose logs -f app"
EOF
}
