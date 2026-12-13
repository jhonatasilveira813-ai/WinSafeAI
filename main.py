
import json
from itertools import combinations
from pathlib import Path

from core.config import settings
from core.scanner import run_scan
from core.telegram_bot import send_message

SENT_FILE = Path(__file__).resolve().parent / "data" / "sent_alerts.json"

MIN_DOUBLE_ODDS = 1.70
MAX_DOUBLE_ODDS = 2.00
MAX_DOUBLES_PER_SCAN = 2


def load_sent_keys():
    try:
        return set(json.loads(SENT_FILE.read_text(encoding="utf-8")))
    except (FileNotFoundError, json.JSONDecodeError, TypeError):
        return set()


def save_sent_keys(keys):
    SENT_FILE.parent.mkdir(parents=True, exist_ok=True)
    SENT_FILE.write_text(
        json.dumps(sorted(keys), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def choose_doubles(opportunities, sent_keys=None):
    if sent_keys is None:
        sent_keys = set()

    valid_doubles = []

    for first, second in combinations(opportunities, 2):
        if first.fixture_id is None or second.fixture_id is None:
            continue

        if first.fixture_id == second.fixture_id:
            continue

        combined_odds = first.odds * second.odds

        if MIN_DOUBLE_ODDS <= combined_odds <= MAX_DOUBLE_ODDS:
            key = double_key(first, second)

            if key in sent_keys:
                continue

            score = (first.score or 0) + (second.score or 0)
            distance = abs(combined_odds - 1.85)

            valid_doubles.append(
                (score, distance, first, second, combined_odds)
            )

    # Prioriza pontuação e proximidade da odd ideal de 1.85.
    valid_doubles.sort(key=lambda item: (-item[0], item[1]))

    selected = []
    used_fixtures = set()

    for _, _, first, second, combined_odds in valid_doubles:
        if len(selected) >= MAX_DOUBLES_PER_SCAN:
            break

        # Não reutiliza jogos em outras duplas da mesma varredura.
        if first.fixture_id in used_fixtures:
            continue

        if second.fixture_id in used_fixtures:
            continue

        selected.append((first, second, combined_odds))

        used_fixtures.add(first.fixture_id)
        used_fixtures.add(second.fixture_id)

    return selected


def double_key(first, second):
    keys = sorted([first.alert_key(), second.alert_key()])
    return "DOUBLE:" + "|".join(keys)


def format_double(first, second, combined_odds, number):
    return (
        f"🎯 WINSAFE AI — DUPLA {number} PARA AVALIAÇÃO\n\n"
        "SELEÇÃO 1\n"
        f"{first.home} x {first.away}\n"
        f"Escolha: {first.selection}\n"
        f"Odd: {first.odds:.2f}\n"
        f"Competição: {first.league}\n\n"
        "SELEÇÃO 2\n"
        f"{second.home} x {second.away}\n"
        f"Escolha: {second.selection}\n"
        f"Odd: {second.odds:.2f}\n"
        f"Competição: {second.league}\n\n"
        f"📊 ODD COMBINADA: {combined_odds:.2f}\n\n"
        "⚠️ Dupla sugerida apenas para avaliação. "
        "Não representa probabilidade calculada nem garantia de resultado."
    )


def main():
    print("=" * 56)
    print(" WINSAFE AI | Vitória simples + Duplas")
    print("=" * 56)
    print(f"Odds individuais: {settings.min_odds:.2f} a {settings.max_odds:.2f}")
    print(f"Odd da dupla: {MIN_DOUBLE_ODDS:.2f} a {MAX_DOUBLE_ODDS:.2f}")
    print(f"Máximo de duplas por varredura: {MAX_DOUBLES_PER_SCAN}")
    print(f"Modo: {'DEMONSTRAÇÃO' if settings.demo_mode else 'API-Football REAL'}")

    try:
        opportunities = run_scan()
    except Exception as exc:
        print(f"Erro durante a varredura: {exc}")
        return

    if not opportunities:
        print("Nenhuma cotação passou pelos filtros.")
        return

    print(f"\nCotações encontradas: {len(opportunities)}")

    for item in opportunities:
        print(item.to_text())
        print("-" * 56)

    if not (
        settings.send_telegram
        and settings.telegram_token
        and settings.telegram_chat_id
    ):
        print("Telegram desativado ou não configurado.")
        return

    sent_keys = load_sent_keys()

    selected_doubles = choose_doubles(opportunities, sent_keys)

    if selected_doubles:
        print(f"\nDuplas aprovadas para avaliação: {len(selected_doubles)}")

        for number, (first, second, combined_odds) in enumerate(
            selected_doubles, start=1
        ):
            print(format_double(first, second, combined_odds, number))
    else:
        print("Nenhuma dupla nova atende aos critérios nesta consulta.")

    messages = []
    new_keys = set()

    # Mantém o envio das cotações individuais ainda não enviadas.
    new_items = [
        item for item in opportunities
        if item.alert_key() not in sent_keys
    ]

    if new_items:
        messages.append(
            "⚽ WINSAFE AI — COTAÇÕES PARA AVALIAÇÃO\n\n"
            + "\n\n--------------------\n\n".join(
                item.to_text() for item in new_items
            )
        )
        new_keys.update(item.alert_key() for item in new_items)

    # Adiciona até duas duplas novas na mesma mensagem.
    for number, (first, second, combined_odds) in enumerate(
        selected_doubles, start=1
    ):
        messages.append(
            format_double(first, second, combined_odds, number)
        )
        new_keys.add(double_key(first, second))

    if not messages:
        print("Nenhum alerta novo para enviar.")
        return

    message = "\n\n====================\n\n".join(messages)

    if send_message(message):
        sent_keys.update(new_keys)
        save_sent_keys(sent_keys)
        print("Telegram: alertas enviados com sucesso.")
    else:
        print("Falha no envio. Alertas não foram marcados como enviados.")


if __name__ == "__main__":
    main()
