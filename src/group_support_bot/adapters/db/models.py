"""SQLAlchemy table models. They never leave the adapters package: repositories return
Pydantic contracts. Tables are added through migrations (see make migration).
"""

from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    ARRAY,
    DateTime,
    ForeignKey,
    Index,
    MetaData,
    String,
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# How many numbers EmbeddingGemma 2 gives for a text.
_EMBEDDING_DIMENSIONS = 768

# The names in docs/coding-standards.md, given by one rule so that nobody has to type them.
_NAMING_CONVENTION = {
    "pk": "pk_%(table_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s",
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=_NAMING_CONVENTION)
    type_annotation_map = {datetime: DateTime(timezone=True)}  # noqa: RUF012


class TenantRow(Base):
    """One client."""

    __tablename__ = "tenants"

    tenant_id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class GroupRow(Base):
    """One group chat, owned by one client."""

    __tablename__ = "groups"
    __table_args__ = (UniqueConstraint("channel", "channel_group_id"),)

    group_id: Mapped[str] = mapped_column(primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.tenant_id"))
    channel: Mapped[str]
    channel_group_id: Mapped[str]
    name: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class GroupMemberRow(Base):
    """A known person in a group, and whether the bot replies to them."""

    __tablename__ = "group_members"

    group_id: Mapped[str] = mapped_column(ForeignKey("groups.group_id"), primary_key=True)
    member_id: Mapped[str] = mapped_column(primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.tenant_id"))
    name: Mapped[str]
    gets_reply: Mapped[bool]


class KnownIssueRow(Base):
    """A known problem of one client, and its solution."""

    __tablename__ = "known_issues"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.tenant_id"), primary_key=True)
    known_issue_id: Mapped[str] = mapped_column(primary_key=True)
    problem: Mapped[str]
    solution: Mapped[str]


class CodeChunkRow(Base):
    """One method of a client's program, or the rest of its file: its words and its meaning. Written
    and read by the MCP server. The code itself is not kept here.
    """

    __tablename__ = "code_chunks"
    __table_args__ = (Index(None, "words", postgresql_using="gin"),)

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.tenant_id"), primary_key=True)
    file_name: Mapped[str] = mapped_column(primary_key=True)
    chunk_number: Mapped[int] = mapped_column(primary_key=True)
    # Of the code and the embedding model, so that only what changed is embedded again.
    content_hash: Mapped[str | None]
    # Of the file's name and the chunk, each word once.
    words: Mapped[list[str]] = mapped_column(ARRAY(String))
    # Of the file's name alone: they count more.
    name_words: Mapped[list[str]] = mapped_column(ARRAY(String))
    embedding: Mapped[list[float] | None] = mapped_column(Vector(_EMBEDDING_DIMENSIONS))


class MessageRow(Base):
    """A message in a group, the bot's replies included."""

    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint("group_id", "channel_message_id"),
        # The bot answers a message once. People may answer it as often as they like.
        Index(None, "reply_to_message_id", unique=True, postgresql_where=text("is_from_bot")),
        Index(None, "tenant_id", "group_id", "created_at"),
        Index(None, "status", "created_at"),
        Index(None, "delivery_status", "created_at"),
        Index(None, "created_at", postgresql_where=text("needs_code_check")),
    )

    message_id: Mapped[str] = mapped_column(primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.tenant_id"))
    group_id: Mapped[str] = mapped_column(ForeignKey("groups.group_id"))
    channel_message_id: Mapped[str]
    sender_id: Mapped[str]
    sender_name: Mapped[str]
    text: Mapped[str]
    has_image: Mapped[bool] = mapped_column(server_default=false())
    image_description: Mapped[str | None]
    sent_at: Mapped[datetime]
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())
    is_from_bot: Mapped[bool]
    gets_reply: Mapped[bool]
    status: Mapped[str]
    label: Mapped[str | None]
    needs_person: Mapped[bool] = mapped_column(server_default=false())
    is_solved: Mapped[bool] = mapped_column(server_default=false())
    failed_attempts: Mapped[int] = mapped_column(server_default="0")
    reply_to_message_id: Mapped[str | None] = mapped_column(ForeignKey("messages.message_id"))
    delivery_status: Mapped[str | None]
    # The known issue whose solution this message got. It may have been removed since.
    known_issue_id: Mapped[str | None]
    needs_code_check: Mapped[bool] = mapped_column(server_default=false())
    # For our team only, never for the group: whether the client's code explains the issue.
    code_finding: Mapped[str | None]


class MessageImageRow(Base):
    """The image of a message. Apart from the message, so that a list of messages stays small."""

    __tablename__ = "message_images"

    message_id: Mapped[str] = mapped_column(ForeignKey("messages.message_id"), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.tenant_id"))
    content: Mapped[bytes]
