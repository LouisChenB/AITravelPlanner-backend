from __future__ import annotations

from pydantic import Field

from app.schemas.common import APIModel


class SpeechTranscribeRequest(APIModel):
    audio_base64: str = Field(min_length=1)
    audio_format: str = "audio/L16;rate=16000"
    audio_encoding: str = "raw"


class SpeechTranscribeResponse(APIModel):
    transcript: str
