import pytest
from app.core.db import init_db, make_engine, make_session_factory
from app.core.models import Friendship, Share, User
from app.modules.todo.service import (PermissionDenied, add_task, set_done, list_tasks)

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


def test_add_task_with_title_only(s, anna):
    t = add_task(s, anna, "2026-12-09", "TestTask01")
    assert t.id is not None and t.done is False
    assert t.time_from is None and t.description is None

def test_add_task_with_time_and_description(s, anna):
    t = add_task(s, anna, "2026-11-27", "TeskTask01", "18:00", "19:00", "TestDescription")
    assert (t.time_from, t.time_to, t.description) == ("18:00", "19:00", "TestDescription")

def test_empty_title_rejected(s, anna):
    with pytest.raises(ValueError):
        add_task(s, anna, "2026-11-27", "   ")

def test_only_one_time_rejected(s, anna):
    with pytest.raises(ValueError):
        add_task(s, anna, "2026-11-27", "X", time_from="10:00")

def test_time_from_must_be_before_time_to(s, anna):
    with pytest.raises(ValueError):
        add_task(s, anna, "2026-11-27", "X", "11:00", "10:00")

def test_owner_can_toggle_done(s, anna):
    t = add_task(s, anna, "2026-11-27", "TestTask01")
    assert set_done(s, anna, t.id, True).done is True
    assert set_done(s, anna, t.id, False).done is False

def test_other_user_cannot_toggle_done(s, anna, piotr):
    s.add(Friendship(requester_id=anna, addressee_id=piotr, status="accepted"))
    s.add(Share(owner_id=anna, module="todo", grantee_type="user",
                grantee_id=piotr, permission="comment"))
    s.commit()
    t = add_task(s, anna, "2026-11-27", "TestTask01")
    with pytest.raises(PermissionDenied):
        set_done(s, piotr, t.id, True)

def test_list_tasks_filters_by_date(s, anna):
    add_task(s, anna, "2026-11-27", "TestTitle01")
    add_task(s, anna, "2026-11-28", "TestTitle02")
    titles = [t.title for t in list_tasks(s, anna, anna, "2026-11-27")]
    assert titles == ["TestTitle01"]


def test_list_tasks_sorted_by_time_untimed_last(s, anna):
    add_task(s, anna, "2026-11-27", "TestTitle01")
    add_task(s, anna, "2026-11-27", "TestTitle02", "20:00", "21:00")
    add_task(s, anna, "2026-11-27", "TestTitle03", "08:00", "09:00")
    titles = [t.title for t in list_tasks(s, anna, anna, "2026-11-27")]
    assert titles == ["TestTitle03", "TestTitle02", "TestTitle01"]

def test_stranger_cannot_list_tasks(s, anna, piotr):
    add_task(s, anna, "2026-11-27", "TestTask01")
    with pytest.raises(PermissionDenied):
        list_tasks(s, piotr, anna, "2026-11-27")

def test_friend_with_share_can_list_tasks(s, anna, piotr):
    s.add(Friendship(requester_id=anna, addressee_id=piotr, status="accepted"))
    s.add(Share(owner_id=anna, module="todo", grantee_type="user",
                grantee_id=piotr, permission="view"))
    s.commit()
    add_task(s, anna, "2026-11-27", "TestTask01")
    assert len(list_tasks(s, piotr, anna, "2026-11-27")) == 1