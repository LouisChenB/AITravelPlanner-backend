# Collaboration API

## GET `/trips/{trip_id}/collaborators`

获取协作者。

## POST `/trips/{trip_id}/collaborators`

邀请协作者。需要 `admin` 权限。

```json
{
  "user_id": "uuid",
  "email": "friend@example.com",
  "role": "member",
  "permission": "edit"
}
```

## PATCH `/collaborators/{collaborator_id}`

更新角色或权限。

## DELETE `/collaborators/{collaborator_id}`

移除协作者。

## GET `/trips/{trip_id}/comments`

获取评论。

## POST `/trips/{trip_id}/comments`

发表评论。需要 `comment` 及以上权限。

## GET `/trips/{trip_id}/share-links`

查看分享链接。需要管理员权限。

## POST `/trips/{trip_id}/share-links`

创建分享链接。

```json
{
  "permission": "view",
  "expires_at": "2026-06-01T00:00:00Z"
}
```

## GET `/trips/{trip_id}/sync-events?since_id=uuid`

获取云端同步事件，用于多设备增量拉取。

## POST `/trips/{trip_id}/sync-events`

记录同步事件。

```json
{
  "entity_type": "itinerary_item",
  "entity_id": "uuid",
  "operation": "update",
  "payload": {"title": "新的地点名"},
  "client_event_id": "mobile-001"
}
```
