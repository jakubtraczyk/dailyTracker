from datetime import datetime, UTC
from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"
    id:Mapped[int] = mapped_column(primary_key=True)
    username:Mapped[str] = mapped_column(String(50), unique=True)
    password_hash:Mapped[str] = mapped_column(String(255))

class Friendship(Base):
    __tablename__ = "friendships"
    __table_args__ = (UniqueConstraint("requester_id", "addressee_id"),)
    id:Mapped[int] = mapped_column(primary_key=True)
    requester_id:Mapped[int] = mapped_column(ForeignKey("users.id"))
    addressee_id:Mapped[int] = mapped_column(ForeignKey("users.id"))
    status:Mapped[str] = mapped_column(String(10), default="pending")

class Group(Base):
    __tablename__ = "groups"
    id:Mapped[int] = mapped_column(primary_key=True)
    owner_id:Mapped[int] = mapped_column(ForeignKey("users.id"))
    name:Mapped[str] = mapped_column(String(50))

class GroupMember(Base):
    __tablename__ = "groupMembers"
    group_id:Mapped[int] = mapped_column(ForeignKey("groups.id"), primary_key=True)
    user_id:Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)

class Share(Base):
    __tablename__ = "shares"
    id:Mapped[int] = mapped_column(primary_key=True)
    owner_id:Mapped[int] = mapped_column(ForeignKey("users.id"))
    module:Mapped[str] = mapped_column(String(30))
    grantee_type:Mapped[str] = mapped_column(String(10)) #user/group
    grantee_id:Mapped[int] 
    permission:Mapped[str] = mapped_column(String(10))

class Comment(Base):
    __tablename__ = "comments"
    id:Mapped[int] = mapped_column(primary_key=True)
    author_id:Mapped[int] = mapped_column(ForeignKey("users.id")) # owner could be an autor
    owner_id:Mapped[int] = mapped_column(ForeignKey("users.id"))
    module:Mapped[str] = mapped_column(String(30))  # that module is commented
    target_type:Mapped[str | None] = mapped_column(String(30)) # ex. task
    target_id:Mapped[int | None]
    date:Mapped[str | None] = mapped_column(String(10)) #which day the comment is assigned to ex.2022-02-01
    text:Mapped[str] = mapped_column(String(2000))
    created_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(UTC))

        