# Auth API

## POST `/auth/login`

用户名密码登录。当前项目默认只有一个用户：

```json
{
  "username": "njuse",
  "password": "njuse-human-machine"
}
```

响应：

```json
{
  "access_token": "local:njuse",
  "refresh_token": null,
  "expires_in": 86400,
  "token_type": "bearer",
  "user": {
    "id": "...",
    "username": "njuse",
    "nickname": "NJUSE 旅行规划师"
  }
}
```

## POST `/auth/logout`

退出登录。需要 `Authorization`。

## GET `/auth/me`

返回当前登录用户。
