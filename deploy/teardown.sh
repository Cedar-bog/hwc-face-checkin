#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

main() {
    local assume_yes=0
    while [ "$#" -gt 0 ]; do
        case "$1" in
            --yes|-y) assume_yes=1; shift ;;
            *) die "未知参数: $1" ;;
        esac
    done

    require_cmd ssh
    load_config
    load_env
    validate_env
    load_secrets
    ssh_test
    detect_remote_sudo

    if [ "$assume_yes" -ne 1 ]; then
        cat <<EOF
即将清理远端容器、数据库卷、OBS 桶和 FRS 人脸库。
服务器: $DEPLOY_USER@$DEPLOY_HOST
目录: $REMOTE_DIR
输入 yes 继续:
EOF
        read -r answer
        [ "$answer" = "yes" ] || die "已取消"
    fi

    local status=0
    if ! run_remote_script teardown.sh "OBS_BUCKET='$OBS_BUCKET'"; then
        status=1
        warn "远端清理未完全成功"
    fi

    cat <<EOF

远端项目已停止，OBS 桶和 FRS 人脸库已尝试清理。
还需要手工处理：
1. 到华为云控制台确认 OBS 桶和 FRS 人脸库已删除。
2. 删除 ECS、EIP、云硬盘和安全组。
3. 删除或轮换本项目的 IAM 访问密钥。
EOF
    exit "$status"
}

main "$@"
