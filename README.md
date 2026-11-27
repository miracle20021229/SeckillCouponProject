# 高并发餐饮订单秒杀与受控执行智能客服系统

![Java 17](https://img.shields.io/badge/Java%2017-b07219) ![Spring Boot](https://img.shields.io/badge/Spring%20Boot-46851a) ![MySQL 8.0](https://img.shields.io/badge/MySQL%208.0-286284) ![Redis Sentinel](https://img.shields.io/badge/Redis%20Sentinel-b33b33) ![RocketMQ 5](https://img.shields.io/badge/RocketMQ%205-3d5c89) ![FastAPI](https://img.shields.io/badge/FastAPI-007568) ![LangGraph](https://img.shields.io/badge/LangGraph-435960) ![Qdrant](https://img.shields.io/badge/Qdrant-a52e4f)

<p align="center"><a href="docs/architecture.md">架构全景与状态机</a> ｜ <a href="docs/performance-and-tuning.md">压测与调优实录</a> ｜ <a href="docs/fault-drills.md">高可用故障演练</a> ｜ <a href="docs/agent-design-and-safety.md">Agent 安全设计</a> ｜ <a href="deploy/README.md">部署与全栈联调</a></p>

Spring Boot 提供餐饮订单、领券与运营接口，FastAPI + LangGraph 提供订单查询、催单、确认取消和知识问答。
秒杀通过 Redis Lua 原子预扣与 RocketMQ 事务消息衔接异步落库，通过回查、幂等消费和对账收敛账本。
基础点餐 CRUD 底座演进自开源餐饮外卖原型，高并发秒杀一致性治理、多级缓存、容器高可用编排及 LangGraph 智能客服均为独立设计与实现。

## 工程指标

| 场景 | 实测 | 核验 |
| --- | --- | --- |
| 10,000 突发 | HTTP P99 **409 ms**，范围 392–423 ms | 全量受理并对账 5/5，零错误 |
| 15,000 突发 | HTTP P99 **1,250 ms**，范围 654–1,947 ms | 全量受理并对账 5/5，零错误 |
| 20,000 突发 | HTTP P99 **1,797 ms** | 历史单轮、不同配置，全量受理、零错误、Redis 与 MySQL 各余 4,000 |
| 低库存，5,000 次争抢 100 张券 | MySQL 行锁 **6,596 QPS / 706 ms** → Lua + 事务消息 **11,136 QPS / 396 ms** → 开预检查 **14,793 QPS / 287 ms** | 各档 3 轮，100 成功、4,900 售罄，零超卖、零重复 |
| 持续写入，目标 500 RPS | 实到 496.6 RPS，HTTP P99 **2 ms** | 5/5 无持续积压，短时峰值 10，停压后归零 |
| 持续写入，目标 1,000 / 1,500 RPS | HTTP P99 **4 / 5 ms**，落库可见 P99 上界约 **13.8 / 61.9 s** | 压测期间持续积压，停压后 Broker 快照归零；1,000 RPS 档有 6 笔回执失败但已落库 |
| 展示多级缓存 | **28,645.8 QPS**，无缓存到 L1 + L2 的 P99 **18.57 → 8.53 ms** | 热点过期 1,000 并发成功，MySQL 仅回源 1 次 |
| 本地故障演练 | Sentinel 提升 **5.83 s**，半消息回查约 **24.0 s**，对账修复约 **48–54 s** | 验证无健康副本时拒写、事务提交与回滚、库存冲突及死信补写 |

压测为阿里云同 VPC 私网结果，服务机 16 vCPU / 32 GiB，发压机 4 vCPU / 8 GiB。
多轮延迟和吞吐用中位数，低库存延迟列为 P99。故障演练使用本地独立环境。
完整样本和口径见[压测复盘](docs/performance-and-tuning.md)与[故障演练报告](docs/fault-drills.md)。

## 总体架构

<!-- diagram: readme-overview -->
```mermaid
flowchart LR
    Client["小程序 / 管理端"] --> Gateway["Nginx"]
    Gateway --> Java["Spring Boot / sky-server"]
    Client -->|客服对话| Agent["FastAPI + LangGraph"]
    Agent -->|用户 JWT / 订单 API| Java
    Agent --> PG[("PostgreSQL checkpoint")]
    Agent --> Q[("Qdrant 知识库")]
    Agent --> Model["LLM 意图识别"]
    Java --> Local["Caffeine L1"]
    Local --> Cache[("展示 Redis L2")]
    Cache -.回源.-> DB[("MySQL 业务账本")]
    Java -->|Lua| Redis[("秒杀 Redis")]
    Java -->|事务消息 / 治理 / 失效广播| MQ["RocketMQ"]
    MQ -->|消费者 / 幂等落库| Java
    Java --> DB
```

- Java 管理订单状态、优惠券库存与用户归属，对用户端、商家端和 Agent 提供明确的 API。
- 展示路径按 Caffeine → Redis → MySQL 查找，热点逻辑过期可返回旧值并触发单次重建。
- 管理端变更后失效 Redis，RocketMQ 广播通知各 Java 实例清理本地 L1。
- 秒杀库专存库存、领取用户和流水证据。HA 模式使用一主两从与 Sentinel，健康副本不足时拒写。
- Agent 通过 Java API 读取和更新业务；PostgreSQL 保存对话与限频元数据，Qdrant 存储知识索引。

## 秒杀事务与对账

<!-- diagram: readme-seckill -->
```mermaid
sequenceDiagram
    actor U as 用户
    participant API as Java API / 事务监听器
    participant MQ as RocketMQ
    participant R as 秒杀 Redis
    participant C as 消费者 / 对账任务
    participant DB as MySQL
    U->>API: POST 领取
    opt 已开启预检查
        API->>R: 只读资格判断，业务拒绝直接返回
    end
    API->>MQ: 发送事务半消息
    API->>R: Lua 原子校验、扣库存、记录用户与 claimId
    alt 预扣成功
        API->>MQ: COMMIT
        API-->>U: claimId / 领取中
    else 明确业务拒绝
        API->>MQ: ROLLBACK
        API-->>U: 售罄 / 已领等
    else 本地结果未知
        MQ->>API: Broker 异步回查
        API->>R: 查询 claimId 证据
        API-->>MQ: 根据证据提交或回滚
    end
    MQ->>C: 投递已提交消息
    C->>DB: 幂等写领取记录 + 条件扣库存
    opt 冲突或重试耗尽
        C->>MQ: 治理 Topic
        C->>DB: CAS 抢占与租约，对账后补写或转人工
    end
    U->>API: 按已知 claimId 查询结果
```

领取回执表示异步受理。客户端持有 `claimId` 时查询 `GET /user/seckillCoupon/claim/{claimId}/status`。
传输失败可能发生在写入之后。拿不到回执时先查券包核对，避免盲目重放写请求。
最终核验覆盖 MySQL 库存差、唯一领取、Redis 两类证据、Redis 库存及 MQ 积压。
消费者分类、活动状态、CAS 租约与总账流程见[系统架构](docs/architecture.md)。

## LangGraph 受控执行

<!-- diagram: readme-agent -->
```mermaid
flowchart TD
    Start([START]) --> Load["load_context"]
    Load --> Intent["understand_request"]
    Intent -->|订单业务| Resolve["resolve_order"]
    Intent -->|FAQ| RAG["retrieve_knowledge"]
    Resolve -->|取消| Confirm["confirm"]
    Resolve -->|查询 / 催单| Execute["execute_tool"]
    Confirm -->|明确确认且有效| Execute
    Execute --> Reply["respond"]
    RAG --> Reply
    Load -.拦截.-> Reply
    Intent -.澄清 / 降级.-> Reply
    Resolve -.归属或状态校验失败.-> Reply
    Confirm -.过期 / 拒绝 / 新问题.-> Reply
    Reply --> End([END])
```

- **身份**　Java 与 Agent 共享用户 JWT 密钥。会话与用户绑定，请求正文中的身份字段不覆盖验签结果。
- **决策**　LLM 返回结构化意图。服务端从当前用户的订单历史解析目标，Java 根据用户身份执行归属与状态校验。
- **写入**　取消需要跨请求的显式确认，确认绑定用户、订单、动作及原状态。催单通过 PostgreSQL 限频。
- **不确定结果**　写请求超时后避免自动重放。取消查询最新状态，催单保留未知结果及限频记录。
- **知识**　稠密与稀疏召回经 RRF 融合，回答摘录来源。检查点与审计日志排除 JWT。

更多约束和异常分支见 [Agent 设计与安全](docs/agent-design-and-safety.md)。

## 瓶颈诊断与调优

1. 预热初期 Java 每请求 CPU 仍在下降。改用 8 轮、共 40,000 次独立预热，末两轮 **344.2 → 338.0 μs/请求**，变化 **1.80%**。
2. 历史 20,000 突发采样总量 **26.330 vCPU·s**，Nginx 占 **56.97%**，Java **29.39%**，Broker **7.96%**。保留事务消息，优先处理网关连接和热路径成本。
3. Nginx 的 128 MiB 上限触发 15 次 OOM kill。失败轮客户端观测到 307 次成功，而 MySQL 确认 857 单。正式轮把 Nginx 上限提至 1 GiB，并扩充文件描述符、连接数、上游长连接与访问日志缓冲。
4. Java 复用按密钥派生的签名对象与解析器，高频正常日志降级。压测档保留 Redis AOF everysec，关闭 RDB 定时快照，并解除指定中间件 CPU 配额。
5. 1,000 / 1,500 RPS 的受理速率超过单条消费与落库速率，积压体现了削峰成本。下一步可对比批量拉取、批量落库与合并库存扣减。

各项改动、可复验命令、账本口径和逐档实测见[压测与调优](docs/performance-and-tuning.md)。

## 全栈快速启动

本地需要 Docker Compose、Java 17 构建环境、Python 3.12 和 uv。构建脚本可用 Docker 内的 Maven。
从仓库根目录执行：

```bash
bash deploy/scripts/start-full-stack.sh
```

脚本复用 `single` 部署，首次缺少 JAR 时自动构建。Java 已改动时，先运行 `bash deploy/scripts/build-app.sh` 刷新 JAR。
Agent 在本机前台运行，PostgreSQL 与 Qdrant 用独立 Compose 项目，首次知识导入需要可用的模型缓存或联网下载。
LLM 相关配置从私有 `sky-agent/.env` 读取，可由 `sky-agent/.env.example` 初始化。
脚本从 Java Compose 配置读取同一用户签名密钥，并将 Agent 的 Java 地址指向发布端口。

```bash
curl --fail http://127.0.0.1:8000/health
bash deploy/scripts/verify.sh single
```

`Ctrl+C` 停止前台 Agent。下面的命令停止容器并保留数据卷：

```bash
docker compose --project-directory sky-agent stop
bash deploy/scripts/stop.sh single
```

IDE 开发、单机、HA 和双后端模式的端口及数据卷说明见[部署手册](deploy/README.md)。
对话请求与确认协议见 [Agent 使用手册](sky-agent/README.md)。

## 回归测试

```bash
mvn test
mvn -pl sky-server -am -Dtest=OrderAgentBoundaryTest,SeckillCouponInspectionTests,LocalTestLoginControllerTest \
  -Dsurefire.failIfNoSpecifiedTests=false test
(cd sky-agent && uv run --frozen pytest)
```

Java 测试覆盖订单归属、状态竞争、秒杀巡检与测试登录 Profile。
Python 测试用可控的 LLM、Java 与持久化替身覆盖路由和工具边界。
JMeter Token CSV 生成器需要显式启用及隔离测试数据，详见[压测操作手册](deploy/perf/README.md)。

## 仓库导航

| 路径 | 内容 |
| --- | --- |
| [sky-server](sky-server/) | Spring Boot、订单流转、秒杀事务与对账 |
| [sky-common](sky-common/) / [sky-pojo](sky-pojo/) | 缓存、JWT、公用组件与数据结构 |
| [sky-agent](sky-agent/) | FastAPI、LangGraph、知识库与 Python 回归 |
| [deploy](deploy/) / [sql](sql/) | Compose、配置、脚本、初始化与迁移 SQL |
| [docs](docs/) | 架构、调优、演练、Agent 边界与图源 |

更多状态机见[详细架构](docs/architecture.md)，图形备份见[图集](docs/diagrams/)。
