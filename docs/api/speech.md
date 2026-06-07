# Speech API

## POST `/speech/transcribe`

语音转文字。需要登录。前端提交 16k PCM 音频 Base64，后端调用科大讯飞语音听写 WebAPI 返回文本。该接口只返回转写文本，不创建费用记录，也不做本地语义解析。

请求字段：`audio_base64`、`audio_format`、`audio_encoding`。

响应字段：`transcript`。

未配置科大讯飞 AppID、API Key 或 API Secret，或音频不是合法 Base64 时，返回 `external_service_error`。
