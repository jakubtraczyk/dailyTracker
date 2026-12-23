from sqlalchemy import Select
from sqlalchemy.orm import Session

from app.core.permissions import can_access
from .models import Task
from app.core.comments import add_comment, list_comments

from datetime import datetime

MODULE = "todo"

class PermissionDenied(PermissionError):
    pass

def _check_date(value:str) -> None:
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise ValueError("Data musi mieć format RRRR-MM-DD")

def _check_time(value:str | None) -> None:
    if value is None:
        return
    try:
        if len(value) != 5:
            raise ValueError
        datetime.strptime(value, "%H:%M")
    except ValueError:
        raise ValueError("Godzina musi mieć format GG:MM, np. 08:30")

def _get_task(s:Session, task_id:int) -> Task:
    task = s.get(Task, task_id)
    if task is None:
        raise ValueError("Nie ma takiego zadania")
    return task

def add_task(s: Session, user_id:int, date:str, title:str, 
             time_from:str | None = None, time_to:str | None = None,
             description:str | None = None) -> Task:

    title = title.strip()
    if not title:
        raise ValueError("Tytuł nie może być pusty")
    if (time_from is None) != (time_to is None):
        raise ValueError("Podaj obie godziny albo żadnej")
    if time_from and time_to and time_from >= time_to:
        raise ValueError("Godzina początku musi być wcześniejsza niż końca")

    _check_date(date)
    _check_time(time_from)
    _check_time(time_to)

    task = Task(user_id=user_id, date = date, title=title,
                time_from=time_from, time_to=time_to, description=description)

    s.add(task)
    s.commit()
    
    return task

def set_done(s: Session, user_id:int, task_id:int, done:bool) -> Task:
    task = s.get(Task, task_id)
    if task is None:
        raise ValueError("Nie ma takiego zadania")
    if task.user_id != user_id:
        raise PermissionDenied("Tylko właściciel może zmienić zadania")
    
    task.done = done
    s.commit()

    return task

def list_tasks(s:Session, viewer_id:int, owner_id:int, date:str) -> list[Task]:
    if not can_access(s, viewer_id, owner_id, MODULE, "view"):
        raise PermissionDenied("Brak dostępu do planu tej osoby")

    return list(s.scalars(Select(Task).where(Task.user_id == owner_id,
                                            Task.date == date).order_by(
                                                Task.time_from.is_(None), Task.time_from, Task.id)))

def add_task_comment(s:Session, author_id:int, task_id:int, text:str):
    task = _get_task(s, task_id)
    return add_comment(s, author_id, task.user_id, MODULE, text, target_type="task", target_id=task_id,
                       date=task.date)

def add_day_comment(s:Session, author_id:int, owner_id:int, date:str, text:str):
    return add_comment(s, author_id, owner_id, MODULE, text, date=date)

def list_task_comments(s:Session, viewer_id:int, task_id:int):
    task = _get_task(s, task_id)
    return list_comments(s, viewer_id, task.user_id, MODULE, target_type="task", target_id=task.id)

def list_day_comments(s:Session, viewer_id:int, owner_id:int, date:str):
    return list_comments(s, viewer_id, owner_id, MODULE, date=date)