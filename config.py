import os
from dataclasses import dataclass


@dataclass
class Config:
    bot_token: str
    database_path: str = "offers.db"
    offer_ttl_hours: int = 8

    @classmethod
    def from_env(cls):
        bot_token = os.getenv("BOT_TOKEN", "9156153758:AAG6Q9bxbPFuDZls0wHO_Qb75GXLVAHAJns").strip()
        if not bot_token:
            raise ValueError(
                "Не задан BOT_TOKEN. Добавьте токен бота в переменные окружения."
            )

        database_path = os.getenv("DATABASE_PATH", "offers.db").strip()
        if not database_path:
            database_path = "offers.db"

        try:
            offer_ttl_hours = int(os.getenv("OFFER_TTL_HOURS", "8"))
        except ValueError:
            raise ValueError("OFFER_TTL_HOURS должен быть целым числом.")

        if offer_ttl_hours <= 0:
            raise ValueError("OFFER_TTL_HOURS должен быть больше нуля.")

        return cls(
            bot_token=bot_token,
            database_path=database_path,
            offer_ttl_hours=offer_ttl_hours,
        )
