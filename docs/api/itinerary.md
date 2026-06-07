# Itinerary API

## GET `/trips/{trip_id}/itinerary`

获取计划的每日行程和地点项目。前端地图、时间轴、卡片视图可直接使用该结构。

## POST `/trips/{trip_id}/itinerary/days`

新增一天行程。需要 `edit` 权限。

请求字段：`date`、`day_index`、`summary`、`estimated_cost`、`estimated_distance`、`notes`。

## PATCH `/itinerary/days/{day_id}`

更新每日行程。需要 `edit` 权限。

## DELETE `/itinerary/days/{day_id}`

删除每日行程及其地点。需要 `edit` 权限。

## POST `/itinerary/days/{day_id}/items`

新增地点或活动。需要 `edit` 权限。

请求字段：`title`、`type`、`address`、`latitude`、`longitude`、`start_time`、`end_time`、`estimated_duration`、`estimated_cost`、`transport_to_next`、`source`、`notes`、`tags`、`sort_order`。

`type` 支持：`attraction`、`restaurant`、`hotel`、`shopping`、`transport`、`photo_spot`、`rest`、`activity`、`other`。

## PATCH `/itinerary/items/{item_id}`

更新地点。需要 `edit` 权限。

## DELETE `/itinerary/items/{item_id}`

删除地点。需要 `edit` 权限。

## POST `/trips/{trip_id}/itinerary/reorder`

拖拽排序后提交地点顺序。需要 `edit` 权限。

请求字段：`day_id`、`item_ids`。
