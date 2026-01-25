"""Dev-only helpers to bypass database.

This module provides a minimal in-memory user state so that API endpoints can be
smoke-tested without a running PostgreSQL instance.

IMPORTANT: Only enable this in local development via settings.DEV_BYPASS_DB.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Dict, List, Optional

from app.core.config import settings


@dataclass
class DevUserState:
    user_id: int
    token_balance: int
    allergies_json: str
    dietary_preferences_json: str

    @property
    def allergies_list(self) -> Optional[List[str]]:
        try:
            v = json.loads(self.allergies_json or "[]")
            return v if isinstance(v, list) else None
        except Exception:
            return None

    @property
    def dietary_preferences_list(self) -> Optional[List[str]]:
        try:
            v = json.loads(self.dietary_preferences_json or "[]")
            return v if isinstance(v, list) else None
        except Exception:
            return None


_balances: Dict[int, int] = {}


def get_dev_user(user_id: int = 1) -> DevUserState:
    balance = _balances.get(user_id, settings.DEV_TOKEN_BALANCE)
    _balances[user_id] = balance
    return DevUserState(
        user_id=user_id,
        token_balance=balance,
        allergies_json=settings.DEV_USER_ALLERGIES_JSON,
        dietary_preferences_json=settings.DEV_USER_DIETARY_PREFERENCES_JSON,
    )


def set_balance(user_id: int, new_balance: int) -> None:
    _balances[user_id] = int(new_balance)
