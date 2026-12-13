from sqlalchemy import select
from sqlalchemy.orm import Session
from .services import APP_MODULES
from .permissions import can_access
from .models import Comment

MAX_LEN = 2000

def add_comment(s:Session, author_id:int, owner_id:int, module:str, text:str, *,
                target_type:str | None = None, target_id:int | None = None, 
                date:str | None=None) -> Comment:
    if module not in APP_MODULES:
        raise ValueError("Nieznany moduł")
    if not can_access(s, author_id, owner_id, module, "comment"):
        raise PermissionError("Brak prawa komentowania")
    text = text.strip()

    if not text:
        raise ValueError("Komentarz nie może być pusty")
    if len(text) > MAX_LEN:
        raise ValueError(f"Komentarz może miec maksymalnie {MAX_LEN} znaków")
    if (target_type is None) != (target_id is None):
        raise ValueError("Podaj typ i id albo żadnego elementu")

    comment = Comment(author_id=author_id, owner_id=owner_id, module=module, 
                      text=text, target_type=target_type, target_id=target_id, date=date)

    s.add(comment)
    s.commit()
    return comment

def delete_comment(s:Session, user_id:int, comment_id:int) -> None:
    comment = s.get(Comment, comment_id)
    if comment is None:
        raise ValueError("Nie ma takiego komentarza")
    if user_id not in (comment.owner_id, comment.author_id):
        raise PermissionError("Nie masz uprawnień do usunięcia komentarza")
    s.delete(comment)
    s.commit()

def list_comments(s:Session, viewer_id:int, owner_id:int, module:str, *,
                target_type:str | None = None, target_id:int | None = None, 
                date:str | None=None) -> list[Comment]:

    if not can_access(s, viewer_id, owner_id, module, "view"):
        raise PermissionError("Brak dostępu")
    comments = select(Comment).where(Comment.owner_id == owner_id, Comment.module == module)
    if target_type is None:
        comments = comments.where(Comment.target_type.is_(None))
    else:
        comments = comments.where(Comment.target_type == target_type, Comment.target_id == target_id)
    if date is not None:
        comments = comments.where(Comment.date == date)

    return list(s.scalars(comments.order_by(Comment.id)))