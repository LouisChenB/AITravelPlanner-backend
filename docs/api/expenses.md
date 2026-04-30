# Expenses API

## GET `/trips/{trip_id}/expenses`

获取费用列表。

## POST `/trips/{trip_id}/expenses`

新增费用。需要 `expense`、`edit` 或 `admin` 权限。

```json
{
  "amount": 168,
  "currency": "CNY",
  "category": "food",
  "paid_by": "user-id",
  "participants": ["user-a", "user-b"],
  "split_rule": "equal",
  "note": "午饭"
}
```

## PATCH `/expenses/{expense_id}`

更新费用。

## DELETE `/expenses/{expense_id}`

删除费用。

## POST `/trips/{trip_id}/expenses/voice`

语音记账。前端已识别时传 `transcript`；如传 `audio_base64`，后端会进入讯飞适配器。

```json
{"transcript": "刚才午饭花了 168，两个人平分"}
```

## POST `/trips/{trip_id}/expenses/receipt`

上传票据/截图。当前提供占位识别结果，生产可在服务层接入 OCR 或 Kimi Vision。

## GET `/trips/{trip_id}/expenses/analysis`

预算分析：总预算、实际支出、剩余预算、分类预算、超支提醒和建议。

## GET `/trips/{trip_id}/expenses/splits`

成员分摊汇总：每位成员已付、应付、余额。
