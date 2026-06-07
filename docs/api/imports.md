# Imports API

## POST `/trips/{trip_id}/imports/text`

导入攻略正文，提取地点、餐厅、酒店、拍照点、避坑提醒和可信度说明。

```json
{
  "platform": "other",
  "raw_text": "第一天去宽窄巷子，晚上吃火锅，熊猫基地需要早起...",
  "source_url": "https://example.com/post",
  "user_instruction": "帮我改成轻松版"
}
```

## POST `/trips/{trip_id}/imports/url`

导入攻略链接。后端会尝试读取网页正文；如果目标站点限制读取，可同时传 `raw_text` 作为补充材料。

```json
{
  "platform": "other",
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
