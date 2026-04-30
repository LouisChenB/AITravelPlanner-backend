# Imports API

## POST `/trips/{trip_id}/imports/text`

导入小红书或其他攻略正文，提取地点、餐厅、酒店、拍照点、避坑提醒和可信度说明。

```json
{
  "platform": "xiaohongshu",
  "raw_text": "第一天去宽窄巷子，晚上吃火锅，熊猫基地需要早起...",
  "source_url": "https://example.com/post",
  "user_instruction": "帮我改成轻松版"
}
```

## POST `/trips/{trip_id}/imports/url`

导入帖子链接。平台限制抓取时可同时传 `raw_text`。

```json
{
  "platform": "xiaohongshu",
  "source_url": "https://example.com/post",
  "raw_text": "用户复制的正文"
}
```

## POST `/trips/{trip_id}/imports/screenshot`

上传攻略截图。当前保存占位解析记录；建议前端 OCR 后调用文本导入。

## GET `/trips/{trip_id}/imports`

获取导入历史。

## POST `/trips/{trip_id}/imports/{import_id}/merge`

把导入地点合并到某一天行程。

```json
{
  "target_day_id": "uuid",
  "selected_place_names": ["宽窄巷子", "成都大熊猫繁育研究基地"],
  "mode": "append",
  "instruction": "保持轻松节奏"
}
```
