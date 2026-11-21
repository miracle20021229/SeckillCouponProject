# Sky Agent 架构说明与流程图

## 1. 项目概览

Sky Agent 是 Python 3.12 实现的外卖订单对话服务。客户端通过 FastAPI 提交消息；服务端用 JWT 确定用户身份，由 LangGraph 编排订单查询、催单、取消确认和知识问答。sky-server 是订单业务的唯一权威来源；PostgreSQL 保存 LangGraph checkpoint 和催单限频元数据，Qdrant 保存知识向量，LLM 仅负责结构化意图分类。

```mermaid
flowchart LR
    Client["小程序 / Swagger"] -->|"HTTP POST /agent/chat；GET /health"| API["FastAPI"]
    API -->|"authentication: JWT"| Auth["JWT 鉴权\nHS256 / SHA-256(secret)"]
    Auth -->|"Principal.user_id 与 token"| Runtime["AgentRuntime\nconversation_id 归属校验\nPostgreSQL advisory lock"]
    Runtime -->|"state + runtime context"| Graph
    subgraph Graph["LangGraph（七个节点）"]
        LC["load_context"] --> UR["understand_request"]
        UR --> RO["resolve_order"]
        RO --> CF["confirm"]
        CF --> ET["execute_tool"]
        UR --> RK["retrieve_knowledge"]
        LC --> RP["respond"]
        UR --> RP
        RO --> RP
        CF --> RP
        ET --> RP
        RK --> RP
    end
    Runtime -->|"PostgresSaver checkpoint；JWT 不持久化"| PG[("PostgreSQL\ncheckpoint + sky_agent_reminder_limits")]
    ET -->|"HTTP + authentication JWT"| Java["Java sky-server\n订单接口 / MySQL"]
    RO -->|"historyOrders / orderDetail"| Java
    Java -->|"订单权威数据"| MySQL[("MySQL\n订单业务数据")]
    RK -->|"混合检索"| Qdrant[("Qdrant\nsky_knowledge_bge_zh_v1")]
    UR -->|"with_structured_output(Decision)"| LLM["OpenAI 兼容 LLM"]
    API -->|"健康检查"| Java
```

Agent 不在本地复制订单数据；所有订单归属和最新状态最终由 Java 校验。PostgreSQL 中的限频记录属于 Agent 基础设施元数据，不是订单业务表。LLM 返回的 `Decision` 只决定后续路由，不携带可直接执行的数据库主键。

## 2. 一次请求的完整生命周期

示例：用户发送“查一下我最近一单”。

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant Runtime
    participant Graph
    participant LLM
    participant Java
    Client->>API: POST /agent/chat + authentication JWT
    API->>API: SHA-256(secret) 派生 HS256 key 并验签，提取 userId
    API->>Runtime: run(principal, message, conversation_id)
    Runtime->>Runtime: 生成/校验 {userId}.{uuid} 与 sky-v2 thread_id
    Runtime->>Runtime: 获取该会话 PostgreSQL advisory lock
    Runtime->>Graph: get_state(thread_id)
    Graph-->>Runtime: checkpoint 快照（首次请求为空）
    Runtime->>Graph: invoke(新的初始 state, JWT runtime context)
    Graph->>Graph: load_context 校验身份与安全规则
    Graph->>LLM: 对“查一下我最近一单”生成 Decision
    LLM-->>Graph: {intent: order_detail, reference: latest}
    Graph->>Java: GET /user/order/historyOrders?page=1&pageSize=20
    Java-->>Graph: Result{code, msg, data.records}
    Graph->>Java: GET /user/order/orderDetail/{id}
    Java-->>Graph: Result{code, msg, data}
    Graph->>Graph: execute_tool 校验 userId 并组织订单结果
    Graph->>Graph: respond
    Graph-->>Runtime: 最终 state
    Runtime->>Runtime: 释放会话锁
    Runtime-->>API: AgentResponse{conversation_id, answer, pending_confirmation, citations}
    API-->>Client: HTTP 200 + JSON
```

读取 checkpoint 和执行图均在会话锁内，因此同一会话的并发请求会串行化。历史订单每页 20 条；“最近一单”按 Java 返回的第一页第一条解析，随后仍查询详情并核对用户归属。JWT 只经 runtime context 传给调用 Java 的节点，不写进 checkpoint state。

## 3. 七个节点的流向与路由条件

```mermaid
flowchart TD
    S([START]) --> LC["load_context"]
    LC -->|"有 answer"| RP["respond"]
    LC -->|"无 answer"| UR["understand_request"]
    UR -->|"有 answer"| RP
    UR -->|"intent ∈ TOOLS：list_orders / order_detail / remind / cancel"| RO["resolve_order"]
    UR -->|"intent == faq"| RK["retrieve_knowledge"]
    UR -->|"其他：human / chat / clarify"| RP
    RO -->|"有 answer"| RP
    RO -->|"无 answer 且 TOOLS[intent].confirmation 为真（仅 cancel）"| CF["confirm"]
    RO -->|"无 answer 且无需 confirmation"| ET["execute_tool"]
    CF -->|"confirmed 为真"| ET
    CF -->|"confirmed 为假"| RP
    ET --> RP
    RK --> RP
    RP --> E([END])
    classDef read fill:#d9edf7,stroke:#31708f,color:#123;
    classDef write fill:#fce8d5,stroke:#c46b16,color:#321;
    classDef knowledge fill:#e4f2df,stroke:#43803b,color:#132;
    classDef direct fill:#eee5f7,stroke:#79549a,color:#213;
    class RO read;
    class CF,ET write;
    class RK knowledge;
    class LC,UR,RP direct;
```

`load_context` 检查 state 和 runtime context 的 `user_id`、`conversation_id`，并用 `FORBIDDEN` 规则拦截要求绕过规则或冒充他人的表述。`understand_request` 输出 `Decision{intent, reference, order_number}`；LLM 异常时写入提示并将意图降级为 `clarify`。

`resolve_order` 对显式订单号要求号码出现在本轮原话，对最近订单引用要求原话包含“最近一单 / 最新订单 / 最后一单”等表达；之后通过分页 `historyOrders` 找到订单，再请求详情校验归属。取消仅允许 `status ∈ {1, 2}` 并建立绑定用户、动作、订单和状态的 `pending`。

`execute_tool` 对订单再次查询详情；订单列表逐条检查归属。催单要求 `status ∈ {2, 3, 4}` 并通过用户与订单维度的限频。`retrieve_knowledge` 失败时返回服务暂不可用提示；`respond` 统一处理结果并清理 `pending`、`confirmed`。

| 节点 | 职责与失败处理 |
|---|---|
| `load_context` | 校验 state/runtime 身份一致；命中中文 `FORBIDDEN` 模式时直接写入拒绝提示。 |
| `understand_request` | 调用结构化输出生成 `Decision`；异常时降级为 `clarify` 并提示补充信息。 |
| `resolve_order` | 对订单号/最近订单表述做原文校验，最多查 50 页、每页 20 条，再取详情和检查归属；失败写 `answer`。 |
| `confirm` | 用 `interrupt()` 暂停；确认回复仅允许规定短语，超 TTL 过期，其他回复标记 `abandoned`。 |
| `execute_tool` | 再查详情、复核状态与归属、执行 Java 工具；写操作在 `finally` 记录结构化审计日志。 |
| `retrieve_knowledge` | Qdrant 混合检索并生成摘录式答案；最多引用两段原文，失败时降级。 |
| `respond` | 优先返回已有 `answer`，否则格式化订单结果或固定话术，并清空确认状态。 |

## 4. 取消订单的确认流程：interrupt 与 resume

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant Runtime
    participant Graph
    participant Java
    participant PG as PostgreSQL
    Client->>API: 第一次 POST /agent/chat：“取消订单 12345”
    API->>Runtime: run(principal, message, conversation_id)
    Runtime->>PG: lock + get_state(thread_id)
    Runtime->>Graph: invoke(新 state)
    Graph->>Java: historyOrders + orderDetail
    Java-->>Graph: 订单归属、number、status=2
    Graph->>Graph: resolve_order 创建 pending
    Graph->>Graph: confirm 调用 interrupt()
    Graph-->>Runtime: interrupt {action, order_number, expires_at, message}
    Runtime-->>API: answer=确认提示语，pending_confirmation=interrupt 载荷
    API-->>Client: HTTP 200（第一次请求结束）
    Client->>API: 第二次 POST /agent/chat：“确认”
    API->>Runtime: run(principal, “确认”, 同一 conversation_id)
    Runtime->>PG: 锁内 get_state；snapshot.next == ("confirm",)
    Runtime->>Graph: invoke(Command(resume=“确认”))
    Graph->>Graph: 确认短语 + TTL 校验
    alt 确认
        Graph->>Java: GET /user/order/orderDetail/{id}（重新查状态/归属）
        Java-->>Graph: 状态未变且仍属于用户
        Graph->>Java: PUT /user/order/cancel/{id}
        Java-->>Graph: Result{code, msg, data}
        Graph->>Graph: finally 写 sky.audit 结构化日志
        Graph-->>Runtime: 取消成功答复
    else 算了
        Graph-->>Runtime: abandoned=true；标记已放弃，不调用取消接口
    else 插入新问题
        Graph-->>Runtime: abandoned=true；原确认放弃
        Runtime->>Graph: 若消息不是拒绝词，invoke(新初始 state) 作为新问题
        Graph-->>Runtime: 新问题的处理结果
    end
    Runtime-->>API: AgentResponse
    API-->>Client: HTTP 200 + JSON
```

确认是两次独立 HTTP 请求：第一次由 LangGraph checkpoint 保留 interrupt 状态，第二次在同一 `thread_id` 上通过 `Command(resume=message)` 恢复。默认 TTL 为 300 秒；仅 `确认`、`是的`、`确定`、`确认取消`、`确定取消`（允许末尾带 `。！!`）视为确认。

“算了”“取消”“不”“否”“不要”“不确认”“放弃”等被视作拒绝词；其他非确认回复会放弃旧动作，并作为新请求再跑一轮完整图。恢复后的执行再次读取详情，确保归属、订单 ID、动作、原状态和有效期均匹配，避免对变化后的订单执行取消。

## 5. Java 接口清单与校验

| Agent 方法 | HTTP 与路径 | 用途 / Agent 侧重试 | Java 实现与校验 |
|---|---|---|---|
| `history` | `GET /user/order/historyOrders?page=&pageSize=20` | 读；最多重试 1 次 | `orderPageQuery` 将 `BaseContext` 的 `userId` 写入查询条件，SQL 按 `order_time desc` 排序。 |
| `detail` | `GET /user/order/orderDetail/{id}` | 读；最多重试 1 次 | `orderDetailQueryById` 检查订单 `userId`；不属于当前用户或不存在时 `data` 为 `null`，Agent 返回“不存在或不属于当前用户”。 |
| `remind` | `GET /user/order/reminder/{id}` | 有副作用的写；不重试 | `requireOwnedOrder` 校验归属；仅状态 2、3、4 可催单；WebSocket 推送 `type=2`。 |
| `cancel` | `PUT /user/order/cancel/{id}` | 写；不重试 | `requireOwnedOrder` 校验归属；已取消时幂等成功；`cancelForUser` 限定 `id`、`user_id` 和 `status IN (1,2)`，设 `status=6`、`cancel_time=NOW()`，已付款时将 `pay_status` 设为 2；影响行数非 1 时复查，未取消则报状态错误。 |
| `reachable` | `GET /user/shop/status` | 健康检查；不重试 | 不需要 JWT；HTTP 状态码小于 500 视为 Java 可达。 |

```mermaid
flowchart LR
    Agent["Agent 方法"] --> H["history"]
    Agent --> D["detail"]
    Agent --> M["remind"]
    Agent --> C["cancel"]
    H -->|"GET /user/order/historyOrders"| I1["JwtTokenUserInterceptor\n解析 authentication；写入 BaseContext"]
    D -->|"GET /user/order/orderDetail/{id}"| I1
    M -->|"GET /user/order/reminder/{id}"| I1
    C -->|"PUT /user/order/cancel/{id}"| I1
    I1 --> Ctrl["OrderController"]
    Ctrl --> Svc["OrderServiceImpl\n分页 userId 过滤 / requireOwnedOrder"]
    Svc --> Q1["OrderMapper.pageQuery\norder_time desc"]
    Svc --> Q2["orderDetailQueryById\nuserId 归属检查"]
    Svc --> Q3["remind\nstatus ∈ {2,3,4}；WebSocket type=2"]
    Svc --> Q4["cancelForUser\nWHERE id + user_id + status IN (1,2)"]
    Q1 --> DB[("MySQL")]
    Q2 --> DB
    Q3 --> DB
    Q4 --> DB
    Reach["reachable"] -->|"GET /user/shop/status（无 JWT）"| Shop["ShopController"]
```

除 `/user/shop/status` 外，用户端 `/user/**` 请求由 `JwtTokenUserInterceptor` 解析 JWT 并把 `userId` 放入 `BaseContext`；`afterCompletion` 会清理上下文，避免线程复用串号。Agent 要求响应包装为 `Result{code,msg,data}` 且 `code == 1` 才成功。

读请求最多一次重试；Java 5xx 和超时会触发读重试。写请求不重试，超时或 5xx 会转成 `UnknownWriteOutcome`；取消时 Agent 会再查详情，若已是状态 6 则按已取消处理。催单虽然是 HTTP GET，因为会推送消息，同样按写操作处理。

```mermaid
flowchart TD
    Req["用户端 HTTP 请求"] --> Interceptor["JwtTokenUserInterceptor\n除 /user/shop/status 外验 JWT"]
    Interceptor -->|"校验通过：BaseContext.userId"| Controller["OrderController"]
    Controller --> Service["OrderServiceImpl"]
    Service --> Owned["requireOwnedOrder / userId 过滤"]
    Owned --> Mapper["OrderMapper 条件更新或查询"]
    Mapper --> MySQL[("MySQL")]
    Interceptor -->|"校验失败"| Reject["HTTP 401"]
```

## 6. 订单状态与 Agent 可执行操作

```mermaid
stateDiagram-v2
    [*] --> S2: 下单（status=2；pay_status=1，模拟支付）
    state "1 待付款" as S1
    state "2 待接单" as S2
    state "3 已接单" as S3
    state "4 派送中" as S4
    state "5 已完成" as S5
    state "6 已取消" as S6
    S1 --> S6: 用户经 Agent 取消（可取消）
    S2 --> S6: 用户经 Agent 取消（可取消）
    S2 --> S3: 商家接单（acceptPending 条件更新）
    S2 --> S6: 系统超时取消（OrderTask：待付款超 15 分钟）
    S3 --> S4: 商家开始派送
    S4 --> S5: 系统定时完成（派送中超过 60 分钟）
    note right of S2: Agent 可催单：status 2、3、4
    note right of S3: Agent 可催单：status 3、4
    note right of S4: Agent 可催单：status 4
```

查询对状态 1–6 均可执行。Agent 允许取消状态 1、2 的订单，允许催单状态 2、3、4 的订单；状态 3 及以后不能由用户 Agent 取消。当前 Java 下单实现直接设置 `status=2`、`pay_status=1`，因此状态 1 不是当前下单路径的起始状态。

Java 的 `acceptPending` 和 `cancelForUser` 是互斥的条件更新：前者要求 `status=2` 后置 3，后者要求 `status IN (1,2)` 后置 6。同一待接单订单上并发时，只有一个条件更新能成功。状态 1 的超时取消和状态 4 的自动完成由 `OrderTask` 定时处理。

## 7. RAG 知识问答链路

```mermaid
flowchart LR
    subgraph Offline["离线导入：make rag-ingest"]
        MD["app/knowledge/*.md"] --> Loader["loader 读取标题、来源"]
        Loader --> Chunk["chunking 按标题/段落切片（最多约 800 字符）"]
        Chunk --> Dense["bge-small-zh-v1.5\n512 维稠密向量"]
        Chunk --> Sparse["中文单字 + 二元词组\n稀疏向量"]
        Dense --> Store["写入 Qdrant collection\nsky_knowledge_bge_zh_v1"]
        Sparse --> Store
    end
    subgraph Online["在线检索：intent == faq"]
        Query["用户问题"] --> Prefix["添加 bge 查询前缀"]
        Prefix --> QDense["稠密召回 top 20"]
        Prefix --> QSparse["稀疏召回 top 20"]
        QDense --> RRF["RRF 融合并取前 4 条"]
        QSparse --> RRF
        RRF --> Answer["generate_answer\n最多 2 段原文 + citations"]
    end
    Store --> Qdrant[("Qdrant")]
    Qdrant --> QDense
    Qdrant --> QSparse
```

离线侧把中文知识 Markdown 按标题和段落切片，同时写入 512 维稠密向量及基于中文单字、二元词组的稀疏向量。在线侧分别召回 20 条后用 RRF 融合成 4 条候选。

最终答案采用摘录式生成，仅选最多两段检索原文并附来源引用，减少政策回答超出知识库证据的风险。没有证据时给出未找到可靠依据的提示；Qdrant 或生成链路异常时返回知识服务暂不可用提示。

## 8. 安全与可靠性设计要点

- LLM 只输出意图和订单引用线索，不直接执行操作；订单 ID 由服务端从用户订单历史解析，显式订单号必须出现在用户本轮原话中。
- 双层校验：Agent 在执行前重新查询详情、检查归属和当前状态；Java 的 `cancelForUser` 条件更新是取消并发竞争的最终权威。
- 写操作不自动重试，结果不确定时先查状态；催单接口虽为 GET 且有推送副作用，也按写操作处理。取消结果不确定时重新查询，状态 6 可作为已取消证据。
- 用户级隔离：`userId` 只从 `authentication` JWT 获取；`conversation_id` 格式为 `{userId}.{uuid}` 并绑定用户；同一会话由 PostgreSQL advisory lock 串行执行；JWT 仅放在 runtime context，不写入 checkpoint。
- 确认操作绑定 `user_id`、`action`、`order_id`、订单 `status` 和 `created_at`，默认 TTL 为 300 秒；只接受明确的中文确认短语。
- 所有写操作通过 `sky.audit` 记录结构化日志字段：`user_id`、`action`、`order_id`、`confirmation`、`java_result`。
- 本项目支付为模拟；取消已付款订单只将 `pay_status` 记录为 2（模拟退款），不调用微信资金接口。
- Java 用户请求拦截器会在请求结束时清理 `BaseContext`；Agent 仅把 PostgreSQL 用作 checkpoint 与催单限频，不保存订单业务数据。

## 9. 待确认

- `OrderMapper` 中 `cancelForUser` 与 `acceptPending` 的 SQL 条件更新已在当前 Java 工作树核对，未发现差异。
- `OrderTask` 超时取消查询 `status=1`（`PENDING_PAYMENT`）且订单时间早于 15 分钟；但当前用户下单代码直接创建 `status=2` 并模拟付款，因此该自动取消路径不会处理当前下单生成的待接单订单。此状态组合可能是历史逻辑，需业务侧确认。
- 用户提供的“Agent 取消仅 status 1、2 可操作”与 Java `cancelForUser` 的条件一致；Java 服务还对已取消订单提前幂等返回成功。
