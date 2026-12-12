import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


def _int_env(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        value = default
    return max(minimum, min(value, maximum))


@dataclass(frozen=True)
class Settings:
    api_key: str = os.getenv("API_FOOTBALL_KEY", "").strip()
    telegram_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    telegram_chat_id: str = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    min_odds: float = float(os.getenv("MIN_ODDS", "1.20"))
    max_odds: float = float(os.getenv("MAX_ODDS", "1.50"))
    demo_mode: bool = os.getenv("DEMO_MODE", "false").strip().lower() == "true"
    api_host: str = os.getenv("API_FOOTBALL_HOST", "v3.football.api-sports.io").strip()
    timezone: str = os.getenv("TIMEZONE", "America/Sao_Paulo").strip()
    scan_days_ahead: int = _int_env("SCAN_DAYS_AHEAD", 0, 0, 14)
    max_odds_pages: int = _int_env("MAX_ODDS_PAGES", 1, 1, 5)
    request_timeout: int = _int_env("REQUEST_TIMEOUT", 25, 5, 60)
    send_telegram: bool = os.getenv("SEND_TELEGRAM", "true").strip().lower() == "true"


settings = Settings()

if settings.min_odds <= 1.0 or settings.max_odds < settings.min_odds:
    raise ValueError("Faixa de odds inválida. Confira MIN_ODDS e MAX_ODDS.")
