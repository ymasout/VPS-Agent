# conversation-adapter

控制平面的模型网关适配器。控制平面把只读上下文 POST 过来，本服务调用一次模型
（默认 DeepSeek，任何 OpenAI 兼容的 `/chat/completions` 都可），把输出收敛成
控制平面能校验的固定 JSON 结构。

## 为什么单独一个服务

`CONVERSATION_API_KEY` / `DIAGNOSTIC_API_KEY` 只是控制平面访问本服务的 Bearer 口令，
不是模型厂商的密钥。厂商密钥只放在本容器的 `MODEL_API_KEY` 环境变量里，控制平面
（以及它的数据库、日志）永远接触不到厂商密钥。

## 接口

| 路径 | 对应控制平面配置 |
| --- | --- |
| `POST /answer` | `CONVERSATION_PROVIDER=http_json`、`CONVERSATION_API_URL=http://conversation-adapter:8080/answer` |
| `POST /diagnose` | `DIAGNOSTIC_PROVIDER=http_json`、`DIAGNOSTIC_API_URL=http://conversation-adapter:8080/diagnose` |
| `GET /healthz` | 容器健康检查 |

`/v1/answer`、`/v1/diagnose` 是同义别名。两者都要求 `Authorization: Bearer <ADAPTER_TOKEN>`。

## 输出收敛规则

- 只允许引用请求里出现过的 `citation_id` / `evidence_id`，未知引用被丢弃；
- `repository_basis=deployment` 且 `repository_deployment_relation != aligned` 的引用不能支撑 `facts`；
- `statement` 截断到 1000 字，`summary` 截断到 2000 字，列表最多 64 条；
- `confidence` / `risk` 只接受 `low|medium|high`，非法值降级为 `medium`；
- 会话建议用 `citation_ids`，诊断建议用 `prerequisites`（两套结构不同，混用会被控制平面拒绝）；
- 模型返回非 JSON 时自动修复重试一次，仍失败返回 502，控制平面把该轮标记为 `failed`。

## 配置

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `ADAPTER_TOKEN` | 空 | 与控制平面 `CONVERSATION_API_KEY` 相同 |
| `ADAPTER_REQUIRE_AUTH` | `true` | 为 `true` 且 `ADAPTER_TOKEN` 为空时，所有请求返回 503（失败关闭）；仅本地调试才设为 `false` |
| `MODEL_BASE_URL` | `https://api.deepseek.com` | OpenAI 兼容端点前缀 |
| `MODEL_NAME` | `deepseek-chat` | 实际模型名；请求里的 `ops-conversation` / `ops-diagnostic` 是占位名，会被忽略 |
| `MODEL_API_KEY` | 空 | 厂商密钥；为空时所有请求返回 503 |
| `MODEL_TIMEOUT_SECONDS` | 45 | 必须小于控制平面的 `CONVERSATION_TIMEOUT_SECONDS` / `DIAGNOSTIC_TIMEOUT_SECONDS` |
| `MODEL_MAX_OUTPUT_TOKENS` | 3072 | 单次输出上限 |
| `MAX_CONTEXT_BYTES` | 262144 | 单次请求正文上限（应为 `CONVERSATION_MAX_CONTEXT_BYTES` 的两倍内） |

## 部署

适配器不参与控制平面那五个 digest-pinned 服务的发布流程，用独立 compose 文件管理，
加入控制平面的默认网络：

```bash
cd /opt/vps-agent/deployments/<commit>/deploy
docker compose --env-file .env.production -f compose.adapter.yaml up -d --build
```

然后把控制平面的 `.env.production` 改成：

```dotenv
CONVERSATION_PROVIDER=http_json
CONVERSATION_API_URL=http://conversation-adapter:8080/answer
DIAGNOSTIC_PROVIDER=http_json
DIAGNOSTIC_API_URL=http://conversation-adapter:8080/diagnose
DIAGNOSTIC_API_KEY=<与 CONVERSATION_API_KEY 相同>
MODEL_API_KEY=<厂商密钥>
CONVERSATION_TIMEOUT_SECONDS=60
DIAGNOSTIC_TIMEOUT_SECONDS=60
```

再 `docker compose --env-file .env.production -f compose.production.yaml up -d --no-deps api` 让控制平面读到新配置。

## 本地验证

```bash
python -m pytest apps/conversation-adapter/tests -q
```
