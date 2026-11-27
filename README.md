# 人脸签到系统

课堂和活动签到系统。参与者在手机网页拍照上传，服务端调用华为云 FRS 在已录入的人脸库中检索，命中后写入签到记录。管理员在另一个页面维护人员库和查看签到记录。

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

部署脚本：

| 文件                         | 作用                                     |
|------------------------------|------------------------------------------|
| `deploy/install.sh`          | 本地部署入口                             |
| `deploy/config.sh`           | 固定配置，区域、终端节点、端口、人脸库名 |
| `deploy/lib.sh`              | SSH、打包、生成密钥等公共函数            |
| `deploy/smoke.sh`            | 部署后的公网检查                         |
| `deploy/remote/bootstrap.sh` | 远端安装 Docker、配置镜像加速            |
| `deploy/remote/deploy.sh`    | 远端构建、启动、初始化、健康检查         |

## 需要开通和准备

| 项目       | 要求                                                                                                                       |
|------------|----------------------------------------------------------------------------------------------------------------------------|
| 华为云账号 | 已实名认证，账户余额大于 0，未欠费                                                                                         |
| 区域       | 华北-北京四 `cn-north-4`                                                                                                   |
| FRS        | 开通人脸检测 V2、人脸搜索 V2、添加人脸 V2、删除人脸 V2、人脸库资源管理；完成 OBS 委托授权；IAM 用户需在 FRS 开通管理中授权 |
| OBS        | 私有读桶，标准存储；部署脚本会自动创建；IAM 用户需要 OBS 权限                                                              |
| ECS        | Ubuntu 22.04，2 核 4 GB，x86_64，系统盘 40 GB，绑定弹性公网 IP，SSH 密钥登录                                               |
| 安全组     | 入方向放通 22 和 80，出方向保持默认                                                                                        |
| IAM        | 编程访问用户，授予 `FRS FullAccess`、`OBS FullAccess`、`IAM ReadOnlyAccess`，并提供 AK 和 SK                               |
| SWR        | 可选，提供 Docker 镜像加速器地址                                                                                           |

OBS、FRS、ECS 必须使用同一区域。

## 1. 填写本地配置

```bash
cp .env.example .env
```

编辑 `.env`，填写：

```bash
DEPLOY_HOST=
DEPLOY_USER=root
DEPLOY_SSH_KEY=
HUAWEICLOUD_AK=
HUAWEICLOUD_SK=
```

可选：`DOCKER_REGISTRY_MIRROR` 填 SWR 镜像加速器地址。ECS 使用 `ubuntu` 用户时，`DEPLOY_USER` 改为 `ubuntu` 并配置免密
sudo。

固定配置在 `deploy/config.sh`，生成的密码和桶名保存在 `.deploy-secrets`。

## 2. 部署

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
7. 创建 OBS 桶和 FRS 人脸库
8. 启动应用，等待健康检查
9. 从本地检查公网访问、签到页、管理员登录和云服务连通性

首次部署会安装 Docker、拉取镜像、安装 Python 依赖，2 核 4 GB 机器大约需要几分钟。

成功后会输出访问地址、管理地址、管理员用户名和密码。管理员密码同时保存在本地 `.deploy-secrets`。

## 3. 验证

1. 浏览器打开 `http://<ECS公网IP>/healthz`，返回 `{"status":"ok","database":"ok"}`。
2. 打开 `http://<ECS公网IP>/admin`，使用输出的管理员账号登录。
3. 在管理页录入姓名、学号和标准照。
4. 手机浏览器打开 `http://<ECS公网IP>/`，拍照上传完成签到。
5. 管理页查看签到记录和照片。

## 4. 更新部署

修改代码后执行同一条命令：

```bash
bash deploy/install.sh
```

脚本会重新上传代码、构建镜像、重启应用。MySQL 数据卷保留，管理员和已录入人员不会丢失。

## 运行约束

- 运行时使用 Docker Compose 加 MySQL。
- 云服务区域固定为华北-北京四 `cn-north-4`，OBS、FRS、ECS 必须同区域。
- 通过公网 HTTP 80 访问。
- FRS 每月免费额度 2,000 次调用，一次签到消耗 2 次。
