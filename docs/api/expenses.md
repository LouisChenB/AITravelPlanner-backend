# Expenses API

## GET `/trips/{trip_id}/expenses`

获取费用列表。需要 `view` 权限。

## POST `/trips/{trip_id}/expenses`

新增费用。需要 `expense`、`edit` 或 `admin` 权限。

请求字段：`amount`、`currency`、`category`、`paid_by`、`participants`、`split_rule`、`split_detail`、`occurred_at`、`note`、`source`。

`category` 支持：`transport`、`accommodation`、`food`、`ticket`、`shopping`、`other`。

`split_rule` 支持：`equal`、`by_ratio`、`fixed`、`paid_by_one`。当前分摊汇总中，`by_ratio` 和 `fixed` 的详细配置会保存在 `split_detail`，汇总计算按参与人均摊处理。

## PATCH `/expenses/{expense_id}`

更新费用。需要 `expense`、`edit` 或 `admin` 权限。

## DELETE `/expenses/{expense_id}`

删除费用。需要 `expense`、`edit` 或 `admin` 权限。

## POST `/trips/{trip_id}/expenses/voice`

语音记账。可直接传 `transcript`，也可传 16k PCM 音频 Base64。音频转文字依赖科大讯飞，费用金额与分类结构化解析依赖 `LLM_PROVIDER` 对应的大模型提供商；任一外部服务未配置或未返回有效结果时直接返回错误。

请求字段：`transcript`、`audio_base64`、`audio_format`、`audio_encoding`、`occurred_at`。

如果同时缺少 `transcript` 和 `audio_base64`，返回 `validation_error`。

## GET `/trips/{trip_id}/expenses/analysis`

预算分析：总预算、实际支出、剩余预算、分类预算、超支提醒和建议。

## GET `/trips/{trip_id}/expenses/splits`

成员分摊汇总：每位成员已付、应付、余额。
