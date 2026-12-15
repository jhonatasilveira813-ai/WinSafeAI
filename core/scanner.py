
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from core.analyzer import analyze_candidate
from core.api_football import APIFootballClient
from core.config import settings
from core.statistics import summarize_team_form


WIN_MARKET_NAMES = {
    "match winner",
    "1x2",
    "full time result",
    "fulltime result",
    "regular time result",
}

HOME_LABELS = {"home", "1"}
AWAY_LABELS = {"away", "2"}


def _market_is_match_winner(name: str) -> bool:
    return " ".join(str(name).lower().split()) in WIN_MARKET_NAMES


def _selection_for_team(value: str, home: str, away: str):
    label = " ".join(str(value).strip().lower().split())

    if label in HOME_LABELS or label == home.strip().lower():
        return home

    if label in AWAY_LABELS or label == away.strip().lower():
        return away

    return None


def _parse_kickoff(value):
    """Converte o horário da API para datetime com fuso."""
    if not value:
        return None

    try:
        parsed = datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed.astimezone(timezone.utc)

    except (ValueError, TypeError):
        return None


def _load_fixtures(client, scan_date):
    """Busca os jogos e indexa pelo ID."""
    payload = client.get("fixtures", {"date": scan_date})
    fixtures = {}

    for item in payload.get("response", []) or []:
        fixture = item.get("fixture") or {}
        fixture_id = fixture.get("id")
        teams = item.get("teams") or {}
        league = item.get("league") or {}

        home_data = teams.get("home") or {}
        away_data = teams.get("away") or {}

        home = home_data.get("name")
        away = away_data.get("name")

        if fixture_id and home and away:
            fixtures[fixture_id] = {
                "home": home,
                "away": away,
                "home_id": home_data.get("id"),
                "away_id": away_data.get("id"),
                "league": league.get("name")
                or "Competição não informada",
                "league_id": league.get("id"),
                "season": league.get("season"),
                "kickoff": fixture.get("date"),
                "status": (fixture.get("status") or {}).get("short"),
            }

    return fixtures


def _extract_candidates(payload, fixtures):
    found = {}
    now_utc = datetime.now(timezone.utc)

    for item in payload.get("response", []) or []:
        fixture_id = (item.get("fixture") or {}).get("id")
        match = fixtures.get(fixture_id)

        if not match:
            continue

        # Somente partidas ainda não iniciadas.
        if match["status"] != "NS":
            continue

        kickoff = _parse_kickoff(match["kickoff"])

        if kickoff is None or kickoff <= now_utc:
            continue

        home = match["home"]
        away = match["away"]

        for bookmaker in item.get("bookmakers", []) or []:
            bookmaker_name = (
                bookmaker.get("name") or "Casa não informada"
            )

            for bet in bookmaker.get("bets", []) or []:
                if not _market_is_match_winner(bet.get("name", "")):
                    continue

                for value in bet.get("values", []) or []:
                    selection = _selection_for_team(
                        value.get("value", ""),
                        home,
                        away,
                    )

                    if selection is None:
                        continue

                    try:
                        odd = float(value.get("odd"))
                    except (TypeError, ValueError):
                        continue

                    if not settings.min_odds <= odd <= settings.max_odds:
                        continue

                    key = (fixture_id, selection)
                    current = found.get(key)

                    if current is None or odd > current["odds"]:
                        found[key] = {
                            "home": home,
                            "away": away,
                            "selection": selection,
                            "odds": odd,
                            "score": None,
                            "reasons": [
                                "Mercado Match Winner (1X2) identificado.",
                                f"Odd dentro da faixa configurada: {odd:.2f}.",
                                "Cotação disponível na casa informada.",
                                "Partida futura e ainda não iniciada.",
                            ],
                            "source": "API-Football",
                            "fixture_id": fixture_id,
                            "league": match["league"],
                            "kickoff": match["kickoff"],
                            "bookmaker": bookmaker_name,
                        }

    candidates = []

    for raw in found.values():
        candidate = analyze_candidate(raw)

        if candidate:
            # Mantém somente os critérios originais.
            # As estatísticas serão acrescentadas depois.
            candidate.reasons = list(raw["reasons"])
            candidates.append(candidate)

    return candidates


def _load_team_statistics(
    client,
    candidates,
    fixtures,
    max_teams=6,
):
    """Busca estatísticas recentes com limite e controle de falhas."""

    selected_teams = set()
    selected_fixtures = {}

    for candidate in candidates:
        match = fixtures.get(candidate.fixture_id)

        if not match:
            continue

        try:
            season = int(match.get("season"))
            home_id = int(match.get("home_id"))
            away_id = int(match.get("away_id"))
        except (TypeError, ValueError):
            continue

        pair = {
            (home_id, season),
            (away_id, season),
        }

        new_teams = pair - selected_teams

        if len(selected_teams) + len(new_teams) > max_teams:
            continue

        selected_teams.update(pair)

        selected_fixtures[candidate.fixture_id] = (
            home_id,
            away_id,
            season,
        )

    team_cache = {}
    stats_requests = 0

    print(
        f"Consultando histórico de até "
        f"{len(selected_teams)} equipes..."
    )

    for team_id, season in selected_teams:
        try:
            # Conta a tentativa antes da chamada.
            stats_requests += 1

            payload = client.get_last_fixtures(
                team_id=team_id,
                season=season,
                last=5,
            )

            games = payload.get("response") or []

            team_cache[(team_id, season)] = summarize_team_form(
                games,
                team_id,
            )

        except Exception as error:
            print(
                f"Falha ao consultar equipe {team_id}: {error}"
            )
            break

    statistics = {}

    for fixture_id, (home_id, away_id, season) in selected_fixtures.items():
        statistics[fixture_id] = {
            "home": team_cache.get((home_id, season)),
            "away": team_cache.get((away_id, season)),
        }

    print(
        f"Equipes consultadas com sucesso: {len(team_cache)}."
    )

    print(
        f"Tentativas de consultas estatísticas: {stats_requests}."
    )

    return statistics, stats_requests


def run_scan():
    if settings.demo_mode:
        print(
            "Modo demonstração ativado; "
            "scanner real não será consultado."
        )
        return []

    client = APIFootballClient()

    # A consulta de status também entra na contagem.
    total_requests = 1

    status = client.check_connection()
    account = (status.get("response") or {}).get("requests", {})

    if account:
        print(
            f"API conectada. Consumo informado: "
            f"{account.get('current', '?')}; "
            f"limite diário: {account.get('limit_day', '?')}."
        )

    today = datetime.now(
        ZoneInfo(settings.timezone)
    ).date()

    results = []
    all_fixtures = {}

    for offset in range(settings.scan_days_ahead + 1):
        scan_date = (
            today + timedelta(days=offset)
        ).isoformat()

        print(
            f"Consultando partidas e odds para {scan_date}..."
        )

        fixtures = _load_fixtures(client, scan_date)
        all_fixtures.update(fixtures)
        total_requests += 1

        print(
            f"  Partidas identificadas: {len(fixtures)}."
        )

        for page in range(1, settings.max_odds_pages + 1):
            payload = client.get_prematch_odds(
                scan_date,
                page,
            )
            total_requests += 1

            odds_games = payload.get("response") or []
            page_candidates = _extract_candidates(
                payload,
                fixtures,
            )

            results.extend(page_candidates)

            paging = payload.get("paging") or {}
            page_total = int(paging.get("total") or 1)

            print(
                f"  Página {page}/"
                f"{min(page_total, settings.max_odds_pages)}: "
                f"{len(odds_games)} partidas com odds; "
                f"{len(page_candidates)} candidatos futuros."
            )

            if page >= page_total or page >= settings.max_odds_pages:
                break

    # Busca estatísticas depois de reunir os candidatos.
    statistics, stats_requests = _load_team_statistics(
        client,
        results,
        all_fixtures,
        max_teams=6,
    )

    total_requests += stats_requests

    # Acrescenta os dados estatísticos aos candidatos.
    for candidate in results:
        candidate_stats = statistics.get(
            candidate.fixture_id,
            {},
        )

        raw_statistics = {
            "home": candidate_stats.get("home"),
            "away": candidate_stats.get("away"),
        }

        updated = analyze_candidate({
            "odds": candidate.odds,
            "home": candidate.home,
            "away": candidate.away,
            "selection": candidate.selection,
            "score": candidate.score,
            "reasons": candidate.reasons,
            "source": candidate.source,
            "fixture_id": candidate.fixture_id,
            "league": candidate.league,
            "kickoff": candidate.kickoff,
            "bookmaker": candidate.bookmaker,
            "statistics": raw_statistics,
        })

        if updated:
            candidate.reasons = updated.reasons

    # Remove candidatos duplicados.
    unique = {}

    for item in results:
        key = (item.fixture_id, item.selection)

        if key not in unique or item.odds > unique[key].odds:
            unique[key] = item

    print(
        f"Consultas de dados realizadas: {total_requests}."
    )

    print(
        f"Partidas futuras aprovadas: {len(unique)}."
    )

    return sorted(
        unique.values(),
        key=lambda item: item.odds,
        reverse=True,
    )
