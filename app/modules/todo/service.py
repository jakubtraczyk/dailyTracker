from sqlalchemy import Select
from sqlalchemy.orm import Session

from app.core.permissions import can_access
from .models import Task

MODULE = "todo"

class PermissionDenied(Exception):
    pass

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