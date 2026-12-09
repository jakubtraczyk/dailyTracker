from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from .models import Base

def make_engine(url: str = "sqlite:///planner.db"):
    return create_engine(url)

def init_db(engine) -> None:
    from app.modules.todo import models as _todo_models
    Base.metadata.create_all(engine)

def make_session_factory(engine):
    return sessionmaker(bind=engine)
