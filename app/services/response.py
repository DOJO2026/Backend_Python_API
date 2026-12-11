
from typing import Dict, Optional, List
import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from app.schemas.chat import ChatMessage, MessageSource


def response(
    conv_id: str,
    answer: str,
    model: str,
    fuentes: Optional[List[str]] = None,
    herramientas: Optional[List[str]] = None,
    blocked: bool = False,
    confirmacion: bool = False
) -> ChatMessage:
    # sin duplicados, conserva orden
    fuentes_unicas = list(dict.fromkeys(fuentes or []))
    return ChatMessage(
        conversation_id=conv_id,
        role="assistant",
        content=answer,
        timestamp=datetime.now(ZoneInfo("America/Lima")).isoformat(),
        sources=[
            MessageSource(title=f, url=f if f.startswith("http") else None)
            for f in fuentes_unicas
        ] or None,
        status="complete",
        model_used=model,
        interactive_type="tool_confirmation" if confirmacion else None,
        blocked=blocked,
        tools_used=herramientas or None
    )
