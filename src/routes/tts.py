from fastapi import APIRouter, Response, status
from pydantic import BaseModel, Field

from src.services.tts_service import synthesize, MAX_CHARS

router = APIRouter(prefix="/api/tts", tags=["Speech"])


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=MAX_CHARS)
    gender: str = "female"
    accent: str = "us"


@router.post("")
async def text_to_speech(payload: TTSRequest):
    audio = await synthesize(payload.text, payload.gender, payload.accent)
    if not audio:
        # 204 tells the client to use the browser's own voice instead
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    return Response(content=audio, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=3600"})
