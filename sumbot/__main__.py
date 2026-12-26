import logging

from .bot import build_application
from .config import load_settings


def main() -> None:
    logging.basicConfig(
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        level=logging.INFO,
    )
    # Telegram Bot API URLs contain the bot token.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    settings = load_settings()
    application = build_application(settings)
    logging.getLogger(__name__).info("Bot đang chạy, model %s", settings.gemini_model)
    application.run_polling(allowed_updates=["message"])


if __name__ == "__main__":
    main()
