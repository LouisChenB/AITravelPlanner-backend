# Exports API

## POST `/trips/{trip_id}/exports`

创建导出任务。需要 `view` 权限。导出会在请求内同步完成，并写入 Supabase Storage 或响应文本内容。

请求字段：`export_type`、`title`、`include_budget`、`include_notes`、`style`。

`export_type` 支持：

- `text`
- `markdown`
- `pdf`
- `image_card`
- `calendar`
- `xiaohongshu`

响应字段：`id`、`trip_id`、`user_id`、`export_type`、`status`、`title`、`file_url`、`content`、`error`、`created_at`、`updated_at`。

当前实现中：

- `text` 和 `markdown` 返回 Markdown 文本到 `content`。
- `calendar` 返回 ICS 文本到 `content`。
- `xiaohongshu` 返回小红书文案到 `content`。
- `pdf` 和 `image_card` 上传到 Supabase Storage，成功后返回 `file_url`，失败时返回 `status: "failed"` 和 `error`。
- `pdf` 和 `image_card` 依赖 `SUPABASE_STORAGE_BUCKET` 对应的公开 Storage bucket；默认 migration 会创建 `travel-exports`。
- `style` 字段会被接收，但当前导出模板尚未使用该字段。

## GET `/exports/{export_id}`

查询导出任务状态或获取文本内容。只能查询当前用户自己创建的导出任务。
