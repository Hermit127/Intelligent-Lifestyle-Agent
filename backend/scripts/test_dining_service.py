"""Quick manual test for DiningService / DeepSeek.

Usage (Windows PowerShell):
  python backend/scripts/test_dining_service.py

DeepSeek-only mode (recommended for debugging DeepSeek):
    $env:DINING_TEST_MODE="deepseek"; python backend/scripts/test_dining_service.py

Notes:
- This calls DiningService.recognize_and_analyze() directly (no FastAPI, no auth).
- For real OCR/analysis, set env vars QWEN_API_KEY and DEEPSEEK_API_KEY.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
from pathlib import Path
import sys

# Ensure `backend/` is on sys.path so `import app.*` works.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.dining.dining_service import DiningService
from app.services.user.ai_client import DeepSeekClient


def _truthy_env(name: str) -> bool:
    v = (os.environ.get(name) or "").strip()
    return v in {"1", "true", "True", "YES", "yes", "on", "ON"}


async def main() -> None:
    # DeepSeek-only mode: skip image/Qwen entirely.
    if (os.environ.get("DINING_TEST_MODE") or "").lower() == "deepseek" or _truthy_env("DINING_TEST_DEEPSEEK_ONLY"):
        client = DeepSeekClient()
        dish_names = ["宫保鸡丁", "清蒸鲈鱼"]
        result = await client.analyze_dishes_map(dish_names=dish_names, user_allergies=["花生"])
        # Ensure it contains the exact 4 fields per dish.
        for name in dish_names:
            item = result.get(name)
            if not isinstance(item, dict):
                raise RuntimeError(f"DeepSeek missing dish: {name}")
            for key in ("ingredients", "allergens", "calories", "tags"):
                if key not in item:
                    raise RuntimeError(f"DeepSeek dish missing key: {name}.{key}")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    image_path = BACKEND_ROOT / "app" / "services" / "dining" / "menu_test.jpg"

    if not image_path.exists():
        raise FileNotFoundError(f"Test image not found: {image_path}")

    image_b64 = base64.b64encode(image_path.read_bytes()).decode("utf-8")

    service = DiningService()
    result = await service.recognize_and_analyze(
        image_base64=image_b64,
        user_allergies=json.dumps(["花生"], ensure_ascii=False),
        user_tags=["低脂", "高蛋白"],
    )

    # Convert Pydantic models to plain dict for readability
    payload = {
        "dishes": [d.model_dump(exclude_none=True) for d in result.get("dishes", [])],
        "recommendations": [d.model_dump(exclude_none=True) for d in result.get("recommendations", [])],
        "warnings": [w.model_dump(exclude_none=True) for w in result.get("warnings", [])],
    }

    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
