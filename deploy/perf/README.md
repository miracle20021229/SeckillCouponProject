# ECS 秒杀压测

默认用一台服务机运行一个 Java 实例、MySQL、两套 Redis、RocketMQ 和 Nginx，另一台 ECS 发压。以下命令在各自 Workbench 的终端执行。用同一可用区、同一 VPC 的 x86_64 Linux。发压流量使用私网 IP。安全组允许从发压机私网访问服务机 TCP 80。服务机需要 Docker Engine、Compose v2.24.4 或更新版本、Python 3.9+。发压机需要 Python 3.9+，已配套 Linux x64 的 Node 22、Java 21 和 JMeter 5.6.3。两台主机记录以下环境，并确认系统时钟已同步。

```bash
lscpu
nproc
free -h
uname -r
timedatectl status
```

## 上传与首次启动

将 sky-service.tar.gz 和 sky-images-amd64.tar 上传到服务机家目录，将 sky-loadgen.tar.gz 上传到发压机家目录。服务包中有本次构建的 JAR。镜像包含五个官方基础镜像，以及基于同一份 JAR 和 Temurin 17 组装好的 sky-take-out:cloud。每次换版本可解压到新的目录。已有部署的 env/docker.env 要留在原位，同一数据库卷须继续用原来的密码。首次部署时在服务机运行以下命令，最后一行传服务机自己的私网 IP。

```bash
mkdir -p ~/sky-cloud
tar -xzf ~/sky-service.tar.gz -C ~/sky-cloud
cd ~/sky-cloud/deploy
python3 perf/init.py 服务机内网IP
docker version
docker compose version
docker load -i ~/sky-images-amd64.tar
perf/compose config --quiet
perf/compose up -d --pull never --no-build
perf/compose ps
perf/compose exec -T app cat /sys/fs/cgroup/cpu.max
perf/compose exec -T rmqbroker cat /sys/fs/cgroup/cpu.max
perf/compose exec -T app cat /proc/sys/net/core/somaxconn
```

前两个 cpu.max 第一列应为 max。若 somaxconn 小于 4096，记录实际值；为比较完整 4096 档，在 app 的 Compose sysctls 配上 net.core.somaxconn 为 4096，并让两组都用该值。应用重建后检查接口返回业务成功，再开始计数。Docker 安装按服务器发行版选择，Ubuntu/Debian 使用 apt，Alibaba Cloud Linux/RHEL 系使用 dnf/yum 和相应的 docker-ce 仓库。安装组件应含 docker-ce、docker-ce-cli、containerd.io、docker-buildx-plugin 和 docker-compose-plugin。

在发压机执行以下命令。把 IP 替换成服务机地址，端口与服务机 env/docker.env 中 WEB_PORT 一致。这两个变量在同一个发压终端使用。若同一秒进行大量建连时发压机端口确实不足，可在所有对照开始前统一配置并记录端口范围。

```bash
mkdir -p ~/sky-cloud
tar -xzf ~/sky-loadgen.tar.gz -C ~/sky-cloud
cd ~/sky-cloud/load
SERVICE_IP=服务机内网IP
PORT=80
ulimit -n 65535
cat /proc/sys/net/ipv4/ip_local_port_range
./node/bin/node --version
./java/bin/java -version
JAVA_HOME="$PWD/java" ./jmeter/bin/jmeter --version
curl --noproxy '*' --fail "http://$SERVICE_IP:$PORT/user/shop/status"
```

## 账号、冒烟和结果核对

在服务机 deploy 目录执行 `python3 perf/service.py users ~/users.csv`。脚本沿用固定的 5,000 个测试用户 openid，按云端用户 ID 生成时效 10 小时的 token。通过 Workbench 文件管理把 users.csv 从服务机下载，再上传到发压机的家目录，执行 `chmod 600 ~/users.csv`。签名密钥留在服务机。到期后重新生成一个新文件。

每轮在服务机运行 `python3 perf/service.py coupon 6000`，记下输出的券 ID。脚本经管理 API 新建和启用券，确认 Redis 活动快照和初始库存。先用新券测 1 次，再用另一张新券测 100 次。发压机示例：

```bash
./node/bin/node burst.cjs "$SERVICE_IP" "$PORT" 券ID ~/users.csv smoke-1.jtl 1
python3 report.py smoke-1.jtl
```

在服务机运行 `python3 perf/service.py verify 券ID 实际受理数`。检查业务受理符合预期、MySQL 行数及去重用户数、Redis 用户和领取记录数相等，两边剩余库存都等于初始库存减受理数。每轮开始前另查 MQ 消费积压已清空。服务机执行：

```bash
perf/compose exec -T rmqbroker sh mqadmin consumerProgress -n rmqnamesrv:9876 -g sky-seckill-coupon-claim-consumer
perf/compose exec -T rmqbroker sh mqadmin brokerStatus -n rmqnamesrv:9876 -b rmqbroker:10911
```

## 瞬时突发

在服务机选定一组，然后创建新券。基线 A 用 100，B 用 4096。两个组各运行一次首轮和五次热轮，保持线程数、日志和客户端一致。首轮只做状态接口就绪检查，避免提前走领券链路。若要估计冷启动分布，每组另做五次独立 JVM 重启首轮。服务切换、日志归档和云机监控均在服务机执行。

```bash
export PERF_ACCEPT_COUNT=100
perf/compose up -d --no-build
perf/compose restart app
# 应用就绪、上一轮落库、积压为零后，创建下一张券
python3 perf/service.py coupon 6000
# 先启动采样，在其 120 秒窗口内用另一台机器发压
python3 perf/observe.py run-A1 --seconds 120 &
```

发压机在同一个终端执行下面两行。每一轮用新的 JTL 文件名和券 ID。保留每轮 HTTP P99、到达跨度、实际在途峰值及失败数。脚本先预建连接，和本机测试使用相同的分批建连方式。报告中的在途峰值由毫秒时间戳重建，实际到达跨度另外对照 Nginx 日志。

```bash
./node/bin/node burst.cjs "$SERVICE_IP" "$PORT" 券ID ~/users.csv A1.jtl 5000
python3 report.py A1.jtl > A1.json
```

服务机逐轮 verify，每组重建前执行 `perf/collect logs-A`，归档 Nginx、所有 app 实例的 Tomcat access log 和 GC/safepoint 日志。把采样及日志放在与对应 JTL 相同的分析机，用下列命令。只统计有匹配请求 ID 的慢请求；若慢请求含传输错误，先排查错误。若刚发完业务日志还有缓冲，待写出再 collect 到新目录。

```bash
python3 cpu_report.py run-A1 A1.jtl
python3 report.py A1.jtl --nginx logs-A/nginx.log --tomcat logs-A/*/tomcat/* > A1.json
python3 group.py A2.json A3.json A4.json A5.json A6.json
```

report 关联最慢 1% 客户端请求，给出 Nginx 发起代理至 Tomcat 开始的中位时间、其中的建连时间、Tomcat 自身处理时间。代理到 Tomcat 含网络和排队，不能单独视作线程池等待。遇到慢轮，按请求时间窗对照 GC/safepoint 的时间戳。CPU 报告给出各容器及其同时刻合计的峰值核数，并按 JTL 请求时间窗估算各容器的累计 vCPU·秒及占全部采样容器 CPU 的比例。时间窗边界按采样区间重叠比例折算。报告同时计算监听队列溢出、丢弃和重传增量。B 组把 PERF_ACCEPT_COUNT 改成 4096 并按同一流程复测。预热基线先用独立券发一波，再跑五轮正式测试。

### 一次只改一项

每个实验都从 B 组基线开始，先归档日志。通过环境变量选处理项后执行 `perf/compose up -d --no-build`，结束后 unset 对应变量并再次 up。每组独立冷、热轮各至少五次，记录中位数及范围。线程、预热和日志实验按前一组发现决定是否进行。

| 对照 | 实施 |
|---|---|
| 提前建线程 | PERF_MIN_SPARE=200，重启 Java 后比较首轮 |
| 活动预热 | 冷轮和预热样本分开存放。收口用 8 × 5,000 次，每轮新券，以末两轮每请求 Java CPU 的变化确认稳态 |
| 日志 | 同时将 PERF_MAPPER_LOG、PERF_SERVICE_LOG、PERF_CONTROLLER_LOG 设为 WARN；默认分别为 WARN、INFO、INFO。只衡量这三个包，单独记录 com.sky.seckill 和拦截器的日志 |
| Tomcat 线程 | PERF_THREADS=400，基线 300；CPU 有余量且工作线程排队时测试 |
| 低库存预检查 | 每轮新券库存 100、5,000 个用户。PERF_PRECHECK=false 对比 true。预期 100 受理、4,900 售罄、0 其他错误。核对 100 个唯一落库、Redis 和 MySQL 库存为 0。通过预检查的请求仍须执行原来的 MQ 事务和原子扣库存 |
| 双 Java 实例（可选） | 仍在同一台服务机使用同一套中间件；设 PERF_REPLICAS=2 后 up，默认单实例。perf/compose ps 查看两实例均运行，Nginx 日志应有两个上游地址。可先测同机不限额的部署效果；若想隔离实例数，另测单实例 PERF_APP_CPUS=8 对双实例 PERF_APP_CPUS=4（每实例），记录总堆、连接池也会变化。还原 PERF_REPLICAS=1 和原 CPU 配额后 up |

所有命令行变量都要 export，或放在该条 perf/compose 命令前。不要在同一组中临时切换另一项。默认每实例堆固定为 1 GiB，容器内存上限为 2 GiB。压测配置解除 Broker、Redis 秒杀库和 MySQL 的 CPU 配额，对账沿用应用默认配置。检查 Nginx、Redis、MQ 和 MySQL 时分别记录所在容器。

## 持续吞吐

JMeter 5.6.3 用 Open Model Thread Group 每档 90 秒，从 500、1000、1500 次/秒逐步加压，每档五轮。500 次/秒先备 10 张券，每张库存 6,000，并使用同一批 5,000 个账号；1000 次/秒备 20 张，1500 次/秒备 30 张。更高档按向上取整(速率 × 90 × 1.10 / 5000) 准备。每轮再生成一批新券。脚本打乱用户和券组合，组合只使用一次。每轮将券 ID 清单复制到发压机。

```bash
# 服务机
python3 perf/service.py coupon 6000 --count 10 > coupons-500-a.txt
python3 perf/throughput.py coupons-500-a.txt throughput-500-a.csv --seconds 150 &
python3 perf/observe.py cpu-500-a --seconds 150 &

# 发压机，在采样窗口内启动
python3 arrivals.py "$SERVICE_IP" 500 ~/users.csv coupons-500-a.txt tier-500-a --port "$PORT"
python3 report.py tier-500-a/result.jtl --open-model > tier-500-a/report.json
```

检查实际 RPS、前 15 秒后 P50、P99、错误率、全程错误和各券受理数。核对每张券到库和剩余库存（report.json 中该券受理数缺失时按 0 核对），同时观察 MQ 积压趋势、MySQL 行数增长率和发压机 CPU/GC。最高一档须实际达到目标速率、P99 达标、错误为零、落库一致、积压不持续增长。两台机器当天测试结束后导出结果，再在 ECS 控制台选择节省停机模式；释放前保存数据。


## 本机手动工具

测试登录需要显式加入 `local-test` 并设置独立的 `LOCAL_TEST_PASSWORD`，应用绑定回环且禁用转发头解析。它只读取固定的 `local-test:loadtest` 测试用户，适合本机直连。默认 dev、cloud、HA 部署不启用。

手动生成本机 JMeter CSV 时，先在隔离测试库执行 [测试用户种子 SQL](../config/mysql/optional/create_jmeter_users_1200.sql)，再提供 `MYSQL_USERNAME`、`MYSQL_PASSWORD` 以及与所测 Java 实例一致的 `SKY_JWT_USER_SECRET_KEY`。在仓库根目录执行：

```bash
mvn -pl sky-server -am -Dtest=JmeterTokenCsvGeneratorTest \
  -Dsurefire.failIfNoSpecifiedTests=false -DgenerateJmeterTokens=true test
```

生成文件位于被 Git 忽略的 `sql/test/generated/`，其中的 token 仅用于隔离环境。

[实测归档解读与优化过程](../../docs/performance-and-tuning.md)
