from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from difflib import SequenceMatcher
import time

from core.config import settings
from core.analyzer import analyze_candidate
from core.pitchapi import (
    PitchAPI, parse_time, norm_name,
    validate_history, build_standings
)
from core.therundown import TheRundown, event_selections


def _similar(a, b):
    a, b = norm_name(a), norm_name(b)
    if not a or not b:
        return 0
    if a == b or a in b or b in a:
        return 1.0
    return SequenceMatcher(None, a, b).ratio()


def _match_pitch(event, fixtures):
    teams = event.get("teams") or []
    rh = next((t for t in teams if t.get("is_home")), None)
    ra = next((t for t in teams if t.get("is_away")), None)

    if not rh or not ra:
        return None

    rtime = parse_time(event.get("event_date"))
    if not rtime:
        return None

    matches = []

    for fixture in fixtures:
        ph = (fixture.get("home_team") or {}).get("name")
        pa = (fixture.get("away_team") or {}).get("name")
        ptime = parse_time(fixture.get("time_utc"))

        if not ph or not pa or not ptime:
            continue

        if abs((ptime - rtime).total_seconds()) > 600:
            continue

        score = (
            _similar(rh.get("name"), ph)
            + _similar(ra.get("name"), pa)
        ) / 2

        if score >= 0.88:
            matches.append((score, fixture))

    matches.sort(key=lambda item: item[0], reverse=True)

    if not matches:
        return None

    # Se duas partidas forem igualmente plaus?veis, n?o arrisca associar
    # uma cota??o ao jogo errado.
    if len(matches) > 1 and matches[0][0] - matches[1][0] < 0.03:
        return None

    return matches[0][1]


def _find_table_team(table, name):
    target = norm_name(name)
    for team in table.values():
        if norm_name(team.get("name", "")) == target:
            return team
    return None


def _valid_table(table, home, away):
    if not table or len(table) < 8:
        return False

    rows = list(table.values())
    played = [row.get("played", 0) for row in rows]

    if not played or min(played) < 5:
        return False

    # Uma diferen?a grande de partidas disputadas sugere tabela incompleta.
    if max(played) - min(played) > 2:
        return False

    return (
        _find_table_team(table, home) is not None
        and _find_table_team(table, away) is not None
    )


def _fmt_overall(name, stats):
    item = stats["overall"]
    return (
        f"{name}: {item['played']} jogos recentes, "
        f"{item['wins']}V/{item['draws']}E/{item['losses']}D; "
        f"{item['gf']} gols marcados e {item['ga']} sofridos."
    )


def _fmt_venue(name, venue, stats):
    played = stats["played"]
    wins = stats["wins"]
    rate = wins / played * 100 if played else 0
    label = "em casa" if venue == "home" else "fora de casa"

    return (
        f"{name} {label}: {played} jogos, {wins} vit?rias "
        f"({rate:.1f}% de aproveitamento em vit?rias)."
    )


def run_scan():
    pitch = PitchAPI()
    rundown = TheRundown()

    today = datetime.now(
        ZoneInfo(settings.timezone)
    ).date()

    dates = [
        (today + timedelta(days=i)).isoformat()
        for i in range(settings.scan_days_ahead + 1)
    ]

    sports = rundown.soccer_sports()
    print(f"Competi??es de futebol catalogadas: {len(sports)}")

    candidates = []
    history_cache = {}
    seen = set()

    rejected = {
        "historico": 0,
        "classificacao": 0,
        "temporada": 0,
        "vantagem_pontos": 0,
        "desempenho": 0,
        "mapeamento": 0,
    }

    for date in dates:
        fixtures = pitch.fixtures(date)
        print(f"{date}: {len(fixtures)} jogos no PitchAPI.")

        for sport in sports:
            events = rundown.events(sport["sport_id"], date)

            for event in events:
                selections = event_selections(event)
                if not selections:
                    continue

                fixture = _match_pitch(event, fixtures)
                if not fixture:
                    rejected["mapeamento"] += 1
                    continue

                league_id = (fixture.get("league") or {}).get("id")
                if not league_id:
                    rejected["temporada"] += 1
                    continue

                if league_id not in history_cache:
                    history_cache[league_id] = pitch.league_history_data(league_id)

                league_meta, history = history_cache[league_id]

                # Sem identifica??o da temporada, n?o usa hist?rico
                # que possa misturar ?pocas diferentes.
                season = (
                    league_meta.get("season")
                    if isinstance(league_meta, dict) else None
                )
                if season in (None, ""):
                    rejected["temporada"] += 1
                    continue

                if not history:
                    rejected["historico"] += 1
                    continue

                kickoff = parse_time(event.get("event_date"))
                if not kickoff or kickoff <= datetime.now(timezone.utc):
                    continue

                home = (fixture.get("home_team") or {}).get("name")
                away = (fixture.get("away_team") or {}).get("name")

                if not home or not away:
                    rejected["mapeamento"] += 1
                    continue

                home_stats = validate_history(history, home, kickoff)
                away_stats = validate_history(history, away, kickoff)

                if not home_stats or not away_stats:
                    rejected["historico"] += 1
                    continue

                table = build_standings(history, kickoff)

                if not _valid_table(table, home, away):
                    rejected["classificacao"] += 1
                    continue

                home_row = _find_table_team(table, home)
                away_row = _find_table_team(table, away)

                if not home_row or not away_row:
                    rejected["classificacao"] += 1
                    continue

                for quote in selections:
                    odds = quote["odds"]

                    if not settings.min_odds <= odds <= settings.max_odds:
                        continue

                    home_similarity = _similar(quote["selection"], home)
                    away_similarity = _similar(quote["selection"], away)

                    if max(home_similarity, away_similarity) < 0.88:
                        rejected["mapeamento"] += 1
                        continue

                    if abs(home_similarity - away_similarity) < 0.05:
                        rejected["mapeamento"] += 1
                        continue

                    selection = home if home_similarity > away_similarity else away

                    key = (fixture.get("id"), selection)
                    if key in seen:
                        continue

                    if selection == home:
                        selected_stats = home_stats["home"]
                        opponent_stats = away_stats["away"]
                        selected_row = home_row
                        opponent_row = away_row
                        selected_venue = "home"
                        opponent_venue = "away"
                    else:
                        selected_stats = away_stats["away"]
                        opponent_stats = home_stats["home"]
                        selected_row = away_row
                        opponent_row = home_row
                        selected_venue = "away"
                        opponent_venue = "home"

                    # Exige pelo menos tr?s partidas de cada equipe
                    # na condi??o de mando relevante.
                    if (
                        selected_stats.get("played", 0) < 3
                        or opponent_stats.get("played", 0) < 3
                    ):
                        rejected["desempenho"] += 1
                        continue

                    selected_rate = (
                        selected_stats["wins"] / selected_stats["played"]
                    )

                    if selected_rate < 0.60:
                        rejected["desempenho"] += 1
                        continue

                    points_difference = (
                        selected_row["points"] - opponent_row["points"]
                    )

                    if not 3 <= points_difference <= 12:
                        rejected["vantagem_pontos"] += 1
                        continue

                    reasons = [
                        _fmt_overall(home, home_stats),
                        _fmt_overall(away, away_stats),
                        _fmt_venue(selection, selected_venue, selected_stats),
                        _fmt_venue(
                            away if selection == home else home,
                            opponent_venue,
                            opponent_stats
                        ),
                        (
                            f"Classifica??o reconstru?da antes do jogo "
                            f"(temporada {season}): {selection} "
                            f"{selected_row['points']} pontos; advers?rio "
                            f"{opponent_row['points']} pontos; "
                            f"vantagem de {points_difference} pontos."
                        ),
                    ]

                    raw = {
                        "home": home,
                        "away": away,
                        "selection": selection,
                        "odds": odds,
                        "score": None,
                        "reasons": reasons,
                        "stats": {
                            "validated": True,
                            "screening_score": None,
                        },
                        "fixture_id": fixture["id"],
                        "league": (fixture.get("league") or {}).get("name"),
                        "kickoff": event.get("event_date"),
                        "bookmaker": quote["bookmaker"],
                        "odds_updated_at": quote.get("updated_at"),
                    }

                    candidate = analyze_candidate(raw)

                    if candidate:
                        candidates.append(candidate)
                        seen.add(key)

            time.sleep(1.1)

    print("\nRESUMO DOS FILTROS")
    print(f"Sele??es aprovadas: {len(candidates)}")
    print(f"Descartadas por hist?rico: {rejected['historico']}")
    print(f"Descartadas por classifica??o: {rejected['classificacao']}")
    print(f"Descartadas por temporada n?o identificada: {rejected['temporada']}")
    print(f"Descartadas por vantagem de pontos: {rejected['vantagem_pontos']}")
    print(f"Descartadas por desempenho em casa/fora: {rejected['desempenho']}")
    print(f"Descartadas por mapeamento amb?guo: {rejected['mapeamento']}")

    return candidates
