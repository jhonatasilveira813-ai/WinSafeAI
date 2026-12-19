import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv(override=True)

def _int_env(name, default, minimum, maximum):
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(value, maximum))

@dataclass(frozen=True)
class Settings:
    pitchapi_key: str = os.getenv("PITCHAPI_API_KEY", "").strip()
    therundown_key: str = os.getenv("THERUNDOWN_API_KEY", "").strip()
    telegram_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    telegram_chat_id: str = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    min_odds: float = float(os.getenv("MIN_ODDS", "1.20"))
    max_odds: float = float(os.getenv("MAX_ODDS", "1.50"))
    timezone: str = os.getenv("TIMEZONE", "America/Sao_Paulo").strip()
    scan_days_ahead: int = _int_env("SCAN_DAYS_AHEAD", 1, 0, 7)
    min_history: int = _int_env("MIN_HISTORY_MATCHES", 5, 5, 10)
    history_window: int = _int_env("HISTORY_WINDOW", 10, 5, 20)
    request_timeout: int = _int_env("REQUEST_TIMEOUT", 25, 5, 60)
    send_telegram: bool = os.getenv("SEND_TELEGRAM", "true").lower() == "true"

settings = Settings()
if settings.min_odds <= 1.0 or settings.max_odds < settings.min_odds:
    raise ValueError("Faixa de odds inválida. Confira MIN_ODDS e MAX_ODDS.")
