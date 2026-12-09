from app.core.models import Base
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import ForeignKey, String


class Task(Base):
        __tablename__ = "tasks"
        id:Mapped[int] = mapped_column(primary_key=True)
        user_id:Mapped[int] = mapped_column(ForeignKey("users.id"))
        date:Mapped[str] = mapped_column(String(10)) #2026-01-21
        title:Mapped[str] = mapped_column(String(200))
        done:Mapped[bool] = mapped_column(default=False)
        time_from:Mapped[str | None] = mapped_column(String(5)) # 8:00
        time_to:Mapped[str | None] = mapped_column(String(5)) # 9:30
        description:Mapped[str | None] = mapped_column(String(2000))