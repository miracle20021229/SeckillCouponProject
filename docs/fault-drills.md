# 高可用与故障注入演练

2026-11-25，Asia/Singapore，单次本地演练。数据来自 `fault-drill-20261125/README-drill.md`，对照同目录的 Sentinel 时间线、应用与 Broker 日志、MySQL 审计和 Redis 最终快照。

| 故障 | 注入方式 | 实测恢复 | 最终核验 |
| --- | --- | --- | --- |
| Redis 主节点退出 | 停止旧主 | 5.113212 s 客观下线，**5.830287 s** 提升从节点，5.890605 s 首条切主日志 | 库存 98、2 个用户、2 条流水，样本丢失 0 |
| Redis 失去健康副本 | 切主后停止最后一个从节点 | 停止命令返回后 **0.136980 s** 观测到首次拒写，含 CLI 探测耗时 | 返回 `NOREPLICAS`，探针值仍为 `baseline` |
| 半消息有 Redis 证据 | 真 Lua 预扣后客户端回调返回 `UNKNOWN` | **23.978859 s** 回查，**24.013268 s** 首次落库可见 | `COMMIT_MESSAGE`，新增 1 条领取 |
| 半消息无 Redis 证据 | 跳过预扣，回调返回 `UNKNOWN` | **23.941477 s** 回查，25.980664 s 完成零落库复核 | `ROLLBACK_MESSAGE`，匹配 0 条 |
| 消费库存冲突 | Redis 预扣后人为令 MySQL 条件扣减为零行 | 0.057866 s 进入治理，**47.656751 s** 到 `RESOLVED` | 库存和领取账本一致 |
| 可重试异常与死信 | 针对演练流水的 MySQL 触发器，SQLSTATE `40001`、错误号 1213 | 21.037634 s 首次观测治理记录，**53.807297 s** 到 `RESOLVED` | 库存和领取账本一致 |

## 环境与计时边界

Redis 使用仓库的 HA 拓扑，一主两从与三个 Sentinel。数据库和消息链路位于独立 Compose 项目。原单机 Broker 在当次演练中以 253 退出，消息场景改用同镜像默认配置的独立 Broker。两个应用 JAR 的 SHA-256 一致，业务源码未为演练修改。临时 JVM 首次使用 UTC，数据库为 UTC+8，正式样本统一为 UTC+8。单次本地结果用于验证恢复路径。

Redis 从 Docker 旧主退出时间及 Sentinel 日志计时。消息场景从发送到 Broker 回查、首次 SELECT 可见或观察到治理状态，使用单调时钟。MySQL 可见性轮询间隔为 50 ms。

## Sentinel 切主与拒写

1. 初始库存 100，写入两个模拟领取样本后库存 98。旧主由 `docker stop` 停止，容器退出时间 17:09:49.125630884。
2. +5.113212 s 首次客观下线，+5.830287 s 从节点提升；从客观下线到提升经过 0.717075 s。
3. +5.890605 s 出现首条切主日志，+12.086118 s 第三个 Sentinel 记录切主。三个查询均返回新主 `172.30.55.22:6379`。
4. 核对活动库存、用户集合及流水哈希。停止唯一健康从节点后，`min-replicas-to-write=1` 阻止写入，已存在的探针值保持原值。

归档证据为 `redis-timeline.tsv`、`redis-before.json`、`redis-result.json` 与三个 `sentinel-*-full.log`。

## Broker 半消息回查

临时 Java 入口加载真实 Spring 配置和应用类，包装客户端事务回调。JVM 在故障注入过程中保持运行，注入点是本地事务结果未知。Broker 配置查询确认回查周期 30 秒、事务超时 6 秒，实际观测从每条消息发送开始。

- `drill-tx-commit` 执行真实 Lua，写出领取证据后返回 `UNKNOWN`。Broker 调用应用原有 `checkLocalTransaction`，读取证据后提交，消费者新增 1 行。
- `drill-tx-rollback` 跳过预扣后返回同一状态。应用回查返回回滚，等待约 2 秒再复核 MySQL，匹配行数为 0。

归档证据为 `Drill.java`、`transaction-repair.log`、`broker-topic-setup.log`、`broker-timing-config.log` 和 `mysql-final.tsv`。

## 失败治理、CAS 与租约

- **库存冲突。** `drill-stock-repair` 的 Redis 预扣成功，MySQL 条件扣减返回 0 行。产品消费者把 `MYSQL_STOCK_CONFLICT` 转入治理 Topic，确认治理记录存在、领取表为空后，仅恢复人为制造的库存故障。恢复库存至补写完成经过 47.597041 s。
- **死信。** `drill-dead-letter` 使用仅匹配该流水的触发器注入可重试异常，临时最大重消费次数为 1，实际投递两次（`reconsumeTimes=0,1`）。死信消费者转发至治理 Topic。治理表 `delivery_attempts=6` 源于该消费者按默认预算取下限。撤掉触发器至补写完成经过 32.764705 s。

保留应用默认的 30 秒调度周期和候选最小等待时间。6A 从 `RECONCILE_PENDING` 或 `DEAD_LETTERED` CAS 抢占为 `PROCESSING`，持有对账租约。Redis evidence 匹配后进入 `REPAIR_PENDING`。6B 再以独立 token 和租约抢占为 `REPAIRING`，执行前向补写后进入 `RESOLVED`。

| UTC+8 时序 | 库存冲突 | 死信 |
| --- | --- | --- |
| 待治理 | 17:16:12.456919 | 17:17:27.244851 |
| 对账抢占 | 17:17:00.005785 | 17:18:00.006178 |
| Redis 证据确认 | 17:17:00.013155 | 17:18:00.014730 |
| 修复抢占 | 17:17:00.016391 | 17:18:00.017714 |
| 前向修复成功 | 17:17:00.026053 | 17:18:00.027313 |

两例各执行 1 次对账和 1 次修复。初始库存 10，MySQL 和 Redis 剩余均为 9，MySQL 领取数及唯一用户数、Redis users 与 claims 数均为 1。归档证据为 `mysql-final.tsv`、`redis-final.txt`、`transaction-repair.log` 和 `dead-letter.log`。

## 收尾与复验

演练使用隔离卷和临时数据，完成后清理演练记录、停止演练容器并保留卷。归档 `cleanup.log` 核对运行中演练容器为 0，原有 5 个 dev 数据卷均保留。重做时使用独立数据库、Broker 和 Redis 样本，按同一时钟记录切换、回查、修复及最终账本。

- [部署与基础验证](../deploy/README.md)
- [事务回查与对账状态机](architecture.md)
- [容量压测与账本口径](performance-and-tuning.md)
