from __future__ import annotations

import base64
import json
import mimetypes
import os
from pathlib import Path
from typing import Any

from openai import OpenAI


def _data_url(path: str | Path) -> str:
    path = Path(path)
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode()
    return f"data:{mime};base64,{encoded}"


class MultimodalClient:
    """Small OpenAI-compatible JSON client used by all construction roles."""

    def __init__(self, model: str):
        self.model = model
        self.client = OpenAI(
            api_key=os.environ["OPENAI_API_KEY"],
            base_url=os.getenv("OPENAI_BASE_URL"),
        )

    def complete_json(
        self,
        prompt: str,
        payload: dict[str, Any],
        images: list[str] | None = None,
    ) -> dict[str, Any]:
        content: list[dict[str, Any]] = [
            {
                "type": "text",
                "text": f"{prompt}\n\nINPUT\n{json.dumps(payload, ensure_ascii=False)}",
            }
        ]
        for image in images or []:
            content.append({"type": "image_url", "image_url": {"url": _data_url(image)}})
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": content}],
            response_format={"type": "json_object"},
            temperature=0,
        )
        return json.loads(response.choices[0].message.content)
