
from core.config import settings
from core.models import Candidate


def _format_team_statistics(name: str, stats: dict, venue: str) -> list[str]:
    """Transforma estatísticas reais em critérios legíveis."""

    if not stats or not stats.get("available"):
        return [
            f"{name}: histórico recente insuficiente para análise."
        ]

    matches = stats.get("matches", 0)

    if matches < 5:
        return [
            f"{name}: somente {matches} jogos concluídos disponíveis."
        ]

    wins = stats.get("wins", 0)
    draws = stats.get("draws", 0)
    losses = stats.get("losses", 0)

    goals_for = stats.get("average_goals_for", 0)
    goals_against = stats.get("average_goals_against", 0)

    return [
        f"{name}: últimos {matches} jogos — "
        f"{wins} vitórias, {draws} empates e {losses} derrotas.",
        f"{name}: média de {goals_for:.2f} gols marcados "
        f"e {goals_against:.2f} sofridos por jogo.",
    ]


def analyze_candidate(raw: dict) -> Candidate | None:
    """Valida a cotação e acrescenta critérios estatísticos reais."""

    try:
        odds = float(raw["odds"])
        home = str(raw["home"]).strip()
        away = str(raw["away"]).strip()
        selection = str(raw["selection"]).strip()
        score_raw = raw.get("score")
        score = int(score_raw) if score_raw is not None else None
        reasons = list(raw.get("reasons", []))
    except (KeyError, TypeError, ValueError):
        return None

    if not settings.min_odds <= odds <= settings.max_odds:
        return None

    if not home or not away or selection not in (home, away):
        return None

    if score is not None and not 0 <= score <= 100:
        return None

    if len(reasons) < 2:
        return None

    statistics = raw.get("statistics") or {}

    home_stats = statistics.get("home")
    away_stats = statistics.get("away")

    reasons.extend(
        _format_team_statistics(home, home_stats, "home")
    )

    reasons.extend(
        _format_team_statistics(away, away_stats, "away")
    )

    return Candidate(
        home=home,
        away=away,
        selection=selection,
        odds=odds,
        score=score,
        reasons=reasons,
        source=str(raw.get("source", "API-Football")),
        fixture_id=raw.get("fixture_id"),
        league=str(raw.get("league", "Competição não informada")),
        kickoff=str(raw.get("kickoff", "Horário não informado")),
        bookmaker=str(raw.get("bookmaker", "Casa não informada")),
    )
