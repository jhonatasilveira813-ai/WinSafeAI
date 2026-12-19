import argparse
import json
from itertools import combinations
from pathlib import Path
from datetime import datetime, date
from zoneinfo import ZoneInfo

from core.config import settings
from core.scanner import run_scan
from core.telegram_bot import send_message

DATA_DIR = Path(__file__).resolve().parent / "data"
SENT_FILE = DATA_DIR / "sent_alerts.json"
DAILY_FILE = DATA_DIR / "daily_doubles.json"

MIN_DOUBLE_ODDS = 1.70
MAX_DOUBLES_PER_DAY = 10


def today_key():
    return datetime.now(ZoneInfo(settings.timezone)).date().isoformat()


def _validate_string_list(value, filename):
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise RuntimeError(
            f"Arquivo de controle inv?lido: {filename}. "
            "Corrija ou restaure um backup antes de continuar."
        )
    return set(value)


def load_sent_keys():
    if not SENT_FILE.exists():
        return set()

    try:
        data = json.loads(SENT_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise RuntimeError(
            f"N?o foi poss?vel ler {SENT_FILE}: {exc}"
        ) from exc

    return _validate_string_list(data, SENT_FILE.name)


def load_daily_keys():
    if not DAILY_FILE.exists():
        return set()

    try:
        data = json.loads(DAILY_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise RuntimeError(
            f"N?o foi poss?vel ler {DAILY_FILE}: {exc}"
        ) from exc

    if not isinstance(data, dict):
        raise RuntimeError(f"Formato inv?lido em {DAILY_FILE.name}.")

    saved_date = data.get("date")
    if not isinstance(saved_date, str):
        raise RuntimeError(f"Data inv?lida em {DAILY_FILE.name}.")

    try:
        date.fromisoformat(saved_date)
    except ValueError as exc:
        raise RuntimeError(f"Data inv?lida em {DAILY_FILE.name}.") from exc

    keys = _validate_string_list(
        data.get("double_keys"), DAILY_FILE.name
    )

    if saved_date > today_key():
        raise RuntimeError(
            "O arquivo de duplas cont?m uma data futura. "
            "Execu??o interrompida por seguran?a."
        )

    if saved_date != today_key():
        return set()

    if len(keys) > MAX_DOUBLES_PER_DAY:
        raise RuntimeError(
            "O arquivo di?rio cont?m mais duplas que o limite permitido."
        )

    return keys


def _atomic_write(path, content):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(path.name + ".tmp")
    try:
        temp_path.write_text(content, encoding="utf-8")
        temp_path.replace(path)
    finally:
        if temp_path.exists():
            temp_path.unlink()


def save_sent_keys(keys):
    _atomic_write(
        SENT_FILE,
        json.dumps(sorted(keys), ensure_ascii=False, indent=2)
    )


def save_daily_keys(keys):
    if len(keys) > MAX_DOUBLES_PER_DAY:
        raise RuntimeError("Limite di?rio de duplas excedido.")

    content = json.dumps({
        "date": today_key(),
        "double_keys": sorted(keys)
    }, ensure_ascii=False, indent=2)

    _atomic_write(DAILY_FILE, content)


def double_key(a, b):
    return "DOUBLE:" + "|".join(sorted([
        a.alert_key(),
        b.alert_key()
    ]))


def choose_doubles(items, sent, remaining):
    pairs = []

    for a, b in combinations(items, 2):
        if a.fixture_id == b.fixture_id:
            continue

        total = a.odds * b.odds
        key = double_key(a, b)

        if total >= MIN_DOUBLE_ODDS and key not in sent:
            pairs.append((total, a, b))

    pairs.sort(key=lambda x: x[0])

    chosen = []
    used = set()

    for total, a, b in pairs:
        if len(chosen) >= remaining:
            break

        if a.fixture_id in used or b.fixture_id in used:
            continue

        chosen.append((a, b, total))
        used.update([a.fixture_id, b.fixture_id])

    return chosen


def format_double(a, b, total, number):
    return (
        f"?? WINSAFE AI ? DUPLA {number} PARA AVALIA??O\n\n"
        f"1) {a.home} x {a.away}\n"
        f"Escolha: {a.selection} | Odd: {a.odds:.2f}\n"
        f"Atualizacao da odd: {a.odds_updated_at or chr(110)+chr(97)+chr(111)+chr(32)+chr(105)+chr(110)+chr(102)+chr(111)+chr(114)+chr(109)+chr(97)+chr(100)+chr(97)}\n"
        f"Competi??o: {a.league} | Casa: {a.bookmaker}\n\n"
        f"2) {b.home} x {b.away}\n"
        f"Escolha: {b.selection} | Odd: {b.odds:.2f}\n"
        f"Atualizacao da odd: {b.odds_updated_at or chr(110)+chr(97)+chr(111)+chr(32)+chr(105)+chr(110)+chr(102)+chr(111)+chr(114)+chr(109)+chr(97)+chr(100)+chr(97)}\n"
        f"Competi??o: {b.league} | Casa: {b.bookmaker}\n\n"
        f"ODD COMBINADA: {total:.2f}\n"
        "?? Dupla para avalia??o; n?o representa garantia de resultado."
    )


def deliver(message, live):
    if live:
        return send_message(message, enabled=True)

    print("\n" + "-" * 58)
    print("SIMULA??O ? mensagem que seria enviada:")
    print(message)
    print("-" * 58)
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--send",
        action="store_true",
        help="Autoriza envio real ao Telegram."
    )
    args = parser.parse_args()

    live = args.send

    print("=" * 58)
    print("WINSAFE AI | Vit?ria simples + hist?rico estat?stico")
    print(f"Odds individuais: {settings.min_odds:.2f}?{settings.max_odds:.2f}")
    print(f"Odd m?nima da dupla: {MIN_DOUBLE_ODDS:.2f}")
    print(f"Limite di?rio: {MAX_DOUBLES_PER_DAY} duplas")

    if live and not settings.send_telegram:
        print("Envio bloqueado: SEND_TELEGRAM est? desabilitado.")
        return

    if live:
        print("MODO: ENVIO REAL AUTORIZADO PELO ARGUMENTO --send")
    else:
        print("MODO: SIMULA??O ? nenhuma mensagem ser? enviada.")

    if not settings.pitchapi_key or not settings.therundown_key:
        print("Configure as APIs no .env.")
        return

    # Validar os registros ANTES de consultar APIs ou enviar mensagens.
    try:
        sent = load_sent_keys()
        daily_keys = load_daily_keys()
    except RuntimeError as exc:
        print(f"CONTROLE DE SEGURAN?A: {exc}")
        print("Nenhuma consulta ou mensagem foi realizada.")
        return

    remaining = max(0, MAX_DOUBLES_PER_DAY - len(daily_keys))
    print(f"\nDuplas j? registradas hoje: {len(daily_keys)}")
    print(f"Vagas restantes hoje: {remaining}")

    try:
        opportunities = run_scan()
    except Exception as exc:
        print(f"Erro na varredura: {type(exc).__name__}: {exc}")
        return

    if not opportunities:
        print("Nenhuma sele??o passou por todos os filtros.")
        return

    new_items = [
        item for item in opportunities
        if item.alert_key() not in sent
    ]

    print(f"\nSele??es aprovadas: {len(opportunities)}")
    print(f"Sele??es ainda n?o enviadas: {len(new_items)}")

    for item in new_items:
        message = (
            "? WINSAFE AI ? SELE??O VALIDADA\n\n" + item.to_text()
        )

        if live:
            if send_message(message, enabled=True):
                sent.add(item.alert_key())
                save_sent_keys(sent)
                print(f"Sele??o enviada: {item.home} x {item.away}")
            else:
                print(f"Falha no envio: {item.home} x {item.away}")
        else:
            deliver(message, live=False)

    doubles = choose_doubles(
        opportunities,
        sent | daily_keys,
        remaining
    )

    if not doubles:
        print("\nNenhuma dupla nova dispon?vel dentro dos crit?rios.")
        print(f"Total de duplas registradas hoje: {len(daily_keys)}")
        return

    successful = 0

    for a, b, total in doubles:
        number = len(daily_keys) + 1
        key = double_key(a, b)
        message = format_double(a, b, total, number)

        if live:
            if send_message(message, enabled=True):
                sent.add(key)
                daily_keys.add(key)
                save_sent_keys(sent)
                save_daily_keys(daily_keys)
                successful += 1
                print(f"Dupla {number} enviada e registrada: odd {total:.2f}")
            else:
                print(f"Falha no envio da dupla {number}.")
                break
        else:
            deliver(message, live=False)

    print("\nRESUMO")
    if live:
        print(f"Duplas enviadas nesta execu??o: {successful}")
    else:
        print(f"Duplas simuladas nesta execu??o: {len(doubles)}")
        print("Nenhum registro foi alterado durante a simula??o.")

    print(f"Duplas j? registradas hoje: {len(daily_keys)}")
    print(f"Vagas restantes: {MAX_DOUBLES_PER_DAY - len(daily_keys)}")


if __name__ == "__main__":
    main()
