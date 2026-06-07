from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.core.security import CurrentUser
from app.dependencies import get_current_user
from app.schemas.speech import SpeechTranscribeRequest, SpeechTranscribeResponse
from app.services.external import SpeechClient

router = APIRouter()


@router.post("/transcribe", response_model=SpeechTranscribeResponse)
async def transcribe(
    payload: SpeechTranscribeRequest,
    _: CurrentUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> SpeechTranscribeResponse:
    transcript = await SpeechClient(settings).transcribe_base64(
        payload.audio_base64,
        audio_format=payload.audio_format,
        encoding=payload.audio_encoding,
    )
    return SpeechTranscribeResponse(transcript=transcript)
