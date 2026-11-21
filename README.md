# Sky：苍穹外卖 + 智能客服 Agent + Redis 秒杀券

一个以「外卖点餐」为业务主线的后端项目，由三部分组成：

| 模块 | 位置 | 技术栈 | 一句话说明 |
| --- | --- | --- | --- |
| 传统后端 | `sky-server` | Spring Boot · MyBatis · MySQL · Redis · RocketMQ · WebSocket | 菜品浏览、购物车、下单、商家接单派送、统计报表 |
| Redis 秒杀券 | `sky-server/.../seckill` | 独立秒杀 Redis · Lua · RocketMQ 事务消息 | 高并发领券：Redis 原子预扣、MQ 异步落库、失败治理与对账 |
| 智能客服 Agent | `sky-agent` | Python 3.12 · FastAPI · LangGraph · PostgreSQL · Qdrant | 自然语言查订单、催单、取消订单（需确认）、知识问答 |

> 所有流程图都以 Mermaid 写在本文中，GitHub 会直接渲染；PNG 备份在 [`docs/diagrams/`](docs/diagrams/)。

**目录**

- [1. 总体业务说明](#1-总体业务说明)
- [2. 智能客服 Agent](#2-智能客服-agent)
- [3. 传统后端](#3-传统后端)
- [4. Redis 秒杀券](#4-redis-秒杀券)
- [5. 目录结构与启动](#5-目录结构与启动)

---

## 1. 总体业务说明

- **用户**通过微信小程序浏览菜品、加购物车、下单、领取秒杀券，也可以和客服 Agent 对话查询或取消订单。
- **商家**通过管理端 Web 维护菜品/套餐/秒杀活动，接收 WebSocket 来单提醒并接单、派送。
- **sky-server** 是订单与优惠券的唯一权威数据源；Agent 不直连业务库，只以用户身份调用 sky-server 接口。
- **两个 Redis 实例职责分离**：普通 Redis 做展示缓存（可淘汰），秒杀 Redis 存库存与领取证据（`noeviction`、AOF、主从 + Sentinel）。
- **RocketMQ** 承担三类消息：秒杀领取事务消息、秒杀失败治理/补偿消息、展示缓存失效广播。

<!-- diagram: 00-overview -->
```mermaid
flowchart LR
    subgraph Client["客户端"]
        MP["微信小程序<br/>用户"]
        WEB["管理端 Web<br/>商家"]
    end

    subgraph Agent["sky-agent（Python）"]
        AG["FastAPI + LangGraph<br/>客服对话"]
    end

    NG["Nginx<br/>反向代理 / 负载均衡"]

    subgraph Server["sky-server（Spring Boot，可多实例）"]
        BIZ["传统业务<br/>菜品 · 购物车 · 订单 · 报表"]
        SK["秒杀券<br/>Lua 预扣 + 事务消息"]
    end

    subgraph Infra["基础设施"]
        MYSQL[("MySQL<br/>业务事实")]
        CR[("普通 Redis<br/>展示缓存")]
        SR[("秒杀 Redis<br/>库存 / 领取证据")]
        MQ[["RocketMQ"]]
    end

    subgraph AgentInfra["Agent 依赖"]
        PG[("PostgreSQL<br/>checkpoint")]
        QD[("Qdrant<br/>知识向量")]
        LLM["LLM<br/>意图识别"]
    end

    MP --> NG
    WEB --> NG
    MP -->|对话| AG
    NG --> BIZ
    NG --> SK
    AG -->|"用户 JWT 调订单接口"| BIZ
    AG --- PG
    AG --- QD
    AG --- LLM
    BIZ --> MYSQL
    BIZ --> CR
    SK --> SR
    SK --> MQ
    MQ -->|异步落库| MYSQL
```

**请求入口与鉴权**

| 路径 | 拦截器 | 身份来源 |
| --- | --- | --- |
| `/admin/**`（除登录） | `JwtTokenAdminInterceptor` | 员工 JWT → `BaseContext` |
| `/user/**`（除登录、店铺状态） | `JwtTokenUserInterceptor` | 用户 JWT → `BaseContext`，请求结束清理 ThreadLocal |
| `POST /agent/chat` | sky-agent `JWT 依赖` | 与 Java 共用用户 JWT 密钥，`user_id` 只取自 token |

---

## 2. 智能客服 Agent

代码：`sky-agent/app/agent/`

**设计原则：LLM 只负责“听懂”，不负责“执行”。** LLM 输出结构化 `Decision{intent, reference, order_number}`；订单 ID 由服务端在当前用户的订单历史中解析；写操作前重新校验归属与状态；取消必须经过用户明确确认。

### 2.1 一次对话请求的生命周期

<!-- diagram: 10-agent-lifecycle -->
```mermaid
flowchart TD
    REQ["POST /agent/chat<br/>authentication: 用户 JWT"] --> AUTH{"JWT 验签"}
    AUTH -->|失败| R401["401"]
    AUTH -->|成功| CONV["生成或校验 conversation_id<br/>格式 userId.uuid，必须属于当前用户"]
    CONV --> LOCK["获取 PostgreSQL advisory lock<br/>同一会话串行执行"]
    LOCK --> SNAP{"读取 checkpoint<br/>上次停在哪？"}
    SNAP -->|"无挂起"| FRESH["新 state 跑完整图"]
    SNAP -->|"停在 confirm"| RESUME["Command(resume=本次消息)<br/>恢复确认节点"]
    SNAP -->|"停在其他节点"| DENY["拒绝自动重放写操作<br/>提示新建会话"]
    RESUME -->|"原动作被放弃，且本次消息不是拒绝词"| FRESH
    RESUME --> RESP["AgentResponse<br/>answer · pending_confirmation · citations"]
    FRESH --> RESP
```

### 2.2 LangGraph 七节点路由

实线是主路径；虚线表示节点已经写入 `answer`（拦截、无法解析、状态不允许等），直接短路到 `respond`。

<!-- diagram: 11-agent-graph -->
```mermaid
flowchart TD
    START([START]) --> LC["load_context<br/>身份一致性校验 · 越权话术拦截"]
    LC --> UR["understand_request<br/>LLM 结构化输出 Decision"]
    UR -->|"list_orders / order_detail<br/>remind / cancel"| RO["resolve_order<br/>在用户订单历史中定位订单<br/>查详情校验归属"]
    UR -->|faq| RK["retrieve_knowledge<br/>Qdrant 混合检索 · 摘录式回答"]
    RO -->|"cancel：需要确认"| CF["confirm<br/>interrupt 挂起，等待用户回复"]
    RO -->|"查询 / 催单"| ET["execute_tool<br/>再查详情复核 → 调 Java 接口"]
    CF -->|"明确确认且未过期"| ET
    ET --> RP["respond<br/>组织回复 · 清理确认状态"]
    RK --> RP
    LC -.->|命中拦截| RP
    UR -.->|"闲聊 / 转人工 / 澄清 / LLM 异常"| RP
    RO -.->|"订单不存在 / 不属于用户 / 状态不允许"| RP
    CF -.->|"拒绝 / 超时 / 插入新问题"| RP
    RP --> END_([END])

    classDef read fill:#d9edf7,stroke:#31708f,color:#123
    classDef write fill:#fce8d5,stroke:#c46b16,color:#321
    classDef know fill:#e4f2df,stroke:#43803b,color:#132
    class RO read
    class CF,ET write
    class RK know
```

| 节点 | 职责 | 失败处理 |
| --- | --- | --- |
| `load_context` | 校验 state 与 runtime 的 `user_id`、`conversation_id` 一致；拦截“绕过规则 / 冒充他人”类表述 | 写入拒绝提示 |
| `understand_request` | `with_structured_output(Decision)` 识别意图 | LLM 异常降级为 `clarify` |
| `resolve_order` | 订单号必须出现在本轮原话；“最近一单”取历史第一条；查详情校验归属；`cancel` 仅允许状态 1、2 并生成绑定用户/动作/订单/状态的 `pending` | 追问或说明原因 |
| `confirm` | `interrupt()` 返回确认提示；恢复时校验确认短语与 TTL（默认 300s） | 拒绝/过期/新问题 → 放弃原动作 |
| `execute_tool` | 执行前再查详情；催单要求状态 2、3、4 且 60s 限频；写操作写 `sky.audit` 审计日志 | 写操作不自动重试，结果不确定时查状态 |
| `retrieve_knowledge` | 稠密 + 稀疏召回各 20 条，RRF 融合取 4 条，最多摘录 2 段原文附引用 | 返回“知识服务暂不可用” |
| `respond` | 统一格式化结果 | — |

### 2.3 取消订单：两次 HTTP 请求的确认流程

<!-- diagram: 12-agent-cancel -->
```mermaid
sequenceDiagram
    autonumber
    actor U as 用户
    participant A as sky-agent
    participant J as sky-server

    U->>A: “取消订单 12345”
    A->>J: historyOrders + orderDetail
    J-->>A: 订单属于该用户，status=2
    A->>A: resolve_order 生成 pending（绑定用户/订单/状态，TTL 5 分钟）
    A->>A: confirm 调用 interrupt()，checkpoint 保存挂起状态
    A-->>U: 请回复“确认”以取消订单 12345

    U->>A: “确认”（同一 conversation_id）
    A->>A: Command(resume) 恢复，校验确认短语与 TTL
    A->>J: orderDetail（再次核对归属与状态未变化）
    A->>J: PUT /user/order/cancel/{id}
    Note over J: UPDATE ... WHERE id AND user_id AND status IN (1,2)<br/>已取消则幂等成功
    alt 成功
        J-->>A: code=1
        A-->>U: 已取消
    else 超时 / 5xx（写操作不重试）
        A->>J: orderDetail 查询最终状态
        A-->>U: status=6 视为已取消，否则回复“结果未知”
    end
```

### 2.4 知识问答（RAG）

<!-- diagram: 13-agent-rag -->
```mermaid
flowchart LR
    subgraph Offline["离线导入"]
        MD["knowledge/*.md"] --> CH["按标题 / 段落切片"]
        CH --> DV["bge-small-zh 稠密向量"]
        CH --> SV["中文单字 + 二元词组稀疏向量"]
    end
    DV --> QD[("Qdrant")]
    SV --> QD
    subgraph Online["在线检索（intent = faq）"]
        Q["用户问题"] --> HY["稠密 top20 + 稀疏 top20"]
        HY --> RRF["RRF 融合取 4 条"]
        RRF --> ANS["摘录 ≤ 2 段原文 + 引用"]
    end
    QD --> HY
```

---

## 3. 传统后端

代码：`sky-server/src/main/java/com/sky/`

### 3.1 用户下单到商家完成

<!-- diagram: 20-backend-order -->
```mermaid
flowchart TD
    subgraph User["用户端（小程序）"]
        LOGIN["微信登录<br/>code → openid，新用户自动注册，签发 JWT"]
        BROWSE["浏览分类 / 菜品 / 套餐<br/>多级缓存读取（见 3.3）"]
        CART["购物车<br/>同款商品数量累加"]
        SUBMIT["提交订单 @Transactional<br/>校验地址簿 · 配送距离 ≤ 5km · 购物车非空<br/>写 orders + order_detail，清空购物车"]
        LOGIN --> BROWSE --> CART --> SUBMIT
    end

    SUBMIT --> PAID["模拟支付：订单直接为<br/>待接单 + 已支付"]
    PAID --> WS["WebSocket 推送来单提醒（type=1）"]

    subgraph Merchant["商家端（管理端 Web）"]
        DECIDE{"接单？"}
        CONFIRM["接单<br/>条件更新 WHERE status=2"]
        DELIVERY["派送"]
        COMPLETE["完成"]
        REJECT["拒单 → 已取消"]
        DECIDE -->|是| CONFIRM --> DELIVERY --> COMPLETE
        DECIDE -->|否| REJECT
    end

    WS --> DECIDE
```

用户在订单生命周期中还可以：**取消**（状态 1、2，条件更新防并发）、**催单**（状态 2、3、4，WebSocket type=2）、**再来一单**（订单明细回填购物车）。这三个动作也是 Agent 调用的接口。

### 3.2 订单状态机

<!-- diagram: 21-backend-order-state -->
```mermaid
stateDiagram-v2
    state "1 待付款" as S1
    state "2 待接单" as S2
    state "3 已接单" as S3
    state "4 派送中" as S4
    state "5 已完成" as S5
    state "6 已取消" as S6

    [*] --> S2: 提交订单（模拟支付）
    [*] --> S1: 预留状态（当前下单不经过）
    S1 --> S6: 用户取消 / 超时 15 分钟自动取消
    S2 --> S3: 商家接单
    S2 --> S6: 用户取消 / 商家拒单
    S3 --> S4: 商家派送
    S4 --> S5: 商家完成 / 每日 1 点自动完成
    S5 --> [*]
    S6 --> [*]
```

> 接单（`status=2 → 3`）与用户取消（`status IN (1,2) → 6`）都是数据库条件更新，并发时只有一个能成功。

### 3.3 展示数据多级缓存（菜品 / 套餐 / 秒杀券列表）

读路径：Caffeine（L1）→ 普通 Redis 逻辑过期（L2）→ MySQL。写路径：事务提交后精确失效 + MQ 广播。

**读路径**

<!-- diagram: 22-backend-cache-read -->
```mermaid
flowchart TD
    R0["查询请求"] --> L1{"L1 Caffeine 命中？"}
    L1 -->|命中| RET(["返回"])
    L1 -->|"未命中<br/>同实例同 key 只加载一次"| L2{"L2 普通 Redis 状态"}
    L2 -->|未过期| RET
    L2 -->|已逻辑过期| OLD["先返回旧值<br/>后台线程加锁重建"]
    L2 -->|"key 缺失 / 损坏"| MUTEX["Redisson 互斥锁<br/>单请求查 MySQL 重建<br/>空结果也缓存，防穿透"]
    L2 -->|Redis 不可用| DB["降级直查 MySQL"]
    MUTEX --> RET
```

**写路径**

<!-- diagram: 23-backend-cache-write -->
```mermaid
flowchart TD
    W0["管理端修改菜品 / 套餐 @Transactional"] --> EV["发布 DisplayCacheInvalidationEvent"]
    EV -->|AFTER_COMMIT| EVICT["清本机 L1<br/>持与重建相同的锁删除 L2"]
    EVICT --> BC[["RocketMQ 广播"]]
    BC --> ALL["每个实例清 L1 并再删一次 L2"]
    BC -.->|广播失败| TTL["短 L1 TTL 兜底"]
```

### 3.4 其他后端能力

| 能力 | 实现 |
| --- | --- |
| 店铺营业状态 | 普通 Redis `status` 键，用户端可匿名查询 |
| 来单 / 催单提醒 | `WebSocketServer` 广播给商家端 |
| 定时任务 | `OrderTask`：每分钟取消超时 15 分钟的待付款订单；每天 1 点完成派送中订单 |
| 工作台 / 报表 | 营业额、用户、订单、销量 Top10 统计 |
| 公共字段填充 | `@AutoFill` + AOP 自动写创建/更新时间与操作人 |
| 文件上传 | 阿里云 OSS |

---

## 4. Redis 秒杀券

代码：`sky-server/src/main/java/com/sky/seckill/`

**核心思路：用户请求只走 Redis，MySQL 异步落库；MySQL 是最终事实，Redis 是预扣证据。** 任何一步失败都有明确去向：重试、隔离、待对账，最后由定时任务按证据修复。

### 4.1 全景

<!-- diagram: 30-seckill-overview -->
```mermaid
flowchart LR
    P1["① 活动预热<br/>MySQL → 秒杀 Redis"] --> P2["② 用户领取（同步）<br/>事务半消息 + Lua 原子预扣"]
    P2 --> P3["③ 异步落库<br/>Consumer 单事务写 MySQL"]
    P3 -->|失败| P4["④ 失败分级<br/>重试 / 隔离 / 待对账"]
    P4 --> P5["⑤ 对账修复<br/>单条对账 · 受控修复 · 活动总账"]
```

秒杀 Redis 中每个活动三个 key（`{couponId}` 为 hash tag，保证 Lua 访问的 key 落在同一 slot）：

| Key | 类型 | 内容 |
| --- | --- | --- |
| `seckill:coupon:{id}:activity` | Hash | `status` `startTime` `endTime` `stock` `cleanupTime` |
| `seckill:coupon:{id}:users` | Set | 已领取的 userId（一人一单） |
| `seckill:coupon:{id}:claims` | Hash | `claimId → userId`（事务回查与对账证据） |

### 4.2 活动管理与 Redis 同步

<!-- diagram: 31-seckill-warmup -->
```mermaid
flowchart TD
    ADMIN["管理端：新增 / 修改（仅停用态）/ 启停"] --> TX[("MySQL 事务<br/>seckill_coupon")]
    TX -->|"AFTER_COMMIT<br/>SeckillCouponChangedEvent"| LSN["SeckillCouponCacheListener"]
    BOOT["应用启动 ApplicationReady"] --> INIT["SeckillCouponStartupInitializer"]

    LSN -->|"增改：只刷列表<br/>启停：列表 + 活动 Hash"| SYNC["SeckillCouponCacheSyncService<br/>始终以 MySQL 为准重建"]
    INIT -->|"预热列表<br/>未结束活动快照缺失才重建"| SYNC

    SYNC --> LIST["可领取列表缓存<br/>普通 Redis · 逻辑过期 30s"]
    SYNC --> ACT["秒杀 Redis 活动 Hash<br/>启用：全量初始化<br/>停用：只改 status"]

    SYNC -.->|任一步失败| CMP[["补偿 Topic"]]
    CMP --> CC["CompensationConsumer<br/>再次调用同步服务，失败由 Broker 重试"]
```

### 4.3 用户领取（同步链路）

<!-- diagram: 32-seckill-claim -->
```mermaid
sequenceDiagram
    autonumber
    actor U as 用户
    participant S as ClaimService
    participant B as RocketMQ Broker
    participant L as TransactionListener
    participant R as 秒杀 Redis

    U->>S: POST /user/seckillCoupon/claim/{id}
    S->>S: 取 userId，生成 claimId(UUID)
    S->>B: sendInTransaction 发送半消息（消费者不可见）
    B-->>L: executeLocalTransaction
    L->>R: EVAL seckillCoupon.lua
    Note over R: 未初始化 3 → 停用 4 → 未开始 5 → 已结束 6<br/>SISMEMBER 已领 2 → 库存不足 1<br/>HINCRBY stock -1 · SADD users · HSET claims
    R-->>L: 返回码
    alt 0 成功
        L-->>B: COMMIT（消息对 Consumer 可见）
        S-->>U: 返回 claimId，“领取中”
    else 1 ~ 6 业务失败
        L-->>B: ROLLBACK（半消息丢弃）
        S-->>U: 已抢完 / 限领一张 / 未开始 …
    else Redis 异常或超时
        L-->>B: UNKNOWN
        S-->>U: 提交失败，请稍后查看券包或重试
        B->>L: 稍后异步 checkLocalTransaction（可能在另一实例）
        L->>R: claims 中是否有该 claimId？
        L-->>B: 有 → COMMIT，无 → ROLLBACK
    end
    U->>S: GET /claim/{claimId}/status 轮询结果
```

领取结果查询 `getClaimStatus`：`user_coupon` 有记录 → **SUCCESS**；治理表为 `QUARANTINED` / `MANUAL_REQUIRED` → **FAILED**；其他情况一律 **PROCESSING**（不泄露其他用户的 claimId 是否存在）。

### 4.4 异步落库与失败分级

<!-- diagram: 33-seckill-consume -->
```mermaid
flowchart TD
    MSG[["主 Topic 领取消息"]] --> CHK{"解码 / 必填字段 / 版本"}
    CHK -->|不合法| QUA
    CHK -->|合法| TX["persist() 单个 MySQL 事务<br/>① claimId 已存在 → 幂等成功<br/>② coupon + user 已领过 → 冲突<br/>③ UPDATE stock-1 WHERE stock > 0<br/>④ INSERT user_coupon（唯一索引）"]
    TX -->|成功| ACK(["ACK"])
    TX -->|异常| POL{"RetryPolicy 分类"}

    POL -->|"瞬时 DB 异常<br/>首次唯一键竞争"| RETRY["抛出异常<br/>Broker 延迟重投（≤ 5 次）"]
    POL -->|"Redis 已扣但 MySQL 库存冲突<br/>用户已领过 · 券不存在<br/>重试后唯一键仍冲突"| REC["RECONCILE"]
    POL -->|"非瞬时 DB 异常<br/>claimId 冲突 · 未知异常"| QUA["QUARANTINE"]

    RETRY -->|重试耗尽| DLQ[["死信队列"]] --> DLC["DeadLetterConsumer"]
    REC --> GOV
    QUA --> GOV
    DLC --> GOV[["治理 Topic<br/>同步发送成功后才 ACK 原消息"]]
    GOV --> FC["FailureConsumer<br/>幂等写入 seckill_coupon_claim_failure"]
```

### 4.5 失败治理状态机（对账 6A + 修复 6B）

`ReconciliationTask` 每 30 秒执行：先对账（6A）再修复（6B）。每条记录都通过 **CAS + 租约** 抢占，多实例不会重复处理，实例宕机后租约过期可被接管。

<!-- diagram: 34-seckill-governance -->
```mermaid
stateDiagram-v2
    [*] --> RECONCILE_PENDING: RECONCILE
    [*] --> DEAD_LETTERED: 重试耗尽
    [*] --> QUARANTINED: QUARANTINE

    RECONCILE_PENDING --> PROCESSING: 6A 抢占
    DEAD_LETTERED --> PROCESSING: 6A 抢占
    RECHECK_PENDING --> PROCESSING: 退避到期

    PROCESSING --> RESOLVED: MySQL 已有该 claimId
    PROCESSING --> REPAIR_PENDING: Redis claims 与 users 证据完整
    PROCESSING --> RECHECK_PENDING: 证据暂缺且未超 30 分钟
    PROCESSING --> MANUAL_REQUIRED: 证据冲突或超时

    REPAIR_PENDING --> REPAIRING: 6B 抢占
    REPAIRING --> RESOLVED: 复用 persist 补落库并二次核验
    REPAIRING --> REPAIR_PENDING: 瞬时异常，退避重试
    REPAIRING --> MANUAL_REQUIRED: 业务冲突或次数耗尽

    QUARANTINED --> [*]: 人工处理
    MANUAL_REQUIRED --> [*]: 人工处理
    RESOLVED --> [*]
```

### 4.6 活动总账核对（6C）

<!-- diagram: 35-seckill-settlement -->
```mermaid
flowchart TD
    T["SettlementTask（每分钟第 15 秒）"] --> NEW["为已结束活动创建结算记录"]
    NEW --> GRAB{"CAS + 租约抢占"}
    GRAB -->|未抢到| SKIP["跳过"]
    GRAB -->|抢到| SNAP["读取快照<br/>MySQL：总库存、剩余库存、领取数<br/>Redis：剩余库存、users 数、claims 数<br/>未解决治理记录数"]
    SNAP --> OK{"已领数量全部相等<br/>且未解决治理数 = 0？"}
    OK -->|是| CON["CONSISTENT"]
    OK -->|否，活动结束 < 2 小时| RCK["RECHECK_PENDING<br/>等待对账修复后再核对"]
    OK -->|否，活动结束 ≥ 2 小时| MAN["MANUAL_REQUIRED 告警"]
```

“已领数量全部相等”指：`总库存 − MySQL 剩余 = MySQL 领取数 = Redis users 数 = Redis claims 数 = 总库存 − Redis 剩余`。

### 4.7 可靠性要点

| 风险 | 处理 |
| --- | --- |
| 超卖 | Lua 单线程原子判断 + 扣减；MySQL 再用 `WHERE stock > 0` 条件扣减 |
| 一人多单 | Redis `users` 集合 + MySQL `(coupon_id, user_id)` 唯一索引 |
| Redis 扣了但消息没发出 | 事务消息：Lua 成功才 COMMIT，异常走 Broker 回查 `claims` |
| 消息重复消费 | `claimId` 幂等：已存在直接成功 |
| 落库失败 | 分级：瞬时重试 → 死信；可修复 → 待对账；不可修复 → 隔离 |
| 治理消息丢失 | 治理 Topic 同步发送成功才 ACK 原消息，否则原消息重投 |
| Redis 数据丢失 | 秒杀 Redis `noeviction` + AOF；HA 部署一主两从 + Sentinel、`min-replicas-to-write=1`；启动时按 MySQL 修复活动快照 |
| 多实例并发治理 | 治理记录 CAS 抢占 + 租约 + processing token |

---

## 5. 目录结构与启动

```text
.
├── sky-server/        # Spring Boot 主服务（传统业务 + seckill 包）
├── sky-common/        # 工具类、CacheClient、JWT、异常
├── sky-pojo/          # Entity / DTO / VO
├── sky-agent/         # Python 客服 Agent
├── sql/               # 初始化与迁移脚本
├── deploy/            # Docker Compose（dev / single / ha）与脚本
└── docs/diagrams/     # 流程图 PNG 备份（由 README 自动生成）
```

- 后端部署与本机开发：[`deploy/README.md`](deploy/README.md)
- Agent 启动与对话协议：[`sky-agent/README.md`](sky-agent/README.md)
- 重新导出流程图：`python3 docs/diagrams/render.py`（需要 Node.js，自动通过 npx 调用 mermaid-cli）
