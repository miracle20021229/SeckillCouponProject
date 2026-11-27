# Sky Agent

餐饮订单系统的中文客服后端。Python 3.12、FastAPI、LangGraph 七节点、PostgreSQL checkpoint、Qdrant 中文混合检索。订单及用户的权威数据只由 Java API 提供，Agent 不直连 Java 业务数据库。

## 启动

一键联调从仓库根目录执行：

```bash
bash deploy/scripts/start-full-stack.sh
```

脚本启动 Java Single 部署、PostgreSQL、Qdrant 和 Agent，并从 Java Compose 配置共享用户 JWT 密钥。LLM 配置放在私有 `.env` 中。端口、健康检查与停止命令见 [全栈联调](../deploy/README.md#全栈联调single--agent)。

Java 已单独运行时，从本目录启动 Agent：

```sh
cp .env.example .env
# 填写与 Java 相同的用户 JWT 密钥，以及 LLM 配置
uv sync --frozen
docker compose up -d --wait db qdrant
uv run --frozen python -m scripts.rag_ingest
uv run --frozen uvicorn app.main:app --reload
```

先启动同一仓库的 Java 后端。`JAVA_BASE_URL` 默认为 `http://localhost:8080`。`SKY_JWT_USER_SECRET_KEY` 对应 Java 的用户 JWT 密钥；Python 与 Java 均对其 UTF-8 内容做 SHA-256 后使用 HS256。请求头默认 `authentication`，可通过 `JAVA_TOKEN_HEADER` 配置。

首次知识导入下载 `BAAI/bge-small-zh-v1.5`，输出 512 维归一化向量；需要访问 Hugging Face 或预先缓存模型。中文字符与二元词组生成稀疏向量，Qdrant 使用 RRF 融合。不使用英文重排器。知识回复直接摘录证据并附引用，不编造退款到账时间。

## 对话协议

```http
POST /agent/chat
Content-Type: application/json
authentication: <Java 用户 JWT>

{"message":"取消订单12345"}
```

首次请求省略 `conversation_id`；响应返回服务器生成的会话 ID。后续请求使用该 ID；不能使用其他用户的 ID。请求体里的 `user_id` 等额外字段不会覆盖 token 身份。

```json
{"message":"确认","conversation_id":"<上一次响应的 conversation_id>"}
```

取消返回 `pending_confirmation`，包含订单号、动作和到期时间。明确回复“确认”“是的”“确定”“确认取消”“确定取消”才执行。默认五分钟过期。其他回复放弃原动作；新问题重新进入意图理解，不保留挂起流程。确认前后均核验订单归属，执行前还要核验状态未变化。

当前仅接受本轮明示的订单号，或明确的“最近一单”等表达；不会把订单号当数据库 ID。订单号通过当前用户的分页历史解析，最多搜索最近 1000 条；列表展示最近 20 条。未指定订单时追问，不猜测目标。

## 业务与可靠性

- 待付款、待接单订单可取消；待接单无需商家审批，聊天仍需确认具体订单。已接单及后续状态不直接取消。
- Java 取消和接单使用数据库条件更新；重复取消返回已有结果，不重复处理。
- 本项目使用模拟支付。取消已付款订单时将支付状态记为模拟退款，不调用微信，不代表实际资金到账。未来接真实支付时必须另行设计退款状态、幂等与回调。
- 催单是写操作，即使 Java 接口使用 GET 也不会自动重试。同一用户同一订单默认 60 秒限频，PostgreSQL 保存限频元数据，跨会话、进程与重启生效。
- 读请求最多重试一次；写请求不自动重试。取消超时后查询状态；无法确定时回复未知结果。催单超时无法通过订单状态证明是否发送，保留未知结果且继续限频。
- 会话操作使用 PostgreSQL advisory lock 串行化。checkpoint 仅保存基础数据，不保存 JWT。旧 checkpoint 使用的类型不迁移，新版本使用 `sky-v2` 命名空间；旧会话须重新创建。
- 写操作输出结构化审计日志，包含用户、动作、订单、确认结果和 Java 调用结果分类；不记录 token 或完整订单响应。
- PostgreSQL 只保存 LangGraph checkpoint 和 `sky_agent_reminder_limits` 基础设施元数据，无旧业务表、长期记忆或租户表。旧数据不自动删库。
- `/health` 检查 checkpoint、知识 collection、Java 可达性，任一失败返回 503。知识 collection 须先导入。

## 验证

```sh
uv run --frozen pytest
make lint
# 在 sky-take-out 根目录执行
mvn -pl sky-server -am -Dtest=OrderAgentBoundaryTest -Dsurefire.failIfNoSpecifiedTests=false test
```

Python 测试使用 fake LLM、测试 embedding、mock Java 和内存 checkpoint/Qdrant，不需要真实资金服务。真实 PostgreSQL、Qdrant、LLM 联调需要启动相应服务。旧场景映射见 [迁移验收清单](docs/migration-test-matrix.md)。

更换 embedding 模型或切片规则时使用新的 `QDRANT_COLLECTION` 并重新导入；默认使用 `sky_knowledge_bge_zh_v1`，不复用旧向量索引。无需运行 Alembic 或 seed。

七节点职责、订单归属和写操作约束见 [Agent 设计与安全](../docs/agent-design-and-safety.md)。
