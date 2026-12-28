"""SQLAlchemy table models. They never leave the adapters package: repositories return
Pydantic contracts. Tables are added through migrations (see make migration).
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
