# Imports API

## POST `/trips/{trip_id}/imports/text`

导入攻略正文，提取地点、餐厅、酒店、拍照点、避坑提醒和可信度说明。需要 `edit` 权限，依赖 `LLM_PROVIDER` 对应的大模型提供商。

请求体字段：`platform`、`raw_text`、`source_url`、`user_instruction`。

## POST `/trips/{trip_id}/imports/url`

导入攻略链接。后端会尝试读取网页正文；如果目标站点限制读取，可同时传 `raw_text` 作为补充材料。需要 `edit` 权限，解析依赖 `LLM_PROVIDER` 对应的大模型提供商。

请求体字段：`platform`、`source_url`、`raw_text`、`user_instruction`。

## GET `/trips/{trip_id}/imports`

获取导入历史。需要 `view` 权限。

## POST `/trips/{trip_id}/imports/{import_id}/merge`

把导入地点合并到某一天行程。需要 `edit` 权限。

请求字段：`target_day_id`、`selected_place_names`、`mode`、`instruction`。

当前实现会把选中的导入地点创建为行程项目；未传 `target_day_id` 时使用该计划的第一天。`mode` 校验支持 `append`、`replace`、`replan`，但服务层当前按追加创建项目处理，不会自动重排整份计划。
