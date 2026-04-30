# Users API

## GET `/users/profile`

获取当前用户资料；不存在时自动创建空资料。

## PATCH `/users/profile`

更新资料。

请求字段：

- `nickname`
- `avatar_url`
- `gender`
- `age_range`
- `home_city`
- `default_departure_city`
- `preferences`
- `dietary_restrictions`
- `budget_habit`

## GET `/users/companions`

获取同行人列表。

## POST `/users/companions`

新增同行人。

```json
{
  "name": "妈妈",
  "relation": "family",
  "preferences": ["舒适", "自然风光"],
  "restrictions": ["少走路"],
  "notes": "午后需要休息"
}
```

## PATCH `/users/companions/{companion_id}`

更新同行人。

## DELETE `/users/companions/{companion_id}`

删除同行人。

## GET `/users/memories`

查看 AI 长期记忆。

## POST `/users/memories`

新增 AI 记忆。

```json
{
  "memory_type": "preference",
  "content": {"likes": ["自然风光"], "dislikes": ["排队"]},
  "confidence": 0.8,
  "source": "conversation"
}
```

## PATCH `/users/memories/{memory_id}`

更新记忆。

## DELETE `/users/memories/{memory_id}`

删除记忆。
