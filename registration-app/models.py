"""Database models (SQLAlchemy 2).

One table, `registrations`. It stores no passwords and no sensitive personal
information. Name, email and code columns use Unicode so that names such as
"Zoë" map to NVARCHAR on Azure SQL (plain String maps to VARCHAR there); SQLite
stores all text as Unicode either way. Keep database/*.sql in step with this model.
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime, Integer, String, Unicode
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SUBMISSION_KEY_LENGTH = 64


class Base(DeclarativeBase):
    pass


class Registration(Base):
    __tablename__ = "registrations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference: Mapped[str] = mapped_column(Unicode(20), unique=True, nullable=False)
    # SHA-256 (hex) of the form's one-time submission token. The UNIQUE constraint
    # lets the database itself refuse a second record for the same form, also when
    # copies of it arrive at the same moment. ASCII only, so VARCHAR is enough.
    submission_key: Mapped[str] = mapped_column(
        String(SUBMISSION_KEY_LENGTH), unique=True, nullable=False
    )
    first_name: Mapped[str] = mapped_column(Unicode(100), nullable=False)
    last_name: Mapped[str] = mapped_column(Unicode(100), nullable=False)
    email: Mapped[str] = mapped_column(Unicode(254), nullable=False)
    campus: Mapped[str] = mapped_column(Unicode(50), nullable=False)
    school: Mapped[str] = mapped_column(Unicode(50), nullable=False)
    program: Mapped[str] = mapped_column(Unicode(100), nullable=False)
    # Stored in UTC. SQLite keeps no time zone, so values read back are naive UTC;
    # Azure SQL stores DATETIMEOFFSET with a +00:00 offset.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
