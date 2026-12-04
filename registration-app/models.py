"""Database models (SQLAlchemy 2.0).

One table, `registrations`. It stores no passwords and no sensitive personal
information. Text columns use Unicode so that names such as "Zoë" map to
NVARCHAR on Azure SQL (plain String maps to VARCHAR there); SQLite stores all
text as Unicode either way. Keep database/*.sql in step with this model.
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime, Integer, Unicode
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Registration(Base):
    __tablename__ = "registrations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference: Mapped[str] = mapped_column(Unicode(20), unique=True, nullable=False)
    first_name: Mapped[str] = mapped_column(Unicode(100), nullable=False)
    last_name: Mapped[str] = mapped_column(Unicode(100), nullable=False)
    email: Mapped[str] = mapped_column(Unicode(254), nullable=False)
    campus: Mapped[str] = mapped_column(Unicode(50), nullable=False)
    school: Mapped[str] = mapped_column(Unicode(50), nullable=False)
    program: Mapped[str] = mapped_column(Unicode(100), nullable=False)
    # Stored in UTC. SQLite keeps no time zone, so values read back are naive UTC;
    # Azure SQL stores DATETIMEOFFSET.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
