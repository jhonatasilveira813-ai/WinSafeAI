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
        # A documentação informa que /status não consome a quota diária.
        return self.get("status")

    def get_prematch_odds(self, date: str, page: int = 1):
        return self.get("odds", {"date": date, "page": page})
