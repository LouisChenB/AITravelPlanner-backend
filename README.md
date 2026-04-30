# AI 旅行规划师后端

基于 `docs/requirements.md` 生成的 Python/FastAPI 后端，实现账号鉴权、AI 行程规划、地图与天气、外部攻略导入、费用预算、多人协作、版本历史、同步事件和导出分享等核心能力。

## 技术栈

- Web 框架：FastAPI
- 数据库与认证：Supabase Auth + Supabase PostgreSQL + Supabase Storage
- AI：Kimi API
- 地图/天气：高德开放平台 API
- 语音：科大讯飞语音识别适配入口
- 导出：Markdown/Text、PDF、图片卡片、ICS、小红书文案
- 异步任务：本地 in-process 队列抽象，生产可替换 Celery/RQ

## 项目结构

```text
app/
  api/v1/routes/        # REST API 路由
  core/                 # 配置、异常、日志、安全对象
  infrastructure/       # Supabase/PostgREST、Storage、任务队列适配
  schemas/              # Pydantic 请求/响应契约
  services/             # 业务服务与外部服务编排
docs/api/               # 按模块拆分的 API 文档
supabase/migrations/    # Supabase PostgreSQL schema 与 RLS
tests/                  # 单元测试
```

## 本地启动

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

本地 `.env` 默认开启 `DEV_AUTH_ENABLED=true`。未配置 Supabase 时，可通过邮箱登录接口拿到 `dev:<email>` token，也可以直接使用：

```http
Authorization: Bearer dev:demo@example.com
```

生产环境必须把 `DEV_AUTH_ENABLED=false`，并配置 Supabase、Kimi、高德和讯飞相关密钥。

## 数据库初始化

在 Supabase SQL Editor 或迁移工具中执行：

```sql
-- supabase/migrations/001_initial_schema.sql
```

迁移会创建业务表、版本表、同步事件表、导出任务表、RLS 策略和索引。后端默认通过 service role 调用 PostgREST，并在服务层再次校验计划所有者/协作者权限。

## 环境变量

`.env.example` 包含完整变量说明。核心变量：

- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `KIMI_API_KEY`
- `AMAP_API_KEY`
- `IFLYTEK_APP_ID`
- `IFLYTEK_API_KEY`
- `IFLYTEK_API_SECRET`

## API 入口

- OpenAPI: `http://localhost:8000/api/v1/openapi.json`
- Swagger UI: `http://localhost:8000/api/v1/docs`
- ReDoc: `http://localhost:8000/api/v1/redoc`
- 模块文档：`docs/api/`

## 常用流程

1. `POST /api/v1/auth/email/signup` 或 Supabase 手机验证码登录。
2. `GET /api/v1/users/profile` 初始化用户资料。
3. `POST /api/v1/agent/generate-itinerary` 根据旅行需求生成并保存行程。
4. `GET /api/v1/trips/{trip_id}/itinerary` 查看地图/时间轴所需数据。
5. `POST /api/v1/trips/{trip_id}/expenses` 记录费用。
6. `GET /api/v1/trips/{trip_id}/expenses/analysis` 查看预算分析。
7. `POST /api/v1/trips/{trip_id}/imports/text` 导入小红书文本。
8. `POST /api/v1/trips/{trip_id}/exports` 导出 PDF、图片、文本或小红书文案。

## 降级行为

为了保证本地可运行：

- 未配置 Supabase 时使用内存数据库，仅用于开发。
- 未配置 Kimi 时使用本地规则解析需求、生成行程、处理导入内容。
- 未配置高德时返回带 `fallback=true` 的结构化结果。
- 讯飞 WebSocket 识别保留适配器入口；费用语音接口可直接传 `transcript`。

这些降级不替代生产集成，生产验收应配置真实外部服务。

## 测试与检查

```bash
ruff check .
pytest
```

