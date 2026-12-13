import pytest
from app.core.db import init_db, make_engine, make_session_factory
from app.core.models import Friendship, GroupMember, Group, Share, User
from app.core.permissions import can_access
from app.core.services import (add_to_group, block_user, create_group, delete_group,
                               list_friends, list_incoming_requests, list_shares,
                               remove_friend, remove_from_group, respond_to_request,
                               revoke_share, send_friend_request, share_module,
                               unblock_user)

@pytest.fixture
def s():
    engine = make_engine("sqlite:///:memory:")
    init_db(engine)
    session = make_session_factory(engine)()
    yield session
    session.close()

def add_user(s,name):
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

def test_send_request_creates_pending(s, anna, piotr):
    f = send_friend_request(s, anna, piotr)
    assert f.status == "pending"
    assert [r.id for r in list_incoming_requests(s, piotr)] == [f.id]
    assert list_incoming_requests(s, anna) == []

def test_cannot_invite_unknown_user(s, anna):
    with pytest.raises(ValueError):
        send_friend_request(s, anna, 999)

def test_duplicate_request_rejected(s, anna, piotr):
    send_friend_request(s, anna, piotr)
    with pytest.raises(ValueError):
        send_friend_request(s, anna, piotr)

def test_reverse_request_auto_accepts(s, anna, piotr):
    send_friend_request(s, anna, piotr)
    f = send_friend_request(s, piotr, anna)
    assert f.status == "accepted"
    assert s.query(Friendship).count() == 1

def test_accept_makes_friends_both_ways(s, anna, piotr):
    make_friends(s, anna, piotr)
    assert [u.username for u in list_friends(s, anna)] == ["piotr"]
    assert [u.username for u in list_friends(s, piotr)] == ["anna"]

def test_reject_deletes_and_allows_new_request(s, anna, piotr):
    f = send_friend_request(s, anna, piotr)
    assert respond_to_request(s, piotr, f.id, False) is None
    assert list_friends(s, anna) == []
    send_friend_request(s, anna, piotr)  # nie rzuca wyjątku

def test_cannot_invite_existing_friend(s, anna, piotr):
    make_friends(s, anna, piotr)
    with pytest.raises(ValueError):
        send_friend_request(s, anna, piotr)


# --- usuwanie znajomych i blokada ---------------------------------------

def test_remove_friend_cuts_access_and_cleans_up(s, anna, piotr):
    make_friends(s, anna, piotr)
    gid = create_group(s, anna, "Zespół").id
    add_to_group(s, anna, gid, piotr)
    share_module(s, anna, "todo", "user", piotr, "view")
    assert can_access(s, piotr, anna, "todo", "view")

    remove_friend(s, anna, piotr)

    assert not can_access(s, piotr, anna, "todo", "view")
    assert s.query(Share).count() == 0
    assert s.query(GroupMember).count() == 0
    make_friends(s, anna, piotr)  # ponowna znajomość nie przywraca dostępu
    assert not can_access(s, piotr, anna, "todo", "view")


def test_remove_friend_requires_friendship(s, anna, piotr):
    with pytest.raises(ValueError):
        remove_friend(s, anna, piotr)


def test_block_removes_access_and_prevents_requests(s, anna, piotr):
    make_friends(s, anna, piotr)
    share_module(s, anna, "todo", "user", piotr, "comment")
    block_user(s, anna, piotr)

    assert not can_access(s, piotr, anna, "todo", "view")
    assert list_friends(s, anna) == []
    with pytest.raises(ValueError):
        send_friend_request(s, piotr, anna)   # zablokowany nie może zapraszać
    with pytest.raises(ValueError):
        send_friend_request(s, anna, piotr)   # blokujący najpierw odblokowuje


def test_block_stranger_and_unblock(s, anna, piotr):
    block_user(s, anna, piotr)
    unblock_user(s, anna, piotr)
    send_friend_request(s, piotr, anna)       # teraz już można


def test_only_blocker_can_unblock(s, anna, piotr):
    block_user(s, anna, piotr)
    with pytest.raises(ValueError):
        unblock_user(s, piotr, anna)


# --- grupy --------------------------------------------------------------

def test_create_group_rejects_empty_name(s, anna):
    with pytest.raises(ValueError):
        create_group(s, anna, "   ")


def test_add_to_group_requires_friend(s, anna, piotr):
    gid = create_group(s, anna, "Rodzina").id
    with pytest.raises(ValueError):
        add_to_group(s, anna, gid, piotr)


def test_add_to_group_is_idempotent(s, anna, piotr):
    make_friends(s, anna, piotr)
    gid = create_group(s, anna, "Rodzina").id
    add_to_group(s, anna, gid, piotr)
    add_to_group(s, anna, gid, piotr)
    assert s.query(GroupMember).count() == 1


def test_only_owner_manages_group(s, anna, piotr, ola):
    make_friends(s, anna, piotr)
    make_friends(s, piotr, ola)
    gid = create_group(s, anna, "Rodzina").id
    with pytest.raises(PermissionError):
        add_to_group(s, piotr, gid, ola)


def test_remove_from_group_removes_access(s, anna, piotr):
    make_friends(s, anna, piotr)
    gid = create_group(s, anna, "Zespół").id
    add_to_group(s, anna, gid, piotr)
    share_module(s, anna, "todo", "group", gid, "view")
    assert can_access(s, piotr, anna, "todo", "view")
    remove_from_group(s, anna, gid, piotr)
    assert not can_access(s, piotr, anna, "todo", "view")


def test_delete_group_removes_its_shares(s, anna, piotr):
    make_friends(s, anna, piotr)
    gid = create_group(s, anna, "Zespół").id
    add_to_group(s, anna, gid, piotr)
    share_module(s, anna, "todo", "group", gid, "view")
    delete_group(s, anna, gid)
    assert s.query(Group).count() == 0
    assert s.query(Share).count() == 0
    assert not can_access(s, piotr, anna, "todo", "view")


# --- udostępnianie ------------------------------------------------------

def test_share_with_friend_grants_access(s, anna, piotr):
    make_friends(s, anna, piotr)
    share_module(s, anna, "todo", "user", piotr, "view")
    assert can_access(s, piotr, anna, "todo", "view")
    assert not can_access(s, piotr, anna, "todo", "comment")


def test_share_with_non_friend_rejected(s, anna, piotr):
    with pytest.raises(ValueError):
        share_module(s, anna, "todo", "user", piotr, "view")


def test_share_validates_module_permission_and_type(s, anna, piotr):
    make_friends(s, anna, piotr)
    with pytest.raises(ValueError):
        share_module(s, anna, "nieznany", "user", piotr, "view")
    with pytest.raises(ValueError):
        share_module(s, anna, "todo", "user", piotr, "edit")
    with pytest.raises(ValueError):
        share_module(s, anna, "todo", "team", piotr, "view")


def test_share_again_updates_permission(s, anna, piotr):
    make_friends(s, anna, piotr)
    share_module(s, anna, "todo", "user", piotr, "view")
    share_module(s, anna, "todo", "user", piotr, "comment")
    assert len(list_shares(s, anna)) == 1
    assert can_access(s, piotr, anna, "todo", "comment")


def test_cannot_share_with_someone_elses_group(s, anna, piotr, ola):
    make_friends(s, anna, piotr)
    make_friends(s, ola, piotr)
    gid = create_group(s, ola, "Moja").id
    with pytest.raises(PermissionError):
        share_module(s, anna, "todo", "group", gid, "view")


def test_revoke_share_removes_access(s, anna, piotr):
    make_friends(s, anna, piotr)
    share_module(s, anna, "todo", "user", piotr, "view")
    revoke_share(s, anna, "todo", "user", piotr)
    assert not can_access(s, piotr, anna, "todo", "view")
    with pytest.raises(ValueError):
        revoke_share(s, anna, "todo", "user", piotr)