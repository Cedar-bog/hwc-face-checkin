# 人脸签到系统

课堂和活动签到系统。参与者在手机网页拍照上传，服务端调用华为云 FRS 在已录入的人脸库中检索，命中后写入签到记录。管理员在另一个页面维护人员库和查看签到记录。

设计说明见 `docs/设计文档.md`，部署步骤见 `docs/部署手册.md`，验收步骤见 `docs/验收清单.md`。

## 当前状态

| 模块 | 状态 |
|---|---|
| 本地推送部署脚本 | 已完成 |
| 健康检查、MySQL 连接、建表、管理员初始化 | 已完成 |
| 登录、会话、CSRF | 已完成 |
| 人员库、FRS、OBS | 已完成，真云已验证 |
| 签到、并发限制、幂等窗口 | 已完成，真云已验证 |
| 签到记录查询 | 已完成 |
| 手机端和管理端页面 | 已完成，待手机实测 |
| 限流、安全响应头、输入边界 | 已完成 |

AK 和 SK 可以先留空，此时部署仍能完成，`/healthz` 和登录可用，但人员库、签到和云资源初始化会跳过。填写 AK 和 SK 后重新执行部署，脚本会自动创建 OBS 桶和 FRS 人脸库。

## 部署方式

部署由操作者机器发起，服务器不 clone 仓库。脚本读取本地 `.env`，通过 SSH 上传运行时代码并在远端执行 Docker Compose。

```
操作者机器
  .env
  deploy/install.sh
        |
        | ssh + tar
        v
ECS /opt/hwc-face-checkin
  .env         Compose 变量
  app.env      应用运行变量
  compose.yaml
  app + mysql
```

### 1. 准备服务器

- 华为云 ECS，Ubuntu 22.04，2 核 4 GB，x86_64
- 弹性公网 IP
- 安全组放通 22 和 80
- 使用 SSH 密钥登录，推荐 root 用户

### 2. 填写本地配置

```bash
cp .env.example .env
```

编辑 `.env`，只填 5 项：

```bash
DEPLOY_HOST=1.2.3.4
DEPLOY_USER=root
DEPLOY_SSH_KEY=~/.ssh/hwc.pem
HUAWEICLOUD_AK=
HUAWEICLOUD_SK=
```

固定配置在 `deploy/config.sh`，生成的密钥在 `.deploy-secrets`，两者都不需要手工编辑。

如果拉取 Docker 镜像很慢，在 `.env` 增加一行华为云 SWR 镜像加速器地址：

```bash
DOCKER_REGISTRY_MIRROR=从 SWR 控制台复制的地址
```

### 3. 部署

```bash
bash deploy/install.sh
```

脚本会完成：

1. 检查本地命令和 SSH 连接
2. 生成数据库密码、管理员密码、OBS 桶名
3. 上传运行时代码和配置
4. 在远端安装 Docker 和 Compose
5. 构建镜像，启动 MySQL
6. 建表，创建管理员
7. 启动应用并等待健康检查
8. 从本地检查公网访问

部署成功后输出访问地址和管理员密码。

### 4. 查看和更新

```bash
# 查看日志
ssh -i ~/.ssh/hwc.pem root@1.2.3.4 "cd /opt/hwc-face-checkin && docker compose logs -f app"

# 修改代码后重新部署，数据库数据保留
bash deploy/install.sh
```

### 5. 清理

```bash
bash deploy/teardown.sh
# 非交互执行
bash deploy/teardown.sh --yes
```

脚本清理容器、数据库卷、OBS 桶和 FRS 人脸库。ECS、EIP、云硬盘和安全组需要到控制台手工删除。

## 本地测试

本地只跑单元测试，不承担项目运行。测试使用 SQLite 和假服务，不需要 Docker，也不需要华为云。

```bash
python3.11 -m venv .venv-test
.venv-test/bin/pip install -r requirements-dev.txt
.venv-test/bin/pytest
```

如果要指定解释器版本：

```bash
uv venv /tmp/hwc-face-checkin-venv --python 3.11
uv pip install --python /tmp/hwc-face-checkin-venv/bin/python -r requirements-dev.txt
/tmp/hwc-face-checkin-venv/bin/pytest
```

## 目录

```
app/                  Flask 应用
scripts/              初始化、自检、清理脚本
tests/                pytest
deploy/
  config.sh           固定配置
  lib.sh              本地部署公共函数
  install.sh          本地部署入口
  smoke.sh            本地验收
  teardown.sh         本地清理入口
  remote/             远端执行脚本
docs/                 设计文档和部署手册
Dockerfile
compose.yaml
gunicorn.conf.py
wsgi.py
```

## 运行约束

- 运行时只支持 Docker Compose 加 MySQL，不使用 SQLite。
- 云服务区域固定为华北-北京四 `cn-north-4`，OBS、FRS、ECS 必须同区域。
- 监听公网 HTTP 80，不配置域名和 HTTPS。
- FRS 每月免费额度 2,000 次调用，一次签到消耗 2 次。
