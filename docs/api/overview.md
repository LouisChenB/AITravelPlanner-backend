# API 总览

基础路径：`/api/v1`

除 `GET /health`、`GET /ready`、`POST /auth/login` 和可选 token 的 `POST /auth/logout` 外，其他接口都需要：

```http
Authorization: Bearer <access-token>
```

当前登录入口：

```http
POST /api/v1/auth/login
```

`GET /auth/me` 虽属于认证模块，但需要 `Authorization`。

## 健康检查

```http
GET /api/v1/health
```

返回 `{"status": "ok"}`。

```http
GET /api/v1/ready
```

返回 `status`、`supabase_configured`、`amap_configured`，以及一个历史保留的大模型配置状态字段。当前 `.env` 使用 Qwen 时，`ready` 仍不会返回 Qwen 配置状态；当前实现也不在 `ready` 响应中返回科大讯飞配置状态。

## 权限等级

旅行计划所有者拥有管理员权限。协作者权限按等级递增：

`view < comment < expense < edit < admin`

需要某一级权限的接口，所有更高等级权限也可访问。例如需要 `expense` 的费用写入接口，`edit` 和 `admin` 也可访问。

## 模块

- `auth.md`：用户名密码登录、退出、当前用户。
- `users.md`：用户资料、同行人、AI 长期记忆。
- `trips.md`：旅行计划、复制、归档、版本历史、版本对比。
- `itinerary.md`：每日行程、地点项目、拖拽排序。
- `agent.md`：需求解析、AI 生成行程、多轮对话、动态调整、预算守护。
- `speech.md`：后端调用科大讯飞语音听写 WebAPI 进行语音转文字。
- `expenses.md`：费用记录、语音记账、预算分析、分摊。
- `imports.md`：小红书/外部攻略导入、结构化提取、合并进计划。
- `maps.md`：高德地点搜索、周边、路线、天气、地理编码。
- `collaboration.md`：协作者、评论、分享链接、同步事件。
- `exports.md`：文本、PDF、图片卡片、ICS、小红书文案导出。

## 通用错误格式

错误响应字段：`error.code`、`error.message`、`error.details`、`error.request_id`。

后端会为每个请求生成或透传 `X-Request-ID`，并在响应头和错误响应中返回该值。前端或排障系统应保留该 ID，用于关联后端日志；默认日志格式为文本，可通过 `LOG_FORMAT=json` 切换为 JSON 行日志。

常见错误码：

- `unauthorized`: 未登录或 token 无效。
- `forbidden`: 当前用户没有计划权限。
- `not_found`: 资源不存在。
- `validation_error`: 请求参数或业务校验失败。
- `external_service_error`: Supabase、大模型提供商、高德、科大讯飞或 Storage 调用失败。
