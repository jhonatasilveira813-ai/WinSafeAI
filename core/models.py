from dataclasses import dataclass, field


@dataclass
class Candidate:
    home: str
    away: str
    selection: str
    odds: float
    score: int | None
    reasons: list[str] = field(default_factory=list)
    source: str = "API-Football"
    fixture_id: int | None = None
    league: str = "Competição não informada"
    kickoff: str = "Horário não informado"
    bookmaker: str = "Casa não informada"

    def alert_key(self) -> str:
        return f"{self.fixture_id or 0}:{self.selection}:{self.bookmaker}"

    def to_text(self) -> str:
        reasons = "\n".join(f"• {reason}" for reason in self.reasons)
        indicator = (
            f"Indicador interno: {self.score}/100"
            if self.score is not None
            else "Indicador interno: não calculado"
        )
        return (
            f"⚽ {self.home} x {self.away}\n"
            f"Competição: {self.league}\n"
            f"Início: {self.kickoff}\n"
            f"Mercado: Vitória simples — {self.selection}\n"
            f"Odd: {self.odds:.2f}\n"
            f"Casa: {self.bookmaker}\n"
            f"{indicator}\n"
            f"Critérios observados:\n{reasons}\n"
            "⚠️ Filtro de cotação, não previsão nem garantia de resultado."
        )
