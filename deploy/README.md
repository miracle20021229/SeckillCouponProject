# Sky 部署与本机开发

本目录编排 Java 服务、中间件和开发代理。Agent 可与单机容器部署联调，使用独立的 PostgreSQL 与 Qdrant。

## 目录

- compose.yml：独立单机容器部署。
- compose.ha.yml：独立 HA 容器部署。
- compose.dev.yml：仅叠加 compose.yml 的单机 IDE 开发覆盖文件，不与 HA 叠加。
- config/app：Spring 外部配置；config/mysql：配置、首次初始化 SQL、可选压测 SQL。
- config/redis/single、ha：缓存、秒杀、主从与 Sentinel 配置。
- config/rocketmq/single、ha：NameServer、Broker、Controller 配置。
- config/nginx：单机、HA、IDE 代理配置，以及迁移包前端静态资源快照 html/。
- env/docker.env、idea.env：私有配置，已忽略；*.example 为可提交模板。
- scripts：统一启动、停止、状态、验证、构建和打包入口。
- app/：后续构建生成 JAR 的位置，已忽略，不保存进源码版本库。

## 环境文件

首次克隆后生成本地私有环境文件：

```bash
python3 deploy/scripts/init-env.py
```

此命令不会覆盖已有 docker.env 或 idea.env。它按模板生成新口令，并由 docker.env 生成同一套凭据的 idea.env。
修改 docker.env 的密码、端口、外部服务信息或移动项目后，显式执行：

```bash
python3 deploy/scripts/init-env.py --refresh-idea
```

这会覆盖 idea.env，需要重新导入 IDEA；它不改变已初始化数据库内的密码。
不要把 env 文件当作 Shell 脚本 source。Compose 的 --env-file 负责 YAML 插值，容器变量由 environment 显式传入。
OSS、微信和地图仍需有效配置；当前迁移包为空的值保留为空。

## 单机 IDE 开发（dev）

在源码项目根目录执行；脚本按自身位置定位，绝对路径调用也可从任意目录运行。

```bash
bash deploy/scripts/start.sh dev
bash deploy/scripts/status.sh dev
bash deploy/scripts/verify.sh dev
bash deploy/scripts/stop.sh dev
```

dev 使用独立项目 sky-take-out-dev 和数据卷，不启动 app 容器，也不要求已有 JAR。
启动 MySQL、两个 Redis、一个 NameServer/Broker 和 Nginx。默认本机端口：
MySQL 3306，缓存 6379，秒杀 6380，NameServer 9876，Broker 10909/10911/10912。
Nginx 使用 docker.env 的 WEB_PORT（当前模板为 80），代理 Mac 的 host.docker.internal:8080。
Broker 开发配置向 Mac 客户端公布 127.0.0.1，只供宿主机客户端使用。

在 IDEA 的 SkyApplication 运行配置中显式加载 env/idea.env，或把其中名称和值导入环境变量。
文件存在不等于 IDEA 自动读取。不要保留旧的活动配置文件或 VM/程序参数覆盖它。
使用 cloud,local，SPRING_CONFIG_ADDITIONAL_LOCATION 指向 deploy/config/app 的绝对 file: URL；
保留源码中的 application.yml 公共配置，外部 cloud 配置提供本地连接和密钥。
这与旧的 dev,singleComputer 启动方式不同；不要同时启用旧 dev 凭据。
Java 监听 8080，如改变端口还需同步修改 nginx.dev.conf。

## 后端单、双实例压测（backend）

在项目根目录执行。后端源码有更新时先重新构建 JAR。

```bash
bash deploy/scripts/build-app.sh
bash deploy/scripts/start.sh backend
```

`start.sh backend` 先用 `dev-backend` 配置启动 `sky-take-out-dev` 的 MySQL、两个 Redis、RocketMQ 和 Nginx，再将 `sky-take-out-backend` 的两个 Java 容器接入 dev 网络。两种实例数都使用 dev 的原有数据卷。旧独立 backend 项目的数据卷单独保留。

在 执行 `start.sh backend` 后，在 Docker Desktop 的 Containers 中停止 `app-2` 即可测单实例，启动它即可测双实例。两轮都通过 dev 的 Nginx 访问 `http://127.0.0.1:18080`。Nginx 的 `upstream=` 日志可核对请求实际到达的实例。

```bash
bash deploy/scripts/verify.sh backend
bash deploy/scripts/stop.sh backend
```

如果改用 Mac 上的 IDEA 运行后端，先停止 backend，再执行 `bash deploy/scripts/start.sh dev`。这会切换同一个 dev 项目的代理目标及 Broker 公布地址。再次执行 `bash deploy/scripts/start.sh backend` 即可恢复容器模式。

## 全栈联调（Single + Agent）

在仓库根目录执行：

```bash
bash deploy/scripts/start-full-stack.sh
```

需要 Docker Compose、uv 和 Python 3.12。首次启动会生成私有 Java 环境文件，缺少 JAR 时通过 Docker 内 Maven 构建。修改 Java 源码后先执行 `bash deploy/scripts/build-app.sh`。启动先等待 Java 接口响应，再启动 Agent 项目的 PostgreSQL、Qdrant，导入知识并以前台方式运行 Agent。默认 Agent 绑定 `127.0.0.1:8000`，可通过 `AGENT_PORT` 修改。

脚本从 Compose 解析结果读取 Java 容器的 `SKY_JWT_USER_SECRET_KEY`，用 Java 发布端口设置 `JAVA_BASE_URL`。LLM 等设置从 `sky-agent/.env` 读取，可复制 [Agent 环境模板](../sky-agent/.env.example)后填写。首次导入 BGE 模型需网络或本地模型缓存。若自定义 PostgreSQL/Qdrant 发布端口，也要在 Agent 环境文件中修改 `CHECKPOINT_URL` / `QDRANT_URL`。

```bash
curl --fail http://127.0.0.1:8000/health
bash deploy/scripts/verify.sh single
```

按 Ctrl+C 结束前台 Agent，再使用 `docker compose --project-directory sky-agent stop` 和 `bash deploy/scripts/stop.sh single` 停止两套容器。数据卷均保留。对话协议见 [Agent 使用手册](../sky-agent/README.md)。

## 单机与完整 HA 容器部署

这两种模式都需要先构建 JAR：

```bash
bash deploy/scripts/build-app.sh
bash deploy/scripts/start.sh single
# 或：bash deploy/scripts/start.sh ha
```

build-app.sh 使用 Maven + JDK 17 Docker 容器，缓存卷 sky-maven-cache，默认执行测试。
它把 cloud-package 构建产物放在 deploy/app，不下载 Maven 到系统。
源码仓库首次克隆后需要生成 JAR。

single/ha 使用独立的 sky-take-out-single、sky-take-out-ha 项目和数据卷。
不能同时占用相同网页端口；切换模式不会迁移数据。不能把 compose.yml 与 compose.ha.yml 叠加。
HA 保留秒杀 Redis 一主两从、三个 Sentinel；MQ 两个 NameServer、三个 Controller、两组各两个 Broker；
两个 Java 后端和一个 Nginx。MySQL 和缓存 Redis 为单实例，HA 节点运行于同一宿主机。
镜像：MySQL 8.0、Redis 7.4、RocketMQ 5.5.0、Nginx 1.28、Java 17。
Single 和 HA 启动时先初始化 RocketMQ 命名卷权限，随后 Broker 等进程以镜像内的非 root 用户启动。
HA 网络为 172.30.55.0/24，改网段时必须同时更新 Compose 和节点配置。
完整 HA 的 Mac IDEA 直连尚未适配，当前只支持应用容器在相同网络访问；不要仅开放 Sentinel 端口就认定可用。
如需调试 HA，可后续设计远程调试或完整的宿主机访问方案，不改变现有主从拓扑。
完整 HA 建议 Docker 至少分配 16GB；本机同时运行 IDE 和 agent 需观察实际内存。

## 持久化和验收

常规部署的秒杀 Redis 保留 AOF everysec、RDB 和 noeviction。HA 使用一主两从及 Sentinel quorum 2。
压测覆盖层关闭秒杀 Redis 的定时 RDB，继续使用 AOF everysec。
HA 节点和 Sentinel 首次将配置复制到各自卷的 /data/node.conf；角色切换写回配置。
修改 config/redis/ha 的源文件不会覆盖已经初始化的数据卷配置，不要删除卷来强制覆盖已有数据。
秒杀 Redis min-replicas-to-write=1，无合格副本时拒绝写入。
MySQL SQL 含 DROP TABLE，仅空卷首次初始化执行；历史业务数据、Redis 库存、MQ 消息需要另行恢复。
config/mysql/optional 的压测用户 SQL 不自动执行。
普通 stop 保留容器、网络和数据卷；不要使用 down -v。
verify.sh 检查基础连通性，不能代替登录、订单、秒杀、消费、重启持久化和故障切换测试。

## 打包

```bash
python3 deploy/scripts/build-package.py
# 已完成构建时：python3 deploy/scripts/build-package.py --skip-build
```

输出到 target/sky-deploy-full-时间戳 和对应 tar.gz；复制现有静态页面快照，并从 sql/init 刷新初始化 SQL。
前端页面如有变更，先更新 config/nginx/html 中的部署快照。
不复制本机 *.env；生成新的随机 docker.env（包中含密钥，需私密保管）。
目标机器如需 IDEA 模式，运行 scripts/init-env.py 生成当地路径的 idea.env。
打包会拒绝包含 application-dev.yml 的 JAR，并生成 MANIFEST.sha256。
Windows 的两个 PowerShell 入口转发到同一 Python 打包脚本，需要 Python 3、Bash 和 Docker。

本次整理只做静态校验，未启动中间件，未执行容器内构建或验证真实故障切换。


## 工程文档

- [系统架构与详细流程](../docs/architecture.md)
- [压测与调优复盘](../docs/performance-and-tuning.md)
- [ECS 压测操作](perf/README.md)
- [故障演练报告](../docs/fault-drills.md)
- [Agent 设计与安全](../docs/agent-design-and-safety.md)
