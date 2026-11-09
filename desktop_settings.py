"""Settings for the installed Windows desktop build of pAIper.

Only active when the desktop launcher sets PAIPER_DESKTOP=1, so the hosted
Streamlit app is unaffected. API keys are kept in Windows Credential Manager
(via `keyring`); if that is unavailable they fall back to a per-user file in
%APPDATA%\\pAIper, never in the install folder.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

SERVICE = "pAIper"
# Env vars we persist for the user.
KNOWN_KEYS = (
    "ANTHROPIC_API_KEY",
    "OPENROUTER_API_KEY",
    "GEMINI_API_KEY",
    "OPENAI_API_KEY",
    "MISTRAL_API_KEY",
)


def is_desktop() -> bool:
    return os.environ.get("PAIPER_DESKTOP") == "1"


def data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    d = Path(base) / "pAIper"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _fallback_file() -> Path:
    return data_dir() / "keys.json"


def _read_fallback() -> dict:
    try:
        return json.loads(_fallback_file().read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_fallback(data: dict) -> None:
    _fallback_file().write_text(json.dumps(data), encoding="utf-8")


def _keyring():
    try:
        import keyring  # type: ignore

        keyring.get_password(SERVICE, "__probe__")
        return keyring
    except Exception:
        return None


def get_key(env_var: str) -> str:
    kr = _keyring()
    if kr is not None:
        try:
            v = kr.get_password(SERVICE, env_var)
            if v:
                return v
        except Exception:
            pass
    return _read_fallback().get(env_var, "")


def save_key(env_var: str, value: str) -> None:
    value = value.strip()
    os.environ[env_var] = value
    kr = _keyring()
    if kr is not None:
        try:
            kr.set_password(SERVICE, env_var, value)
            return
        except Exception:
            pass
    data = _read_fallback()
    data[env_var] = value
    _write_fallback(data)


def forget_key(env_var: str) -> None:
    os.environ.pop(env_var, None)
    kr = _keyring()
    if kr is not None:
        try:
            kr.delete_password(SERVICE, env_var)
        except Exception:
            pass
    data = _read_fallback()
    if data.pop(env_var, None) is not None:
        _write_fallback(data)


def load_saved_keys() -> list[str]:
    """Put every saved key into os.environ. Returns the env var names loaded."""
    loaded = []
    for name in KNOWN_KEYS:
        v = get_key(name)
        if v:
            os.environ[name] = v
            loaded.append(name)
    return loaded


def has_saved_key(env_var: str) -> bool:
    return bool(get_key(env_var))


def validate_anthropic_key(key: str) -> tuple[bool, str]:
    """Check a Claude API key with a free Models API call."""
    key = key.strip()
    if not key:
        return False, "Please paste your key first."
    if not key.startswith("sk-ant-"):
        return False, "That doesn't look like a Claude key. Claude keys start with “sk-ant-”."
    try:
        import anthropic

        anthropic.Anthropic(api_key=key, max_retries=1, timeout=20.0).models.list(limit=1)
        return True, "Key works."
    except anthropic.AuthenticationError:
        return False, "Anthropic rejected this key. Check that you copied all of it, or create a new one."
    except anthropic.PermissionDeniedError:
        return True, "Key accepted."
    except anthropic.APIConnectionError:
        return False, "Couldn't reach Anthropic. Check your internet connection and try again."
    except Exception as exc:  # pragma: no cover - unexpected API states
        return False, f"Couldn't check the key: {exc}"
