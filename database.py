import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional


@dataclass
class Offer:
    id: int
    business_connection_id: str
    chat_id: int
    source_message_id: int
    buyer_id: int
    buyer_name: str
    buyer_username: Optional[str]
    gift_url: str
    gift_name: str
    gift_number: str
    language: str
    amount: float
    currency: str
    created_at: datetime
    expires_at: datetime
    status: str
    recipient_username: Optional[str] = None


class OfferDatabase:
    def __init__(self, database_path: str = "offers.db"):
        self.connection = sqlite3.connect(database_path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS offers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                business_connection_id TEXT NOT NULL DEFAULT '',
                chat_id INTEGER NOT NULL DEFAULT 0,
                source_message_id INTEGER NOT NULL DEFAULT 0,
                buyer_id INTEGER NOT NULL,
                buyer_name TEXT NOT NULL,
                buyer_username TEXT,
                gift_url TEXT NOT NULL,
                gift_name TEXT NOT NULL,
                gift_number TEXT NOT NULL,
                language TEXT NOT NULL DEFAULT 'ru',
                amount REAL NOT NULL,
                currency TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                recipient_username TEXT
            )
        """)
        self.connection.commit()

    @staticmethod
    def _to_datetime(value):
        if isinstance(value, datetime):
            result = value
        else:
            result = datetime.fromisoformat(str(value))
        if result.tzinfo is None:
            result = result.replace(tzinfo=timezone.utc)
        return result

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Offer:
        return Offer(
            id=row["id"],
            business_connection_id=row["business_connection_id"],
            chat_id=row["chat_id"],
            source_message_id=row["source_message_id"],
            buyer_id=row["buyer_id"],
            buyer_name=row["buyer_name"],
            buyer_username=row["buyer_username"],
            gift_url=row["gift_url"],
            gift_name=row["gift_name"],
            gift_number=row["gift_number"],
            language=row["language"],
            amount=row["amount"],
            currency=row["currency"],
            created_at=OfferDatabase._to_datetime(row["created_at"]),
            expires_at=OfferDatabase._to_datetime(row["expires_at"]),
            status=row["status"],
            recipient_username=row["recipient_username"],
        )

    def create_offer(
        self,
        *,
        business_connection_id: str,
        chat_id: int,
        source_message_id: int,
        buyer_id: int,
        buyer_name: str,
        buyer_username: Optional[str],
        gift_url: str,
        gift_name: str,
        gift_number: str,
        language: str,
        amount: float,
        currency: str,
        created_at,
        expires_at,
        recipient_username: Optional[str] = None,
    ) -> Offer:
        cursor = self.connection.execute(
            """
            INSERT INTO offers (
                business_connection_id, chat_id, source_message_id,
                buyer_id, buyer_name, buyer_username, gift_url, gift_name,
                gift_number, language, amount, currency, created_at,
                expires_at, status, recipient_username
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (
                business_connection_id, chat_id, source_message_id,
                buyer_id, buyer_name, buyer_username, gift_url, gift_name,
                gift_number, language, amount, currency,
                self._to_datetime(created_at).isoformat(),
                self._to_datetime(expires_at).isoformat(),
                recipient_username,
            ),
        )
        self.connection.commit()
        return self.get_offer(cursor.lastrowid)

    def get_offer(self, offer_id: int) -> Offer:
        row = self.connection.execute(
            "SELECT * FROM offers WHERE id = ?", (offer_id,)
        ).fetchone()
        if row is None:
            raise LookupError(f"Оффер с ID {offer_id} не найден")
        return self._from_row(row)

    def take_pending_offer(self, offer_id: int, new_status: str) -> Optional[Offer]:
        if new_status not in {"accepted", "declined"}:
            raise ValueError("Недопустимый статус оффера")

        cursor = self.connection.execute(
            """
            UPDATE offers
            SET status = ?
            WHERE id = ? AND status = 'pending'
              AND expires_at > ?
            """,
            (new_status, offer_id, datetime.now(timezone.utc).isoformat()),
        )
        self.connection.commit()

        if cursor.rowcount == 0:
            return None
        return self.get_offer(offer_id)

    def expire_old_offers(self) -> int:
        cursor = self.connection.execute(
            """
            UPDATE offers
            SET status = 'expired'
            WHERE status = 'pending' AND expires_at <= ?
            """,
            (datetime.now(timezone.utc).isoformat(),),
        )
        self.connection.commit()
        return cursor.rowcount

    def close(self) -> None:
        self.connection.close()
