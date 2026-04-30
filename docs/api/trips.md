# Trips API

## GET `/trips`

获取当前用户拥有或协作参与的旅行计划。

查询参数：

- `destination`
- `status`: `draft | planning | active | completed | archived`

## POST `/trips`

创建计划。

```json
{
  "title": "成都 4 日旅行",
  "destination": "成都",
  "departure_city": "上海",
  "start_date": "2026-05-01",
  "end_date": "2026-05-04",
  "traveler_count": 2,
  "budget_total": 5000,
  "status": "draft",
  "style_tags": ["美食", "轻松"],
  "pace": "relaxed"
}
```

## GET `/trips/{trip_id}`

获取计划详情。

## PATCH `/trips/{trip_id}`

更新计划基础信息。需要 `edit` 权限。

## DELETE `/trips/{trip_id}`

软归档计划。需要 `admin` 权限。

## POST `/trips/{trip_id}/duplicate`

复制历史计划，包含日程和地点项目。

## GET `/trips/{trip_id}/versions`

获取版本历史。

## GET `/trips/{trip_id}/versions/compare?from_version=1&to_version=2`

对比两个版本在预计费用、地点数量、预计距离上的差异。
