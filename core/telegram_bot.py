import requests
from core.config import settings


def send_message(message: str) -> bool:
    if not settings.telegram_token or not settings.telegram_chat_id:
        print("Telegram não configurado: token ou chat_id ausente.")
        return False

    url = f"https://api.telegram.org/bot{settings.telegram_token}/sendMessage"
    # Telegram limita mensagens a 4096 caracteres; divide com margem de segurança.
    chunks = []
    remaining = message
    while remaining:
        if len(remaining) <= 3900:
            chunks.append(remaining)
            break
        cut = remaining.rfind("\n\n", 0, 3900)
        if cut < 500:
            cut = 3900
        chunks.append(remaining[:cut])
        remaining = remaining[cut:].lstrip()

    try:
        for chunk in chunks:
            response = requests.post(
                url,
                data={
                    "chat_id": settings.telegram_chat_id,
                    "text": chunk,
                    "disable_web_page_preview": True,
                },
                timeout=20,
            )
            response.raise_for_status()
            if not response.json().get("ok"):
                return False
        return True
    except requests.RequestException as exc:
        print(f"Falha ao enviar Telegram: {exc}")
        return False
