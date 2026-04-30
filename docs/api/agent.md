# Agent API

## POST `/agent/parse-requirement`

把自然语言旅行需求解析为结构化字段。优先调用 Kimi，未配置时使用本地规则。

```json
{
  "text": "我想五一去成都玩四天，两个人，预算五千，想吃火锅，节奏不要太赶",
  "context": {}
}
```

响应包含：

- `destination`
- `departure_city`
- `start_date`
- `end_date`
- `days`
- `traveler_count`
- `budget_total`
- `preferences`
- `restrictions`
- `missing_fields`

## POST `/agent/generate-itinerary`

生成并保存行程，返回 `trip`、`itinerary`、`budget`、`assumptions` 和备选方案。

```json
{
  "destination": "成都",
  "departure_city": "上海",
  "start_date": "2026-05-01",
  "end_date": "2026-05-04",
  "traveler_count": 2,
  "budget_total": 5000,
  "preferences": ["火锅", "拍照"],
  "restrictions": ["不要太赶"],
  "must_go": ["成都大熊猫繁育研究基地"],
  "style_tags": ["美食", "轻松"],
  "pace": "relaxed",
  "save": true
}
```

## POST `/agent/chat`

多轮对话。可绑定 `trip_id`，用于解释或修改建议。

## POST `/agent/dynamic-adjust`

出行中根据天气、体力、预算、当前位置等状态生成调整建议。

```json
{
  "trip_id": "uuid",
  "current_location": "春熙路",
  "state": "今天下雨了，有点累",
  "instruction": "下午想慢一点"
}
```

## POST `/agent/budget-guardian`

预算守护模式，返回费用分析和节省建议。

```json
{"trip_id": "uuid", "hard_limit": 5000, "mode": "strict"}
```
