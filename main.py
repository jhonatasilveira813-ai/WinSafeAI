import json
from pathlib import Path

from core.config import settings
from core.scanner import run_scan
from core.telegram_bot import send_message


SENT_FILE = Path(__file__).resolve().parent / "data" / "sent_alerts.json"


def load_sent_keys() -> set[str]:
    try:
        return set(json.loads(SENT_FILE.read_text(encoding="utf-8")))
    except (FileNotFoundError, json.JSONDecodeError, TypeError):
        return set()


def save_sent_keys(keys: set[str]) -> None:
    SENT_FILE.parent.mkdir(parents=True, exist_ok=True)
    SENT_FILE.write_text(
        json.dumps(sorted(keys), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def main():
    print("=" * 56)
    print(" WINSAFE AI | Filtro de odds — vitória simples")
    print("=" * 56)
    print(f"Faixa de odds: {settings.min_odds:.2f} a {settings.max_odds:.2f}")
    print(f"Modo: {'DEMONSTRAÇÃO' if settings.demo_mode else 'API-Football REAL'}")
    print(f"Fuso horário: {settings.timezone}")
    print()

    try:
        opportunities = run_scan()
    except Exception as exc:
        print(f"Erro durante a varredura: {exc}")
        return

    if not opportunities:
        print("Nenhuma cotação passou pelos filtros nesta consulta.")
        return

    print(f"\nCotação(ões) encontrada(s): {len(opportunities)}\n")
    for item in opportunities:
        print(item.to_text())
        print("-" * 56)

    if not (settings.send_telegram and settings.telegram_token and settings.telegram_chat_id):
        print("Telegram desativado ou não configurado; nenhum alerta enviado.")
        return

    sent_keys = load_sent_keys()
    new_items = [item for item in opportunities if item.alert_key() not in sent_keys]
    if not new_items:
        print("Nenhum alerta novo: essas oportunidades já foram notificadas.")
        return

    message = "⚽ WINSAFE AI — cotações para avaliação\n\n"
    message += "\n\n--------------------\n\n".join(item.to_text() for item in new_items)
    if send_message(message):
        sent_keys.update(item.alert_key() for item in new_items)
        save_sent_keys(sent_keys)
        print(f"Telegram: {len(new_items)} alerta(s) enviado(s).")
    else:
        print("Não foi possível enviar ao Telegram; os alertas não foram marcados como enviados.")


if __name__ == "__main__":
    main()
