from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from threading import Lock, RLock, BoundedSemaphore
from uuid import uuid4

from backend.app.agents.session import (
    WarehouseConversation,
)

from backend.app.core.api_config import (
    get_api_settings,
)


class ConversationNotFoundError(Exception):
    pass


class ConversationCapacityError(Exception):
    pass


class InvestigationBusyError(Exception):
    pass


class ConversationBusyError(Exception):
    pass


def utc_now():

    return datetime.now(timezone.utc)


@dataclass
class ConversationRecord:

    conversation_id: str

    title: str

    created_at: datetime

    updated_at: datetime

    session: WarehouseConversation

    lock: Lock


class ConversationManager:

    def __init__(self, settings=None, planner=None):

        self.settings = (
            settings or get_api_settings()
        )

        self.planner = planner

        self._records = {}

        self._lock = RLock()

        self._investigation_slots = (
            BoundedSemaphore(
                self.settings.max_concurrent_investigations
            )
        )

    def _purge_expired(self):

        cutoff = utc_now() - timedelta(
            minutes=self.settings.conversation_ttl_minutes
        )

        expired = [

            identifier

            for identifier, record
            in self._records.items()

            if record.updated_at < cutoff
            and not record.lock.locked()
        ]

        for identifier in expired:

            del self._records[identifier]

    def _summary(self, record):

        return {

            "conversation_id":
                record.conversation_id,

            "title":
                record.title,

            "created_at":
                record.created_at,

            "updated_at":
                record.updated_at,

            "turn_count":
                len(record.session.get_history()),
        }

    def create(self, title="New investigation"):

        with self._lock:

            self._purge_expired()

            if len(self._records) >= (
                self.settings.max_conversations
            ):

                raise ConversationCapacityError(
                    "Maximum conversation capacity reached"
                )

            identifier = str(uuid4())

            now = utc_now()

            record = ConversationRecord(

                conversation_id=identifier,

                title=title,

                created_at=now,

                updated_at=now,

                session=WarehouseConversation(
                    planner=self.planner,
                    conversation_id=identifier,
                ),

                lock=Lock(),
            )

            self._records[identifier] = record

            return self._summary(record)

    def list(self):

        with self._lock:

            self._purge_expired()

            records = sorted(
                self._records.values(),
                key=lambda record: record.updated_at,
                reverse=True,
            )

            return [
                self._summary(record)
                for record in records
            ]

    def get(self, conversation_id):

        identifier = str(conversation_id)

        with self._lock:

            self._purge_expired()

            record = self._records.get(identifier)

            if record is None:

                raise ConversationNotFoundError(
                    "Conversation not found"
                )

            if not record.lock.acquire(
                blocking=False
            ):

                raise ConversationBusyError(
                    "Conversation is currently processing"
                )

            try:

                return {

                    **self._summary(record),

                    "history":
                        record.session.get_history(),
                }

            finally:

                record.lock.release()

    def delete(self, conversation_id):

        identifier = str(conversation_id)

        with self._lock:

            self._purge_expired()

            record = self._records.get(identifier)

            if record is None:

                raise ConversationNotFoundError(
                    "Conversation not found"
                )

            if record.lock.locked():

                raise ConversationBusyError(
                    "Conversation is currently processing"
                )

            record.session.clear()

            del self._records[identifier]

    def ask(self, conversation_id, message):

        identifier = str(conversation_id)

        with self._lock:

            self._purge_expired()

            record = self._records.get(identifier)

            if record is None:

                raise ConversationNotFoundError(
                    "Conversation not found"
                )

            if not record.lock.acquire(
                blocking=False
            ):

                raise ConversationBusyError(
                    "Conversation is currently processing"
                )

            acquired = (
                self._investigation_slots.acquire(
                    blocking=False
                )
            )

            if not acquired:

                record.lock.release()

                raise InvestigationBusyError(
                    "Another investigation is running"
                )

        try:

            response = record.session.ask(message)

            return response

        finally:

            with self._lock:

                record.updated_at = utc_now()

                record.lock.release()

                self._investigation_slots.release()

    def count(self):

        with self._lock:

            self._purge_expired()

            return len(self._records)