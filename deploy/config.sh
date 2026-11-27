#!/usr/bin/env bash
# shellcheck disable=SC2034
# Fixed project configuration. Do not put these values in .env.

REGION="cn-north-4"
FRS_ENDPOINT="face.cn-north-4.myhuaweicloud.com"
OBS_ENDPOINT="obs.cn-north-4.myhuaweicloud.com"
OBS_PUBLIC_ENDPOINT="obs.cn-north-4.myhuaweicloud.com"
FACE_SET_NAME="face_checkin_set"
FRS_SIMILARITY_THRESHOLD="0.93"
APP_PORT="80"
SSH_PORT="22"
REMOTE_DIR="/opt/hwc-face-checkin"
ADMIN_USERNAME="admin"
MYSQL_DATABASE="face_checkin"
MYSQL_USER="facecheckin"
TZ="Asia/Shanghai"
PIP_INDEX_URL="https://mirrors.huaweicloud.com/repository/pypi/simple"
DOCKER_APT_MIRROR="https://mirrors.huaweicloud.com/docker-ce/linux/ubuntu"
DOCKER_REGISTRY_MIRRORS="https://docker.1ms.run https://docker.1panel.live https://docker.m.daocloud.io https://dockerproxy.net"

# AK/SK 未填写时，初始化脚本会自动跳过云资源创建。
CLOUD_INIT_ENABLED="1"
