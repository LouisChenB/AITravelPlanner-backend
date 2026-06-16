# AI 旅行规划师后端

基于 `docs/requirements.md` 生成的 Python/FastAPI 后端，实现用户名密码鉴权、AI 行程规划、地图与天气、外部攻略导入、费用预算、多人协作、版本历史、同步事件和导出分享等核心能力。运行依赖维护在 `requirements.txt` 和 `pyproject.toml`。

## 技术栈

- Web 框架：FastAPI
- 数据库与存储：Supabase PostgreSQL + Supabase Storage
- AI：当前 `.env` 使用 Qwen 兼容 OpenAI 接口
- 地图/天气：高德开放平台 API
- 语音识别：科大讯飞语音听写 WebAPI
- 导出：Markdown/Text、PDF、图片卡片、ICS、小红书文案

## 项目结构

```text
app/
  api/v1/routes/        # REST API 路由
  core/                 # 配置、异常、日志、安全对象
  infrastructure/       # Supabase/PostgREST、Storage 适配
  schemas/              # Pydantic 请求/响应契约
  services/             # 业务服务与外部服务编排
docs/api/               # 按模块拆分的 API 文档
supabase/migrations/    # Supabase PostgreSQL schema 与 RLS
```

## 启动

使用 Conda：

```bash
conda create -n AITravelPlanner python=3.11
conda activate AITravelPlanner
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

或使用 Python 内置 `venv`：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

如果需要以可编辑包方式开发，也可以使用 `pip install -e .`，依赖版本与 `requirements.txt` 保持一致。

当前登录只支持用户名密码，账号、密码哈希和会话均存储在数据库中：

```http
POST /api/v1/auth/login
{"username": "<username>", "password": "<password>"}
```

默认演示用户：

- 用户名：`demo`
- 密码：`demo123456`

运行业务接口前必须配置 Supabase；当前大模型提供商、高德和科大讯飞按功能启用，未配置时对应接口会返回清晰错误或失败任务。

## 数据库初始化

在 Supabase SQL Editor 或迁移工具中执行：

```sql
-- supabase/migrations/001_initial_schema.sql
```

迁移会创建认证用户表、认证会话表、业务表、版本表、同步事件表、导出任务表、`travel-exports` Storage bucket、RLS 策略和索引。后端默认通过 service role 调用 PostgREST，并在服务层再次校验计划所有者/协作者权限。

新增用户时，先生成密码哈希，再写入 `auth_users.password_hash`：

```bash
python -c "from app.services.auth import hash_password; print(hash_password(input()))"
```

## 环境变量

`.env.example` 包含完整变量说明。核心变量：

- `APP_NAME`
- `APP_VERSION`
- `API_PREFIX`
- `LOG_LEVEL`
- `LOG_FORMAT`
- `LOG_FILE_PATH`
- `ALLOWED_ORIGINS`
- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `SUPABASE_STORAGE_BUCKET`
- `LLM_PROVIDER`：当前示例为 `qwen`
- `QWEN_API_KEY`
- `QWEN_BASE_URL`
- `QWEN_MODEL`
- `QWEN_TIMEOUT_SECONDS`
- `AMAP_API_KEY`
- `AMAP_BASE_URL`
- `IFLYTEK_APP_ID`
- `IFLYTEK_API_KEY`
- `IFLYTEK_API_SECRET`
- `IFLYTEK_IAT_URL`
- `IFLYTEK_IAT_TIMEOUT_SECONDS`

## 日志与追踪

后端默认输出普通文本日志，时间戳使用东八区，并同时写入 `logs/app.log`。本地日志文件使用带 BOM 的 UTF-8，方便 Windows 工具直接显示中文。可通过 `LOG_LEVEL` 控制级别；如需机器解析，可设置 `LOG_FORMAT=json` 切换为 JSON 行日志；可通过 `LOG_FILE_PATH` 调整或关闭本地日志文件。系统环境变量优先级高于 `.env`，如果终端里曾经导出过 `LOG_FORMAT=json`，需要先执行 `unset LOG_FORMAT` 或改为 `export LOG_FORMAT=text`。每个请求都会生成或透传 `X-Request-ID`，响应头和错误响应中会返回同一个 ID，便于前端报错与后端日志关联。

日志覆盖请求完成、业务异常、未处理异常、认证审计、权限拒绝、协作权限变更、导出任务、Supabase/Storage 和大模型/高德/讯飞外部调用。日志只记录必要元数据，避免记录密码、token、API Key、音频内容和完整用户输入。

## API 入口

- OpenAPI: `http://localhost:8000/api/v1/openapi.json`
- Swagger UI: `http://localhost:8000/api/v1/docs`
- ReDoc: `http://localhost:8000/api/v1/redoc`
- 模块文档：`docs/api/`

## 常用流程

1. `POST /api/v1/auth/login` 获取登录态。
2. `GET /api/v1/users/profile` 初始化用户资料。
3. `POST /api/v1/agent/generate-itinerary` 根据旅行需求生成并保存行程。
4. `GET /api/v1/trips/{trip_id}/itinerary` 查看地图/时间轴所需数据。
5. `POST /api/v1/trips/{trip_id}/expenses` 记录费用。
6. `GET /api/v1/trips/{trip_id}/expenses/analysis` 查看预算分析。
7. `POST /api/v1/trips/{trip_id}/imports/text` 或 `/imports/url` 导入攻略内容。
8. `POST /api/v1/trips/{trip_id}/exports` 导出 PDF、图片、文本或小红书文案。

## 外部服务要求

为了避免生成假业务数据：

- 未配置 Supabase 时返回外部服务错误，不写入替代业务数据。
- 未配置 `LLM_PROVIDER` 对应的大模型 Key 时，需求解析、行程生成、Agent 对话、攻略解析和语音记账结构化解析会返回外部服务错误。
- 未配置高德时，地点、路线、天气、地址解析会返回外部服务错误。
- 语音转文字由后端调用科大讯飞语音听写 WebAPI；费用语音记账再由当前大模型提供商结构化提取金额和分类。
- PDF 与图片导出必须上传到 Supabase Storage；上传失败时导出任务返回 `status: "failed"` 和 `error`。

## 检查

```bash
ruff check .
```
