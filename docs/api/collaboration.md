# Collaboration API

## GET `/trips/{trip_id}/collaborators`

获取协作者。需要 `view` 权限。

## POST `/trips/{trip_id}/collaborators`

邀请协作者。需要 `admin` 权限。

请求字段：`user_id`、`role`、`permission`。

`role` 支持：`member`、`manager`、`owner`。`permission` 支持：`view`、`comment`、`expense`、`edit`、`admin`。

## PATCH `/collaborators/{collaborator_id}`

更新角色或权限。需要 `admin` 权限。

## DELETE `/collaborators/{collaborator_id}`

移除协作者。需要 `admin` 权限。

## GET `/trips/{trip_id}/comments`

获取评论。需要 `view` 权限。

## POST `/trips/{trip_id}/comments`

发表评论。需要 `comment` 及以上权限。

## GET `/trips/{trip_id}/share-links`

查看分享链接。需要管理员权限。

## POST `/trips/{trip_id}/share-links`

创建分享链接。需要 `admin` 权限。

请求字段：`permission`、`expires_at`。

## GET `/trips/{trip_id}/sync-events?since_id=uuid`

获取云端同步事件，用于多设备增量拉取。需要 `view` 权限。传入 `since_id` 时，仅返回该事件之后的事件。

## POST `/trips/{trip_id}/sync-events`

记录同步事件。需要 `edit` 权限。

请求字段：`entity_type`、`entity_id`、`operation`、`payload`、`client_event_id`。
