# Agent API

## POST `/agent/parse-requirement`

把自然语言旅行需求解析为结构化字段。依赖 `LLM_PROVIDER` 对应的大模型提供商；当前 `.env` 使用 Qwen。未配置或模型未返回有效结果时返回外部服务错误。

请求字段：`text`、`context`。

响应包含：

- `destination`
- `departure_city`
- `start_date`
- `end_date`
- `days`
- `traveler_count`
- `population`
- `budget_total`
- `preferences`
- `restrictions`
- `must_go`
- `avoid`
- `accommodation_preference`
- `food_preference`
- `transport_preference`
- `pace`
- `missing_fields`

## POST `/agent/generate-itinerary`

生成并保存行程，返回 `trip`、`itinerary`、`budget`、`assumptions` 和备选方案。依赖 `LLM_PROVIDER` 对应的大模型提供商。当前实现会始终创建旅行计划和行程；`save` 字段保留在请求模型中，但不会关闭保存行为。

请求字段：`destination`、`departure_city`、`start_date`、`end_date`、`traveler_count`、`budget_total`、`preferences`、`restrictions`、`must_go`、`avoid`、`style_tags`、`pace`、`accommodation_preference`、`food_preference`、`transport_preference`、`imported_content_ids`、`save`。

## POST `/agent/chat`

多轮对话。可绑定 `trip_id`，用于解释或修改建议。依赖 `LLM_PROVIDER` 对应的大模型提供商。

请求字段：`trip_id`、`message`、`conversation_id`、`short_term_memory`。

响应字段：`conversation_id`、`answer`、`tool_calls`、`suggested_actions`、`updated_requirement`。

## POST `/agent/dynamic-adjust`

出行中根据天气、体力、预算、当前位置等状态生成调整建议。依赖 `LLM_PROVIDER` 对应的大模型提供商；未配置或模型未返回有效结果时返回外部服务错误。

请求字段：`trip_id`、`current_location`、`state`、`instruction`。

## POST `/agent/budget-guardian`

预算守护模式，复用费用分析结果，并按 `hard_limit` 或 `strict` 模式追加节省建议。该接口本身不调用大模型。

请求字段：`trip_id`、`hard_limit`、`mode`。
