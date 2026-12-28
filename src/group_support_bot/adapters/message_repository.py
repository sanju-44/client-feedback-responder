"""Groups, members and messages in Postgres."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from group_support_bot.adapters.db.models import (
    GroupMemberRow,
    GroupRow,
    MessageRow,
    TenantRow,
)
from group_support_bot.shared.contracts import (
    Group,
    GroupMember,
    IncomingMessage,
    MessageLabel,
    MessageOutcome,
    MessageStatus,
    StoredMessage,
)
from group_support_bot.shared.errors import ReasonCode, RetryableError

_MESSAGE_ID_PREFIX = "msg_"
_BOT_SENDER_ID = "bot"
_BOT_SENDER_NAME = "Support bot"


class MessageRepository:
    """The Postgres MessageStore. Every query is limited to one tenant, except the two that find
    out which tenant it is: `find_group` and `next_waiting_message`.
    """

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def save_group(self, group: Group, tenant_name: str) -> None:
        """Creates or updates a group. Its member list becomes exactly the one given."""
        async with self._transaction() as session:
            await session.merge(TenantRow(tenant_id=group.tenant_id, name=tenant_name))
            await session.flush()
            await session.merge(
                GroupRow(group_id=group.group_id, tenant_id=group.tenant_id, name=group.name)
            )
            await session.flush()
            await session.execute(
                delete(GroupMemberRow).where(
                    GroupMemberRow.tenant_id == group.tenant_id,
                    GroupMemberRow.group_id == group.group_id,
                )
            )
            session.add_all(
                GroupMemberRow(
                    group_id=group.group_id, tenant_id=group.tenant_id, **member.model_dump()
                )
                for member in group.members
            )

    async def find_group(self, group_id: str) -> Group | None:
        async with self._transaction() as session:
            group = await session.get(GroupRow, group_id)
            if group is None:
                return None
            members = await session.scalars(
                select(GroupMemberRow)
                .where(
                    GroupMemberRow.tenant_id == group.tenant_id,
                    GroupMemberRow.group_id == group_id,
                )
                .order_by(GroupMemberRow.name)
            )
            return Group(
                group_id=group.group_id,
                tenant_id=group.tenant_id,
                name=group.name,
                members=tuple(
                    GroupMember(
                        member_id=member.member_id, name=member.name, gets_reply=member.gets_reply
                    )
                    for member in members
                ),
            )

    async def save_message(
        self, group: Group, message: IncomingMessage, gets_reply: bool
    ) -> StoredMessage:
        """Saves a message once. A repeat returns the message saved the first time."""
        async with self._transaction() as session:
            await session.execute(
                insert(MessageRow)
                .values(
                    message_id=_new_message_id(),
                    tenant_id=group.tenant_id,
                    group_id=group.group_id,
                    is_from_bot=False,
                    gets_reply=gets_reply,
                    status=MessageStatus.WAITING,
                    **message.model_dump(),
                )
                .on_conflict_do_nothing(index_elements=["group_id", "channel_message_id"])
            )
            saved = await session.scalars(
                select(MessageRow).where(
                    MessageRow.tenant_id == group.tenant_id,
                    MessageRow.group_id == group.group_id,
                    MessageRow.channel_message_id == message.channel_message_id,
                )
            )
            return _to_contract(saved.one())

    async def list_messages(self, group: Group, limit: int) -> list[StoredMessage]:
        async with self._transaction() as session:
            newest_first = await session.scalars(
                select(MessageRow)
                .where(
                    MessageRow.tenant_id == group.tenant_id, MessageRow.group_id == group.group_id
                )
                .order_by(MessageRow.created_at.desc())
                .limit(limit)
            )
            return [_to_contract(row) for row in reversed(newest_first.all())]

    async def next_waiting_message(self) -> StoredMessage | None:
        async with self._transaction() as session:
            row = await session.scalar(
                select(MessageRow)
                .where(MessageRow.status == MessageStatus.WAITING)
                .order_by(MessageRow.created_at)
                .limit(1)
            )
            return None if row is None else _to_contract(row)

    async def count_failed_attempt(self, message: StoredMessage) -> int:
        async with self._transaction() as session:
            attempts = await session.scalars(
                update(MessageRow)
                .where(
                    MessageRow.tenant_id == message.tenant_id,
                    MessageRow.message_id == message.message_id,
                )
                .values(failed_attempts=MessageRow.failed_attempts + 1)
                .returning(MessageRow.failed_attempts)
            )
            return attempts.one()

    async def save_outcome(self, message: StoredMessage, outcome: MessageOutcome) -> None:
        """Finishes a message and posts its reply in one transaction, so neither exists alone.

        Only a waiting message is finished, so it can never get two replies.
        """
        async with self._transaction() as session:
            finished = await session.scalar(
                update(MessageRow)
                .where(
                    MessageRow.tenant_id == message.tenant_id,
                    MessageRow.message_id == message.message_id,
                    MessageRow.status == MessageStatus.WAITING,
                )
                .values(
                    status=MessageStatus.DONE,
                    label=outcome.label,
                    needs_person=outcome.needs_person,
                )
                .returning(MessageRow.message_id)
            )
            if finished is not None and outcome.reply_text is not None:
                session.add(_reply_row(message, outcome.reply_text))

    @asynccontextmanager
    async def _transaction(self) -> AsyncIterator[AsyncSession]:
        try:
            async with (
                AsyncSession(self._engine, expire_on_commit=False) as session,
                session.begin(),
            ):
                yield session
        except (OperationalError, InterfaceError, PoolTimeoutError, OSError) as error:
            raise RetryableError(ReasonCode.DEPENDENCY_UNAVAILABLE, type(error).__name__) from error


def _new_message_id() -> str:
    return f"{_MESSAGE_ID_PREFIX}{uuid.uuid4().hex}"


def _reply_row(message: StoredMessage, reply_text: str) -> MessageRow:
    message_id = _new_message_id()
    return MessageRow(
        message_id=message_id,
        tenant_id=message.tenant_id,
        group_id=message.group_id,
        channel_message_id=message_id,
        sender_id=_BOT_SENDER_ID,
        sender_name=_BOT_SENDER_NAME,
        text=reply_text,
        sent_at=datetime.now(UTC),
        is_from_bot=True,
        gets_reply=False,
        status=MessageStatus.DONE,
        reply_to_message_id=message.message_id,
    )


def _to_contract(row: MessageRow) -> StoredMessage:
    return StoredMessage(
        message_id=row.message_id,
        tenant_id=row.tenant_id,
        group_id=row.group_id,
        sender_id=row.sender_id,
        sender_name=row.sender_name,
        text=row.text,
        sent_at=row.sent_at,
        is_from_bot=row.is_from_bot,
        gets_reply=row.gets_reply,
        status=MessageStatus(row.status),
        label=None if row.label is None else MessageLabel(row.label),
        needs_person=row.needs_person,
        reply_to_message_id=row.reply_to_message_id,
    )
