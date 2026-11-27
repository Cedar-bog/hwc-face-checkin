#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

main() {
    require_cmd ssh
    load_config
    load_env
    validate_env
    load_secrets
    ssh_test
    detect_remote_sudo

    cat <<EOF
即将清理远端容器、数据库卷、OBS 桶和 FRS 人脸库。
服务器: $DEPLOY_USER@$DEPLOY_HOST
目录: $REMOTE_DIR
输入 yes 继续:
EOF
    read -r answer
    [ "$answer" = "yes" ] || die "已取消"

    local status=0
    if ! run_remote_script teardown.sh "OBS_BUCKET='$OBS_BUCKET'"; then
        status=1
        warn "远端清理未完全成功"
    fi

    cat <<EOF

远端项目已停止。
还需要手工处理：
1. 到华为云控制台确认 OBS 桶已删除。
2. 到 FRS 控制台确认人脸库已删除。
3. 删除 ECS、EIP 和安全组。
EOF
    exit "$status"
}

main "$@"
