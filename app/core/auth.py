import re

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select, func

from .models import User



MIN_PASSWORD = 8
MAX_PASSWORD = 128
USERNAME_RE = re.compile(r"^\w[\w.-]{2,29}$") #3-30 chars:letters/numbers

_hasher = PasswordHasher()
_FAKE_HASH = _hasher.hash("fake-password")

class AuthError(Exception):
    """Login Error"""

def _find_by_username(s:Session, username:str) -> User | None:
    return s.scalar(select(User).where(func.lower(User.username) == username.lower()))

def _validate_password(password:str) -> None:
    if len(password) < MIN_PASSWORD:
        raise ValueError(f"Hasło musi mieć co najmniej {MIN_PASSWORD} znaków")
    if len(password) > MAX_PASSWORD:
        raise ValueError(f"Hasło musi mieć maksymalnie {MAX_PASSWORD} znaków")

def register_user(s:Session, username:str, password:str) -> User:
    username = username.strip()
    if not USERNAME_RE.match(username):
        raise ValueError("Nazwa musi mieć 3-30 znaków: litery, cyfry oraz _ . -")
    _validate_password(password)
    if _find_by_username(s, username) is not None:
        raise ValueError("Ta nazwa użytkownika jest już zajęta")

    user = User(username=username, password_hash=_hasher.hash(password))
    s.add(user)
    try:
        s.commit()
    except IntegrityError:
        s.rollback()
        raise ValueError("Ta nazwa użytkownika jest już zajęta")
    return user

def login(s:Session, username:str, password:str) -> User:
    user = _find_by_username(s, username.strip())
    if user is None:
        try:
            _hasher.verify(_FAKE_HASH, password)
        except (VerificationError, InvalidHashError):
            pass
        raise AuthError("Nieprawidłowa nazwa użytkownika lub hasła")
    try:
        _hasher.verify(user.password_hash, password)
    except (VerificationError, InvalidHashError):
        raise AuthError("Nieprawidłowa nazwa użytkownika lub hasła")

    if _hasher.check_needs_rehash(user.password_hash):
        user.password_hash = _hasher.hash(password)
        s.commit()
    return user

def change_password(s:Session, user_id:int, old_password:str, new_password:str) -> None:
    user = s.get(User, user_id)
    if user is None:
        raise ValueError("Nie ma takiego użytkownika")
    try:
        _hasher.verify(user.password_hash, old_password)
    except (VerificationError, InvalidHashError):
        raise AuthError("Aktualne hasło jest nieprawidłowe")
    _validate_password(new_password)
    user.password_hash = _hasher.hash(new_password)
    s.commit()
