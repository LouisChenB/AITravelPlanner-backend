# Itinerary API

## GET `/trips/{trip_id}/itinerary`

获取计划的每日行程和地点项目。前端地图、时间轴、卡片视图可直接使用该结构。

## POST `/trips/{trip_id}/itinerary/days`

新增一天行程。需要 `edit` 权限。

```json
{
  "date": "2026-05-01",
  "day_index": 1,
  "summary": "抵达与市区轻松游",
  "estimated_cost": 800,
  "estimated_distance": 8,
  "notes": "提前预约热门餐厅"
}
```

## PATCH `/itinerary/days/{day_id}`

更新每日行程。

## DELETE `/itinerary/days/{day_id}`

删除每日行程及其地点。

## POST `/itinerary/days/{day_id}/items`

新增地点或活动。

```json
{
  "title": "宽窄巷子",
  "type": "attraction",
  "address": "成都市青羊区",
  "start_time": "10:00:00",
  "end_time": "12:00:00",
  "estimated_duration": 120,
  "estimated_cost": 0,
  "source": "manual",
  "tags": ["拍照", "美食"]
}
```

## PATCH `/itinerary/items/{item_id}`

更新地点。

## DELETE `/itinerary/items/{item_id}`

删除地点。

## POST `/trips/{trip_id}/itinerary/reorder`

拖拽排序后提交地点顺序。

```json
{
  "day_id": "uuid",
  "item_ids": ["item-1", "item-2"]
}
```
