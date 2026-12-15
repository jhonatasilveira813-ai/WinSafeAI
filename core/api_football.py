
import requests
from core.config import settings


BASE_URL = f"https://{settings.api_host}"


class APIFootballClient:
    def __init__(self):
        if not settings.api_key:
            raise RuntimeError("API_FOOTBALL_KEY não configurada no arquivo .env")

        self.session = requests.Session()
        self.session.headers.update({"x-apisports-key": settings.api_key})

    def get(self, endpoint: str, params: dict | None = None):
        response = self.session.get(
            f"{BASE_URL}/{endpoint.lstrip('/')}",
            params=params or {},
            timeout=settings.request_timeout,
        )

        if response.status_code == 429:
            raise RuntimeError(
                "API-Football retornou 429: limite de requisições atingido. "
                "Aguarde a renovação do limite diário."
            )

        response.raise_for_status()
        payload = response.json()
        errors = payload.get("errors")

        if errors:
            raise RuntimeError(f"Erro da API-Football: {errors}")

        return payload

    def check_connection(self):
        return self.get("status")

    def get_prematch_odds(self, date: str, page: int = 1):
        return self.get("odds", {"date": date, "page": page})

    def get_last_fixtures(self, team_id: int, season: int, last: int = 5):
        if not isinstance(team_id, int) or team_id <= 0:
            raise ValueError("ID da equipe inválido.")

        if not isinstance(season, int) or season < 1900:
            raise ValueError("Temporada inválida.")

        if not isinstance(last, int) or not 1 <= last <= 20:
            raise ValueError("A quantidade de jogos deve ficar entre 1 e 20.")

        return self.get(
            "fixtures",
            {
                "team": team_id,
                "season": season,
                "last": last,
            },
        )
