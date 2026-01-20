"""Quick manual test for DiningService image recognition.

Usage (Windows PowerShell):
  python backend/scripts/test_dining_service.py

Notes:
- This calls DiningService.recognize_and_analyze() directly (no FastAPI, no auth).
- For real OCR/analysis, set env vars QWEN_API_KEY and DEEPSEEK_API_KEY.
"""

from __future__ import annotations

import asyncio
import base64
import json
from pathlib import Path
import sys

# Ensure `backend/` is on sys.path so `import app.*` works.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.dining.service import DiningService


async def main() -> None:
    image_path = BACKEND_ROOT / "app" / "services" / "dining" / "menu_test.jpg"

    if not image_path.exists():
        raise FileNotFoundError(f"Test image not found: {image_path}")

    image_b64 = base64.b64encode(image_path.read_bytes()).decode("utf-8")

    service = DiningService()
    result = await service.recognize_and_analyze(
        image_base64=image_b64,
        user_allergies=None,
        user_tags=["低脂", "高蛋白"],
    )

    # Convert Pydantic models to plain dict for readability
    payload = {
        "dishes": [d.model_dump() for d in result.get("dishes", [])],
        "recommendations": [d.model_dump() for d in result.get("recommendations", [])],
        "warnings": [w.model_dump() for w in result.get("warnings", [])],
    }

    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
