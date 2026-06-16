# Users API

## GET `/users/bootstrap`

获取前端首屏初始化数据。返回当前用户资料、AI 长期记忆和可访问计划列表。

前端登录后应优先使用该接口，避免分别请求 `/users/profile`、`/users/memories` 和 `/trips` 造成重复认证校验。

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

请求字段：`name`、`relation`、`preferences`、`restrictions`、`notes`。

## PATCH `/users/companions/{companion_id}`

更新同行人。

## DELETE `/users/companions/{companion_id}`

删除同行人。

## GET `/users/memories`

查看 AI 长期记忆。

## POST `/users/memories`

新增 AI 记忆。

请求字段：`memory_type`、`content`、`confidence`、`source`。

## PATCH `/users/memories/{memory_id}`

更新记忆。

## DELETE `/users/memories/{memory_id}`

删除记忆。
