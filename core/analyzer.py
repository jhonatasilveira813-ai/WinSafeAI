from core.config import settings
from core.models import Candidate

def analyze_candidate(raw):
    try:
        odds = float(raw["odds"])
        home, away = str(raw["home"]).strip(), str(raw["away"]).strip()
        selection = str(raw["selection"]).strip()
        reasons = list(raw["reasons"])
        stats = raw["stats"]
    except (KeyError, TypeError, ValueError):
        return None
    if not settings.min_odds <= odds <= settings.max_odds:
        return None
    if not home or not away or selection not in (home, away):
        return None
    if not stats.get("validated") or len(reasons) < 3:
        return None
    return Candidate(
        home=home, away=away, selection=selection, odds=odds,
        score=stats.get("screening_score"), reasons=reasons,
        source="TheRundown + PitchAPI", fixture_id=str(raw.get("fixture_id")),
        league=raw.get("league", "Competição não informada"),
        kickoff=raw.get("kickoff", "Horário não informado"),
        bookmaker=raw.get("bookmaker", "Casa não informada"),
        odds_updated_at=raw.get("odds_updated_at"),
    )
