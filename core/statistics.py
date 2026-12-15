
from collections import Counter


FINISHED_STATUSES = {"FT", "AET", "PEN"}


def summarize_team_form(fixtures: list, team_id: int, venue: str | None = None):
    """
    Resume os últimos 5 jogos concluídos de uma equipe.

    venue:
        None  = todos os jogos
        home  = somente jogos em casa
        away  = somente jogos fora
    """

    if venue not in (None, "home", "away"):
        raise ValueError("venue deve ser None, 'home' ou 'away'.")

    completed = []

    for item in fixtures or []:
        fixture = item.get("fixture") or {}
        teams = item.get("teams") or {}
        goals = item.get("goals") or {}

        status = (fixture.get("status") or {}).get("short")

        if status not in FINISHED_STATUSES:
            continue

        home = teams.get("home") or {}
        away = teams.get("away") or {}

        if team_id == home.get("id"):
            team_venue = "home"
            opponent = away.get("name")
            goals_for = goals.get("home")
            goals_against = goals.get("away")

        elif team_id == away.get("id"):
            team_venue = "away"
            opponent = home.get("name")
            goals_for = goals.get("away")
            goals_against = goals.get("home")

        else:
            continue

        if venue is not None and team_venue != venue:
            continue

        if not isinstance(goals_for, int) or not isinstance(goals_against, int):
            continue

        if goals_for > goals_against:
            result = "W"
        elif goals_for == goals_against:
            result = "D"
        else:
            result = "L"

        completed.append({
            "date": fixture.get("date"),
            "venue": team_venue,
            "opponent": opponent,
            "goals_for": goals_for,
            "goals_against": goals_against,
            "result": result,
        })

    completed.sort(
        key=lambda game: game["date"] or "",
        reverse=True,
    )

    recent = completed[:5]

    if not recent:
        return {
            "available": False,
            "matches": 0,
            "reason": "Dados recentes insuficientes.",
        }

    results = Counter(game["result"] for game in recent)

    goals_for = sum(game["goals_for"] for game in recent)
    goals_against = sum(game["goals_against"] for game in recent)

    return {
        "available": True,
        "matches": len(recent),
        "wins": results["W"],
        "draws": results["D"],
        "losses": results["L"],
        "goals_for": goals_for,
        "goals_against": goals_against,
        "average_goals_for": round(goals_for / len(recent), 2),
        "average_goals_against": round(goals_against / len(recent), 2),
        "points": results["W"] * 3 + results["D"],
        "recent_results": [game["result"] for game in recent],
        "games": recent,
    }

