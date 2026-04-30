# Auth API

## POST `/auth/email/signup`

邮箱注册。生产环境调用 Supabase Auth；开发模式返回 `dev:<email>` token。

请求：

```json
{
  "email": "demo@example.com",
  "password": "password123",
  "nickname": "小林"
}
```

响应：

```json
{
  "access_token": "...",
  "refresh_token": "...",
  "expires_in": 3600,
  "token_type": "bearer",
  "user": {}
}
```

## POST `/auth/email/login`

邮箱密码登录。

## POST `/auth/phone/send-otp`

发送手机号验证码。

请求：

```json
{"phone": "+8613800000000"}
```

## POST `/auth/phone/verify-otp`

校验手机号验证码并返回登录态。

请求：

```json
{"phone": "+8613800000000", "token": "123456"}
```

## POST `/auth/logout`

退出登录。需要 `Authorization`。

## GET `/auth/me`

返回当前登录用户。

