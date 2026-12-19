from dataclasses import dataclass, field

@dataclass
class Candidate:
    home: str
    away: str
    selection: str
    odds: float
    score: int | None
    reasons: list[str] = field(default_factory=list)
    source: str = "TheRundown + PitchAPI"
    fixture_id: str | None = None
    league: str = "Competição não informada"
    kickoff: str = "Horário não informado"
    bookmaker: str = "Casa não informada"
    odds_updated_at: str | None = None

    def alert_key(self):
        return f"{self.fixture_id or 0}:{self.selection}:{self.bookmaker}"

    def to_text(self):
        details = "\n".join(f"• {x}" for x in self.reasons)
        return (
            f"⚽ {self.home} x {self.away}\n"
            f"Competição: {self.league}\nInício: {self.kickoff}\n"
            f"Mercado: Vitória simples — {self.selection}\n"
            f"Odd: {self.odds:.2f}\nCasa: {self.bookmaker}\n"
            f"Atualizacao da odd: {self.odds_updated_at or "nao informada"}\n"
            f"Indicador interno: {self.score if self.score is not None else 'não calculado'}"
            f"{'/100' if self.score is not None else ''}\n"
            f"Histórico validado:\n{details}\n"
            "⚠️ Análise estatística, não previsão garantida."
        )
