from core.config import settings
from core.models import Candidate


def analyze_candidate(raw: dict) -> Candidate | None:
    """Valida uma cotação 1X2 sem transformar odd em probabilidade de vitória."""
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
