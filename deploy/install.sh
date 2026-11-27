#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

main() {
    require_cmd ssh
    require_cmd tar
    require_cmd curl
    require_cmd openssl

    load_config
    load_env
    validate_env
    ssh_test

    load_secrets
    ensure_secrets
    detect_remote_sudo

    prepare_remote_dir
    upload_project
    build_remote_files
    upload_remote_files

    run_remote_script bootstrap.sh "DOCKER_REGISTRY_MIRROR='${DOCKER_REGISTRY_MIRROR:-}'"
    run_remote_script deploy.sh "ADMIN_PASSWORD='$ADMIN_PASSWORD'"

    bash "$SCRIPT_DIR/smoke.sh"
    print_summary
}

main "$@"
