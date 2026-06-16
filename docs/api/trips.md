# Trips API

## GET `/trips`

获取当前用户拥有或协作参与的旅行计划。

查询参数：

- `destination`
- `status`: `draft | planning | active | completed | archived`

## POST `/trips`

创建计划。

请求字段：`title`、`destination`、`departure_city`、`start_date`、`end_date`、`traveler_count`、`budget_total`、`status`、`style_tags`、`pace`。

## GET `/trips/{trip_id}`

获取计划详情。需要 `view` 权限。

## GET `/trips/{trip_id}/workspace`

获取工作台首屏聚合数据。需要 `view` 权限。

返回字段：

- `trip`: 计划基础信息
- `itinerary`: 每日行程与地点
- `expenses`: 费用流水
- `budget`: 预算分析结果
- `imports`: 已导入攻略内容
- `collaborators`: 协作者列表

前端进入某个计划工作台时应优先使用该接口，避免分别请求行程、费用、预算、导入内容和协作者导致重复权限校验。

## PATCH `/trips/{trip_id}`

更新计划基础信息。需要 `edit` 权限。

## DELETE `/trips/{trip_id}`

软归档计划。需要 `admin` 权限。

## POST `/trips/{trip_id}/duplicate`

复制历史计划，包含日程和地点项目。需要原计划 `view` 权限，新计划归当前用户所有。

## GET `/trips/{trip_id}/versions`

获取版本历史。需要 `view` 权限。

## GET `/trips/{trip_id}/versions/compare?from_version=1&to_version=2`

对比两个版本在预计费用、地点数量、预计距离上的差异。需要 `view` 权限。
