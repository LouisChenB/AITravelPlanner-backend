# Exports API

## POST `/trips/{trip_id}/exports`

创建导出任务。支持同步生成或异步生成。

```json
{
  "export_type": "pdf",
  "title": "成都 4 日行程单",
  "include_budget": true,
  "include_notes": true,
  "style": "clean",
  "async_export": false
}
```

`export_type` 支持：

- `text`
- `markdown`
- `pdf`
- `image_card`
- `calendar`
- `xiaohongshu`

响应：

```json
{
  "id": "uuid",
  "trip_id": "uuid",
  "user_id": "uuid",
  "export_type": "pdf",
  "status": "completed",
  "file_url": "/tmp/ai-travel-planner/exports/...",
  "content": null
}
```

## GET `/exports/{export_id}`

查询导出任务状态或获取文本内容。

