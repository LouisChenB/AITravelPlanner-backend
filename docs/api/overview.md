# API 总览

基础路径：`/api/v1`

除健康检查和认证接口外，所有业务接口都需要：

```http
Authorization: Bearer <supabase-access-token>
```

本地开发若 `.env` 中 `DEV_AUTH_ENABLED=true`，可使用：

```http
Authorization: Bearer dev:demo@example.com
```

## 模块

- `auth.md`：注册、登录、手机号验证码、退出、当前用户。
- `users.md`：用户资料、同行人、AI 长期记忆。
- `trips.md`：旅行计划、复制、归档、版本历史、版本对比。
- `itinerary.md`：每日行程、地点项目、拖拽排序。
- `agent.md`：需求解析、AI 生成行程、多轮对话、动态调整、预算守护。
- `expenses.md`：费用记录、语音记账、票据占位识别、预算分析、分摊。
- `imports.md`：小红书/外部攻略导入、结构化提取、合并进计划。
- `maps.md`：高德地点搜索、周边、路线、天气、地理编码。
- `collaboration.md`：协作者、评论、分享链接、同步事件。
- `exports.md`：文本、PDF、图片卡片、ICS、小红书文案导出。

## 通用错误格式

```json
{
  "error": {
    "code": "forbidden",
    "message": "没有权限执行该操作",
    "details": {}
  }
}
```

