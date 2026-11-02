import os

import httpx

class TelegramSendRejected(RuntimeError):
    """The request was rejected or was not initiated."""

class TelegramDeliveryUnknown(RuntimeError):
    """Message delivery could not be confirmed."""


def send_telegram_message(
        chat_id: int,
        message: str
) -> dict:

    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")

    if not bot_token:
        raise TelegramSendRejected(
            "TELEGRAM_BOT_TOKEN is not configured"
        )

    if not isinstance(message, str) or not message.strip():
        raise TelegramSendRejected(
            "Telegram message must contain text"
        )

    if len(message) > 4096:
        raise TelegramSendRejected(
            "Telegram message exceeds the supported length"
        )

    url = (
        f"https://api.telegram.org/"
        f"bot{bot_token}/sendMessage"
    )

    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                url,
                json={
                    "chat_id": chat_id,
                    "text": message
                }
            )

    except httpx.RequestError:
        raise TelegramDeliveryUnknown(
            "Telegram request failed; delivery is unknown"
        ) from None

    if 400 <= response.status_code < 500:
        raise TelegramSendRejected(
            f"Telegram rejected the request "
            f"(HTTP {response.status_code})"
        )

    if not 200 <= response.status_code < 300:
        raise TelegramDeliveryUnknown(
            f"Unexpected Telegram response "
            f"(HTTP {response.status_code})"
        )

    try:
        data = response.json()

    except ValueError:
        raise TelegramDeliveryUnknown(
            "Telegram returned an unreadable response"
        ) from None

    if not isinstance(data, dict):
        raise TelegramDeliveryUnknown(
            "Telegram returned an unexpected response"
        )

    if data.get("ok") is False:
        raise TelegramSendRejected(
            "Telegram reported that the request failed"
        )

    result = data.get("result")

    if (
        data.get("ok") is not True
        or not isinstance(result, dict)
        or not isinstance(result.get("message_id"), int)
    ):
        raise TelegramDeliveryUnknown(
            "Telegram did not confirm the sent message"
        )

    return data