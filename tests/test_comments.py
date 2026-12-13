import pytest

from app.core.comments import add_comment, delete_comment, list_comments
from app.core.db import init_db, make_engine, make_session_factory
from app.core.models import User
from app.core.services import (remove_friend, respond_to_request,
                               send_friend_request, share_module)
from app.modules.todo.service import (add_day_comment, add_task, add_task_comment,
                                      list_day_comments, list_task_comments)

@pytest.fixture
def s():
    engine = make_engine("sqlite:///:memory:")
    init_db(engine)
    session = make_session_factory(engine)()
    yield session
    session.close()


def add_user(s, name):
    u = User(username=name, password_hash="x")
    s.add(u)
    s.commit()
    return u.id


@pytest.fixture
def anna(s):
    return add_user(s, "anna")


@pytest.fixture
def piotr(s):
    return add_user(s, "piotr")


@pytest.fixture
def ola(s):
    return add_user(s, "ola")


def make_friends(s, a, b):
    f = send_friend_request(s, a, b)
    respond_to_request(s, b, f.id, True)


def friend_with_share(s, owner, friend, permission):
    make_friends(s, owner, friend)
    share_module(s, owner, "todo", "user", friend, permission)


#--- dodawanie ----------------------------------------------------------

def test_owner_can_comment_on_own_plan(s, anna):
    c = add_comment(s, anna, anna, "todo", "Notatka", date="2026-11-27")
    assert c.id is not None and c.text == "Notatka"


def test_friend_with_comment_share_can_comment(s, anna, piotr):
    friend_with_share(s, anna, piotr, "comment")
    c = add_comment(s, piotr, anna, "todo", "  Super plan  ", date="2026-11-27")
    assert c.author_id == piotr and c.owner_id == anna
    assert c.text == "Super plan"          # białe znaki obcięte


def test_view_only_cannot_comment(s, anna, piotr):
    friend_with_share(s, anna, piotr, "view")
    with pytest.raises(PermissionError):
        add_comment(s, piotr, anna, "todo", "Uwaga")


def test_stranger_cannot_comment(s, anna, piotr):
    with pytest.raises(PermissionError):
        add_comment(s, piotr, anna, "todo", "Uwaga")


def test_empty_text_rejected(s, anna):
    with pytest.raises(ValueError):
        add_comment(s, anna, anna, "todo", "   ")


def test_too_long_text_rejected(s, anna):
    with pytest.raises(ValueError):
        add_comment(s, anna, anna, "todo", "x" * 2001)


def test_target_type_and_id_must_go_together(s, anna):
    with pytest.raises(ValueError):
        add_comment(s, anna, anna, "todo", "Uwaga", target_type="task")


def test_unknown_module_rejected(s, anna):
    with pytest.raises(ValueError):
        add_comment(s, anna, anna, "nieznany", "Uwaga")


# --- listowanie ---------------------------------------------------------

def test_list_requires_view_access(s, anna, piotr):
    add_comment(s, anna, anna, "todo", "Prywatne")
    with pytest.raises(PermissionError):
        list_comments(s, piotr, anna, "todo")


def test_list_separates_day_and_task_comments(s, anna):
    add_comment(s, anna, anna, "todo", "Do dnia", date="2026-11-27")
    add_comment(s, anna, anna, "todo", "Do zadania", target_type="task",
                target_id=1, date="2026-11-27")
    day = list_comments(s, anna, anna, "todo", date="2026-11-27")
    task = list_comments(s, anna, anna, "todo", target_type="task", target_id=1)
    assert [c.text for c in day] == ["Do dnia"]
    assert [c.text for c in task] == ["Do zadania"]


def test_list_filters_by_date(s, anna):
    add_comment(s, anna, anna, "todo", "Wczoraj", date="2026-11-26")
    add_comment(s, anna, anna, "todo", "Dziś", date="2026-11-27")
    assert [c.text for c in list_comments(s, anna, anna, "todo", date="2026-11-27")] == ["Dziś"]


# --- usuwanie i utrata dostępu ------------------------------------------

def test_author_can_delete_own_comment(s, anna, piotr):
    friend_with_share(s, anna, piotr, "comment")
    c = add_comment(s, piotr, anna, "todo", "Uwaga")
    delete_comment(s, piotr, c.id)
    assert list_comments(s, anna, anna, "todo") == []


def test_owner_can_delete_comment_on_own_plan(s, anna, piotr):
    friend_with_share(s, anna, piotr, "comment")
    c = add_comment(s, piotr, anna, "todo", "Uwaga")
    delete_comment(s, anna, c.id)
    assert list_comments(s, anna, anna, "todo") == []


def test_other_friend_cannot_delete_comment(s, anna, piotr, ola):
    friend_with_share(s, anna, piotr, "comment")
    friend_with_share(s, anna, ola, "comment")
    c = add_comment(s, piotr, anna, "todo", "Uwaga")
    with pytest.raises(PermissionError):
        delete_comment(s, ola, c.id)


def test_removed_friend_loses_access_to_comments(s, anna, piotr):
    friend_with_share(s, anna, piotr, "comment")
    add_comment(s, piotr, anna, "todo", "Uwaga")
    remove_friend(s, anna, piotr)
    with pytest.raises(PermissionError):
        list_comments(s, piotr, anna, "todo")


# --- wrappery modułu todo -----------------------------------------------

def test_add_task_comment_uses_task_owner_and_date(s, anna, piotr):
    friend_with_share(s, anna, piotr, "comment")
    task = add_task(s, anna, "2026-11-27", "Zakupy")
    c = add_task_comment(s, piotr, task.id, "Kup też mleko")
    assert (c.owner_id, c.date, c.target_type, c.target_id) == (anna, "2026-11-27", "task", task.id)
    assert [x.text for x in list_task_comments(s, anna, task.id)] == ["Kup też mleko"]


def test_add_task_comment_unknown_task(s, anna):
    with pytest.raises(ValueError):
        add_task_comment(s, anna, 999, "Uwaga")


def test_day_comments_roundtrip(s, anna, piotr):
    friend_with_share(s, anna, piotr, "comment")
    task = add_task(s, anna, "2026-11-27", "Zakupy")
    add_day_comment(s, piotr, anna, "2026-11-27", "Dobry dzień")
    add_task_comment(s, piotr, task.id, "Do zadania")
    texts = [c.text for c in list_day_comments(s, piotr, anna, "2026-11-27")]
    assert texts == ["Dobry dzień"]        # komentarz do zadania nie miesza się z dniem


def test_list_task_comments_denied_for_stranger(s, anna, piotr):
    task = add_task(s, anna, "2026-11-27", "Zakupy")
    with pytest.raises(PermissionError):
        list_task_comments(s, piotr, task.id)