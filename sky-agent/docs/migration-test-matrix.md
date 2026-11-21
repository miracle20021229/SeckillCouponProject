# 精简改造验收

旧测试迁移保留行为，不保留旧业务实现。

| 旧测试 | 新测试与保留行为 |
|---|---|
| authorization | test_auth：JWT 验签、过期、Java SHA-256 密钥、身份不可由请求覆盖、会话归属 |
| checkpointing | test_graph：跨 runtime 恢复、用户隔离、确认消费、token 不写入 checkpoint |
| policies / workflow_interruption | test_confirm / test_graph：中文确认、拒绝、插话、过期、重复确认 |
| decision_compiler | test_resolve_order：虚构订单号、归属、最近一单、缺失目标 |
| tools / idempotency | test_java_client / test_execute_tool：超时、有限重试、写入不重试、未知结果、催单限频 |
| agent | test_graph / test_rag：七节点路径、LLM 降级、中文检索、证据引用 |

退款、工单、多租户、长期记忆、运维 UI 测试随已取消功能退出。
Java OrderAgentBoundaryTest 覆盖归属、待付款/待接单取消、重复取消、取消与接单竞争和催单。
当前支付/退款均为模拟，不调用微信资金接口。
