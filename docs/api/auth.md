# Auth API

## POST `/auth/login`

用户名密码登录。账号和密码哈希存储在数据库 `auth_users` 表中：

```json
{
  "username": "<username>",
  "password": "<password>"
}
```

默认演示用户：

- 用户名：`demo`
- 密码：`demo123456`

响应：

```json
{
  "access_token": "<session-token>",
  "refresh_token": null,
  "expires_in": 86400,
  "token_type": "bearer",
  "user": {
    "id": "...",
    "username": "<username>",
    "nickname": "<nickname>",
    "avatar_url": null
  }
}
```

## POST `/auth/logout`

退出登录。`Authorization` 可选：带 token 时会撤销当前会话；不带 token 时幂等返回 `{"message": "已退出登录"}`。

## GET `/auth/me`

返回当前登录用户。需要 `Authorization`。
