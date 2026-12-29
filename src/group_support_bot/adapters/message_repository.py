"""Groups, members and messages in Postgres."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import ColumnElement, delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from group_support_bot.adapters.db.models import (
    GroupMemberRow,
    GroupRow,
    MessageImageRow,
    MessageRow,
    TenantRow,
)
from group_support_bot.adapters.db.session import open_transaction
from group_support_bot.shared.contracts import (
    ChannelName,
    DeliveryStatus,
    FailedDelivery,
    Group,
    GroupMember,
    IncomingMessage,
    MessageLabel,
    MessageOutcome,
    MessageStatus,
    OutgoingReply,
    StoredMessage,
)

_MESSAGE_ID_PREFIX = "msg_"
_BOT_SENDER_ID = "bot"
_BOT_SENDER_NAME = "Support bot"


class MessageRepository:
    """The Postgres MessageStore. Every query is limited to one tenant, except those that find out
    which tenant it is (the two `find_` methods) and the worker's, which serve all of them.
    """

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def save_group(self, group: Group, tenant_name: str) -> None:
        """Creates or updates a group. Its member list becomes exactly the one given."""
        async with open_transaction(self._engine) as session:
            await session.merge(TenantRow(tenant_id=group.tenant_id, name=tenant_name))
            await session.flush()
            await session.merge(
                GroupRow(
                    group_id=group.group_id,
                    tenant_id=group.tenant_id,
                    channel=group.channel,
                    channel_group_id=group.channel_group_id,
                    name=group.name,
                )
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
        return await self._find_group(GroupRow.group_id == group_id)

    async def find_channel_group(self, channel: ChannelName, channel_group_id: str) -> Group | None:
        return await self._find_group(
            GroupRow.channel == channel, GroupRow.channel_group_id == channel_group_id
        )

    async def _find_group(self, *conditions: ColumnElement[bool]) -> Group | None:
        async with open_transaction(self._engine) as session:
            group = await session.scalar(select(GroupRow).where(*conditions))
            if group is None:
                return None
            members = await session.scalars(
                select(GroupMemberRow)
                .where(
                    GroupMemberRow.tenant_id == group.tenant_id,
                    GroupMemberRow.group_id == group.group_id,
                )
                .order_by(GroupMemberRow.name)
            )
            return Group(
                group_id=group.group_id,
                tenant_id=group.tenant_id,
                channel=ChannelName(group.channel),
                channel_group_id=group.channel_group_id,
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
        async with open_transaction(self._engine) as session:
            new_message_id = await session.scalar(
                insert(MessageRow)
                .values(
                    message_id=_new_message_id(),
                    tenant_id=group.tenant_id,
                    group_id=group.group_id,
                    is_from_bot=False,
                    gets_reply=gets_reply,
                    status=MessageStatus.WAITING,
                    has_image=message.image is not None,
                    **message.model_dump(exclude={"image"}),
                )
                .on_conflict_do_nothing(index_elements=["group_id", "channel_message_id"])
                .returning(MessageRow.message_id)
            )
            if new_message_id is not None and message.image is not None:
                session.add(
                    MessageImageRow(
                        message_id=new_message_id, tenant_id=group.tenant_id, content=message.image
                    )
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
        async with open_transaction(self._engine) as session:
            newest_first = await session.scalars(
                select(MessageRow)
                .where(
                    MessageRow.tenant_id == group.tenant_id, MessageRow.group_id == group.group_id
                )
                .order_by(MessageRow.created_at.desc())
                .limit(limit)
            )
            return [_to_contract(row) for row in reversed(newest_first.all())]

    async def delete_messages(self, group: Group) -> int:
        is_in_group = (
            MessageRow.tenant_id == group.tenant_id,
            MessageRow.group_id == group.group_id,
        )
        message_ids = select(MessageRow.message_id).where(*is_in_group)
        async with open_transaction(self._engine) as session:
            # Waits for a reply that is being saved right now, so that it is deleted as well.
            await session.execute(message_ids.with_for_update())
            await session.execute(
                delete(MessageImageRow).where(
                    MessageImageRow.tenant_id == group.tenant_id,
                    MessageImageRow.message_id.in_(message_ids),
                )
            )
            deleted_ids = await session.scalars(
                delete(MessageRow).where(*is_in_group).returning(MessageRow.message_id)
            )
            return len(deleted_ids.all())

    async def find_message(
        self, tenant_id: str, group_id: str, message_id: str
    ) -> StoredMessage | None:
        async with open_transaction(self._engine) as session:
            row = await session.scalar(
                select(MessageRow).where(
                    MessageRow.tenant_id == tenant_id,
                    MessageRow.group_id == group_id,
                    MessageRow.message_id == message_id,
                )
            )
            return None if row is None else _to_contract(row)

    async def find_image(self, tenant_id: str, group_id: str, message_id: str) -> bytes | None:
        async with open_transaction(self._engine) as session:
            return await session.scalar(
                select(MessageImageRow.content)
                .join(MessageRow, MessageRow.message_id == MessageImageRow.message_id)
                .where(
                    MessageImageRow.tenant_id == tenant_id,
                    MessageRow.group_id == group_id,
                    MessageImageRow.message_id == message_id,
                )
            )

    async def save_image_description(self, message: StoredMessage, description: str) -> None:
        async with open_transaction(self._engine) as session:
            await session.execute(
                update(MessageRow)
                .where(
                    MessageRow.tenant_id == message.tenant_id,
                    MessageRow.message_id == message.message_id,
                )
                .values(image_description=description)
            )

    async def next_waiting_message(self) -> StoredMessage | None:
        async with open_transaction(self._engine) as session:
            row = await session.scalar(
                select(MessageRow)
                .where(MessageRow.status == MessageStatus.WAITING)
                .order_by(MessageRow.created_at)
                .limit(1)
            )
            return None if row is None else _to_contract(row)

    async def count_failed_attempt(self, message: StoredMessage) -> int:
        async with open_transaction(self._engine) as session:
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
        """Finishes a message, posts its reply and closes the issues it solves. One transaction, so
        none of them happens alone.

        Only a waiting message is finished, so it can never get two replies.
        """
        async with open_transaction(self._engine) as session:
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
                    known_issue_id=outcome.known_issue_id,
                    needs_code_check=outcome.needs_code_check,
                )
                .returning(MessageRow.message_id)
            )
            if finished is None:
                return
            if outcome.reply_text is not None:
                session.add(_reply_row(message, outcome.reply_text, outcome.reply_delivery))
            await session.execute(
                update(MessageRow)
                .where(
                    MessageRow.tenant_id == message.tenant_id,
                    MessageRow.group_id == message.group_id,
                    MessageRow.message_id.in_(outcome.solved_message_ids),
                )
                .values(is_solved=True, needs_person=False, needs_code_check=False)
            )

    async def has_answered_with(
        self, message: StoredMessage, known_issue_id: str, within_days: int
    ) -> bool:
        async with open_transaction(self._engine) as session:
            earlier = await session.scalar(
                select(MessageRow.message_id)
                .where(
                    MessageRow.tenant_id == message.tenant_id,
                    MessageRow.group_id == message.group_id,
                    MessageRow.sender_id == message.sender_id,
                    MessageRow.known_issue_id == known_issue_id,
                    MessageRow.created_at > datetime.now(UTC) - timedelta(days=within_days),
                )
                .limit(1)
            )
            return earlier is not None

    async def next_code_check(self) -> StoredMessage | None:
        async with open_transaction(self._engine) as session:
            row = await session.scalar(
                select(MessageRow)
                .where(MessageRow.needs_code_check)
                .order_by(MessageRow.created_at)
                .limit(1)
            )
            return None if row is None else _to_contract(row)

    async def save_code_finding(self, message: StoredMessage, finding: str | None) -> None:
        async with open_transaction(self._engine) as session:
            await session.execute(
                update(MessageRow)
                .where(
                    MessageRow.tenant_id == message.tenant_id,
                    MessageRow.message_id == message.message_id,
                )
                .values(needs_code_check=False, code_finding=finding)
            )

    async def claim_next_reply(self) -> OutgoingReply | None:
        async with open_transaction(self._engine) as session:
            reply = await session.scalar(
                select(MessageRow)
                .where(MessageRow.delivery_status == DeliveryStatus.WAITING)
                .order_by(MessageRow.created_at)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            if reply is None:
                return None
            reply.delivery_status = DeliveryStatus.SENDING
            answered = await session.get_one(MessageRow, reply.reply_to_message_id)
            group = await session.get_one(GroupRow, reply.group_id)
            return OutgoingReply(
                message_id=reply.message_id,
                tenant_id=reply.tenant_id,
                channel_group_id=group.channel_group_id,
                recipient_id=answered.sender_id,
                quoted_message_id=answered.channel_message_id,
                text=reply.text,
            )

    async def return_reply(self, reply: OutgoingReply) -> int:
        async with open_transaction(self._engine) as session:
            attempts = await session.scalars(
                update(MessageRow)
                .where(*_is_reply(reply))
                .values(
                    delivery_status=DeliveryStatus.WAITING,
                    failed_attempts=MessageRow.failed_attempts + 1,
                )
                .returning(MessageRow.failed_attempts)
            )
            return attempts.one()

    async def mark_reply_sent(self, reply: OutgoingReply, channel_message_id: str) -> None:
        async with open_transaction(self._engine) as session:
            await session.execute(
                update(MessageRow)
                .where(*_is_reply(reply))
                .values(delivery_status=DeliveryStatus.SENT, channel_message_id=channel_message_id)
            )

    async def mark_reply_failed(self, reply: OutgoingReply) -> None:
        async with open_transaction(self._engine) as session:
            await _fail_replies(session, *_is_reply(reply))

    async def fail_interrupted_replies(self) -> int:
        async with open_transaction(self._engine) as session:
            return await _fail_replies(
                session, MessageRow.delivery_status == DeliveryStatus.SENDING
            )

    async def fail_sent_reply(self, channel: ChannelName, failure: FailedDelivery) -> bool:
        group = await self.find_channel_group(channel, failure.channel_group_id)
        if group is None:
            return False
        async with open_transaction(self._engine) as session:
            failed_count = await _fail_replies(
                session,
                MessageRow.tenant_id == group.tenant_id,
                MessageRow.group_id == group.group_id,
                MessageRow.channel_message_id == failure.channel_message_id,
                MessageRow.is_from_bot.is_(True),
            )
        return failed_count > 0


def _is_reply(reply: OutgoingReply) -> tuple[ColumnElement[bool], ColumnElement[bool]]:
    return MessageRow.tenant_id == reply.tenant_id, MessageRow.message_id == reply.message_id


async def _fail_replies(session: AsyncSession, *conditions: ColumnElement[bool]) -> int:
    """Marks replies as failed and flags the messages they answer. Returns how many."""
    answered = await session.scalars(
        update(MessageRow)
        .where(*conditions)
        .values(delivery_status=DeliveryStatus.FAILED)
        .returning(MessageRow.reply_to_message_id)
    )
    answered_ids = answered.all()
    if answered_ids:
        await session.execute(
            update(MessageRow)
            .where(MessageRow.message_id.in_(answered_ids))
            .values(needs_person=True)
        )
    return len(answered_ids)


def _new_message_id() -> str:
    return f"{_MESSAGE_ID_PREFIX}{uuid.uuid4().hex}"


def _reply_row(
    message: StoredMessage, reply_text: str, delivery_status: DeliveryStatus | None
) -> MessageRow:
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
        delivery_status=delivery_status,
    )


def _to_contract(row: MessageRow) -> StoredMessage:
    return StoredMessage(
        message_id=row.message_id,
        tenant_id=row.tenant_id,
        group_id=row.group_id,
        sender_id=row.sender_id,
        sender_name=row.sender_name,
        text=row.text,
        has_image=row.has_image,
        image_description=row.image_description,
        sent_at=row.sent_at,
        is_from_bot=row.is_from_bot,
        gets_reply=row.gets_reply,
        status=MessageStatus(row.status),
        label=None if row.label is None else MessageLabel(row.label),
        needs_person=row.needs_person,
        is_solved=row.is_solved,
        needs_code_check=row.needs_code_check,
        code_finding=row.code_finding,
        reply_to_message_id=row.reply_to_message_id,
        delivery_status=(
            None if row.delivery_status is None else DeliveryStatus(row.delivery_status)
        ),
    )
