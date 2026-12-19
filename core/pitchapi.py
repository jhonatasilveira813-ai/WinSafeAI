import requests
from datetime import datetime, timezone
from core.config import settings

BASE = "https://api.pitchapi.dev/v1"


def _items(payload, *paths):
    for path in paths:
        value = payload
        try:
            for key in path:
                value = value[key]
            if isinstance(value, list):
                return value
        except (KeyError, TypeError):
            pass
    return []


class PitchAPI:
    def __init__(self):
        if not settings.pitchapi_key:
            raise RuntimeError("PITCHAPI_API_KEY n?o encontrada no .env")
        self.s = requests.Session()
        self.s.headers.update({"X-API-KEY": settings.pitchapi_key})

    def get(self, path, params=None):
        r = self.s.get(
            BASE + path,
            params=params,
            timeout=settings.request_timeout
        )
        r.raise_for_status()
        return r.json()

    def fixtures(self, date):
        p = self.get(f"/date/{date}", params={"status": "upcoming"})
        return _items(p, ("data", "matches"), ("matches",))

    def league_history_data(self, league_id):
        p = self.get(f"/leagues/{league_id}/matches")
        data = p.get("data", {}) if isinstance(p, dict) else {}
        league = data.get("league") if isinstance(data, dict) else None
        matches = _items(p, ("data", "matches"), ("matches",))
        return league, _dedupe_matches(matches)

    def league_history(self, league_id):
        _, matches = self.league_history_data(league_id)
        return matches


def _dedupe_matches(matches):
    unique = []
    seen = set()

    for match in matches:
        if not isinstance(match, dict):
            continue

        match_id = match.get("id")
        if match_id is not None:
            key = ("id", str(match_id))
        else:
            key = (
                "fallback",
                match.get("time_utc") or match.get("date"),
                (match.get("home_team") or {}).get("name"),
                (match.get("away_team") or {}).get("name"),
                match.get("score_home"),
                match.get("score_away"),
            )

        if key in seen:
            continue

        seen.add(key)
        unique.append(match)

    return unique


def parse_time(value):
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def norm_name(value):
    import re
    import unicodedata

    s = unicodedata.normalize(
        "NFKD", str(value or "")
    ).encode("ascii", "ignore").decode().lower()

    s = re.sub(r"\b(fc|afc|cf|sc|club|football|soccer)\b", " ", s)
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def team_form(history, team, before, window):
    rows = []
    target = norm_name(team)

    for match in history:
        if str(match.get("status", "")).lower() != "finished":
            continue

        dt = parse_time(match.get("time_utc") or match.get("date"))
        if not dt or dt >= before:
            continue

        home = (match.get("home_team") or {}).get("name")
        away = (match.get("away_team") or {}).get("name")

        if target not in (norm_name(home), norm_name(away)):
            continue

        hs = match.get("score_home")
        aws = match.get("score_away")

        if type(hs) is not int or type(aws) is not int or hs < 0 or aws < 0:
            continue

        is_home = norm_name(home) == target
        gf, ga = (hs, aws) if is_home else (aws, hs)
        rows.append((dt, gf, ga, is_home))

    rows.sort(key=lambda x: x[0], reverse=True)
    return rows[:window]


def summarize(rows):
    wins = draws = losses = gf = ga = 0

    for _, goals_for, goals_against, _ in rows:
        gf += goals_for
        ga += goals_against

        if goals_for > goals_against:
            wins += 1
        elif goals_for == goals_against:
            draws += 1
        else:
            losses += 1

    return {
        "played": len(rows),
        "wins": wins,
        "draws": draws,
        "losses": losses,
        "gf": gf,
        "ga": ga,
        "points": wins * 3 + draws
    }


def validate_history(history, team, before):
    all_rows = team_form(
        history, team, before, settings.history_window
    )

    if len(all_rows) < settings.min_history:
        return None

    home_rows = [r for r in all_rows if r[3]]
    away_rows = [r for r in all_rows if not r[3]]

    return {
        "overall": summarize(all_rows),
        "home": summarize(home_rows),
        "away": summarize(away_rows),
        "rows": all_rows
    }


def build_standings(history, before):
    table = {}

    for match in _dedupe_matches(history):
        if str(match.get("status", "")).lower() != "finished":
            continue

        dt = parse_time(match.get("time_utc") or match.get("date"))
        if not dt or dt >= before:
            continue

        home = (match.get("home_team") or {}).get("name")
        away = (match.get("away_team") or {}).get("name")
        hs = match.get("score_home")
        aws = match.get("score_away")

        if (
            not home or not away
            or type(hs) is not int or type(aws) is not int
            or hs < 0 or aws < 0
        ):
            continue

        hn = norm_name(home)
        an = norm_name(away)

        if not hn or not an or hn == an:
            continue

        for key, name in ((hn, home), (an, away)):
            if key not in table:
                table[key] = {
                    "name": name,
                    "played": 0,
                    "wins": 0,
                    "draws": 0,
                    "losses": 0,
                    "points": 0,
                    "gf": 0,
                    "ga": 0
                }

        h = table[hn]
        a = table[an]

        h["played"] += 1
        a["played"] += 1
        h["gf"] += hs
        h["ga"] += aws
        a["gf"] += aws
        a["ga"] += hs

        if hs > aws:
            h["wins"] += 1
            h["points"] += 3
            a["losses"] += 1
        elif hs < aws:
            a["wins"] += 1
            a["points"] += 3
            h["losses"] += 1
        else:
            h["draws"] += 1
            a["draws"] += 1
            h["points"] += 1
            a["points"] += 1

    if len(table) < 2:
        return None

    return table
