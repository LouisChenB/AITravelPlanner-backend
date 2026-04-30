# AGENTS.md

本文件为后续在本仓库工作的编码 Agent 提供约定。

## 项目事实

- 后端框架是 FastAPI，应用入口为 `app/main.py`。
- 所有业务 API 位于 `/api/v1`，路由文件在 `app/api/v1/routes/`。
- 请求/响应模型必须放在 `app/schemas/`。
- 业务逻辑必须放在 `app/services/`，路由层只做参数接收、依赖注入和响应返回。
- 外部系统适配放在 `app/services/external.py` 或 `app/infrastructure/`。
- Supabase schema 与 RLS 在 `supabase/migrations/001_initial_schema.sql`。
- 模块 API 文档在 `docs/api/`，新增或修改接口时必须同步更新。

## 关键约束

- 产品不支持游客模式。除 `/health`、`/ready` 和认证接口外，业务接口必须依赖 `get_current_user`。
- 生产环境必须使用 Supabase Auth；`DEV_AUTH_ENABLED=true` 只能用于本地开发。
- 旅行计划、费用、AI 记忆、导入内容、协作、导出任务都必须绑定用户或计划权限。
- 不要在代码中硬编码 API Key。新增配置必须写入 `.env.example`。
- Kimi、高德、讯飞等外部能力必须通过适配器封装，并提供清晰错误或降级结果。
- 不要把路由层写成大业务函数；复用服务层。

## 推荐开发流程

1. 先读 `docs/requirements.md` 和对应 `docs/api/*.md`。
2. 修改 schema，再修改 service，最后挂路由。
3. 涉及表结构时同步更新 Supabase migration 和文档。
4. 运行 `ruff check .` 与 `pytest`。
5. 如果无法配置外部服务，至少验证本地降级路径。

## 权限模型

计划所有者拥有管理员权限。协作者权限分为：

- `view`
- `comment`
- `expense`
- `edit`
- `admin`

服务层以 `TripService.get_trip(..., permission=...)` 或 `ensure_permission` 做二次校验，不能只依赖前端或 RLS。
