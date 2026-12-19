import time
import requests
from datetime import datetime, timezone
from core.config import settings

BASE = "https://therundown.io/api/v2"
FREE_BOOKS = {"19": "DraftKings", "22": "BetMGM", "23": "FanDuel"}

class TheRundown:
    def __init__(self):
        if not settings.therundown_key:
            raise RuntimeError("THERUNDOWN_API_KEY nÃ£o encontrada no .env")
        self.s = requests.Session()
        self.s.headers.update({"X-TheRundown-Key": settings.therundown_key})

    def get(self, path, params=None):
        for attempt in range(2):
            r = self.s.get(BASE + path, params=params, timeout=settings.request_timeout)
            if r.status_code == 429 and attempt == 0:
                try: wait = float(r.headers.get("Retry-After", "2"))
                except ValueError: wait = 2
                time.sleep(min(max(wait, 1), 10) + 0.25)
                continue
            r.raise_for_status()
            return r.json(), r.headers
        raise RuntimeError("Limite de requisiÃ§Ãµes TheRundown atingido.")

    def soccer_sports(self):
        p, _ = self.get("/sports")
        sports = p.get("sports", []) if isinstance(p, dict) else []
        soccer_ids = {10,11,12,13,14,15,16,17,18,19,33,34,44,45}
        return [
            {"sport_id": s["sport_id"], "sport_name": s["sport_name"]}
            for s in sports
            if int(s.get("sport_id", -1)) in soccer_ids
        ]

    def events(self, sport_id, date):
        p, _ = self.get(
            f"/sports/{sport_id}/events/{date}",
            {"market_ids": "1", "affiliate_ids": "19,22,23",
             "main_line": "true", "hide_closed": "true"}
        )
        if isinstance(p, list): return p
        return p.get("events", p.get("data", [])) if isinstance(p, dict) else []

def american_to_decimal(value):
    try: n = float(value)
    except (TypeError, ValueError): return None
    if n == 0: return None
    return 1 + (n / 100 if n > 0 else 100 / abs(n))

def event_selections(event):
    teams = event.get("teams") or []
    home = next((t for t in teams if t.get("is_home")), None)
    away = next((t for t in teams if t.get("is_away")), None)

    if not home or not away:
        return []

    market = next(
        (
            m for m in (event.get("markets") or [])
            if str(m.get("market_id", m.get("id"))) == "1"
        ),
        None
    )

    if not market:
        return []

    found = []

    for participant in market.get("participants") or []:
        name = str(participant.get("name") or "").strip()

        if not name or name.lower() in ("draw", "tie"):
            continue

        if name == home.get("name"):
            team = home
        elif name == away.get("name"):
            team = away
        else:
            continue

        for line in participant.get("lines") or []:
            prices = line.get("prices") or {}

            for book_id, price_data in prices.items():
                if book_id not in FREE_BOOKS:
                    continue

                if isinstance(price_data, dict):
                    if price_data.get("is_main_line") is False:
                        continue
                    decimal_odds = american_to_decimal(price_data.get("price"))
                    updated = price_data.get("updated_at")
                else:
                    decimal_odds = american_to_decimal(price_data)
                    updated = None

                if decimal_odds:
                    if not updated:
                        continue
                    try:
                        updated_at = datetime.fromisoformat(
                            updated.replace("Z", "+00:00")
                        )
                        age_hours = (
                            datetime.now(timezone.utc) - updated_at
                        ).total_seconds() / 3600
                    except (ValueError, TypeError):
                        continue

                    if age_hours < 0 or age_hours > 2:
                        continue

                    found.append({
                        "selection": team.get("name"),
                        "odds": decimal_odds,
                        "bookmaker": FREE_BOOKS[book_id],
                        "updated_at": updated
                    })

    best = {}
    for item in found:
        name = item["selection"]
        if name not in best or item["odds"] > best[name]["odds"]:
            best[name] = item

    return list(best.values())
