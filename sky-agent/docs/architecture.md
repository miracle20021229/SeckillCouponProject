# Sky Agent 架构

```mermaid
flowchart TD
    S([START]) --> L[load_context]
    L -->|身份和安全检查通过| U[understand_request]
    L -->|拒绝| R[respond]
    U -->|订单操作| O[resolve_order]
    U -->|政策问题| K[retrieve_knowledge]
    U -->|闲聊、追问、人工引导| R
    O -->|取消| C[confirm]
    O -->|查询或催单| E[execute_tool]
    O -->|未找到或拒绝| R
    C -->|明确确认且未过期| E
    C -->|放弃或过期| R
    E --> R
    K --> R
    R --> F([END])
```

`confirm` 通过 LangGraph interrupt 暂停。API 在同一用户、同一会话的锁内使用 Command(resume=...) 恢复；插入新问题会放弃原确认后开启新一轮图执行。一个图仍只有七个业务节点。

身份来自 JWT 的 userId；Java 密钥派生规则与 Python 一致。JWT 位于 LangGraph runtime context，不进入持久化 state。数据库主键只由 Java 订单历史/详情解析；模型输出的订单号必须来自用户本轮文本。

Python 的 PostgreSQL 与 Java 的业务数据库职责分离：前者保存 checkpoint 和催单限频元数据，后者拥有订单状态和模拟支付状态。Python 不导入 SQLAlchemy，不复制订单业务表。会话锁与 checkpoint 使用独立连接池，避免持锁请求耗尽 checkpoint 连接。

写请求无自动重试。取消依赖 Java 的条件更新防止与接单竞争；Python 的执行前检查只用于尽早发现变化，不能取代 Java 最终校验。催单超时后保持限频，不能从订单状态反推是否已提醒。

RAG：中文 Markdown → 切片 → bge-small-zh-v1.5 稠密向量 + 中文字符/二元词组稀疏向量 → Qdrant RRF → 带来源的原文摘录。新 collection 与旧英文/哈希向量索引隔离。

详细架构说明与 Mermaid 流程图见 [agent-flow.zh-CN.md](agent-flow.zh-CN.md)。
