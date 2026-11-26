import pytest

from app.core.db import init_db, make_engine, make_session_factory
from app.core.permissions import can_access
from app.core.models import Friendship, Group, GroupMember, Share, User

@pytest.fixture
def s():
    engine = make_engine("sqlite:///:memory:")
    init_db(engine)
    session = make_session_factory(engine)()

    yield session
    session.close()

def add_user(s, name):
    user = User(username=name, password_hash="x")
    s.add(user)
    s.commit()
    return user.id

def befriend(s, a, b, status="accepted"):
    s.add(Friendship(requester_id = a, addressee_id = b, status = status))
    s.commit()

def share(s, owner, grantee_type, grantee_id, module = "todo", permission = "view"):
    sh = Share(owner_id = owner, module = module, grantee_type = grantee_type,
               grantee_id = grantee_id, permission = permission)
    s.add(sh)
    s.commit()

def make_group(s, owner, members): #lista members
    g = Group(owner_id = owner, name = "Grupa")
    s.add(g)
    s.commit()
    for m in members:
        s.add(GroupMember(group_id = g.id, user_id = m))
    s.commit()
    return g.id

@pytest.fixture
def anna(s):
    return add_user(s, "Anna")

@pytest.fixture
def piotr(s):
    return add_user(s, "Piotr")

@pytest.fixture
def ola(s):
    return add_user(s, "Ola")

def test_owner_has_full_access(s, anna):
    assert can_access(s, anna, anna, "todo", "view")
    assert can_access(s, anna, anna, "todo", "comment")

def test_stranger_has_no_access(s, anna, piotr):
    assert not can_access(s, anna, piotr, "todo", "view")

def test_friend_without_share_has_no_access(s, anna, piotr):
    befriend(s, anna, piotr)
    assert not can_access(s, anna, piotr, "todo", "view")

def test_direct_view_share_allows_view_but_not_comment(s, anna, piotr):
    befriend(s, anna, piotr)
    share(s, anna, "user", piotr, permission = "view")
    assert can_access(s, piotr, anna, "todo", "view")
    assert not can_access(s, piotr, anna, "todo", "comment")

def test_share_is_not_symmetric(s, anna, piotr):
    befriend(s, anna, piotr)
    share(s, anna, "user", piotr)
    assert not can_access(s, anna, piotr, "todo", "view")

def test_share_for_other_module_does_not_count(s, anna, piotr):
    befriend(s, anna, piotr)
    share(s, anna, "user", piotr, module = "diet")
    assert not can_access(s, piotr, anna, "todo", "view")

def test_pending_friendship_gives_no_access(s, anna, piotr):
    befriend(s, anna, piotr, status = "pending")
    share(s, anna, "user", piotr)
    assert not can_access(s, piotr, anna, "todo", "view")

def test_blocked_friendship_gives_no_access(s, anna, piotr):
    befriend(s, anna, piotr, status="blocked")
    share(s, anna, "user", piotr)
    assert not can_access(s, piotr, anna, "todo", "view")

def test_friendship_works_in_both_directions(s, anna, piotr):
    befriend(s, piotr, anna)                 
    share(s, anna, "user", piotr)
    assert can_access(s, piotr, anna, "todo", "view")

def test_group_share_gives_access_to_members(s, anna, piotr):
    befriend(s, anna, piotr)
    gid = make_group(s, anna, [piotr])
    share(s, anna, "group", gid, permission="view")
    assert can_access(s, piotr, anna, "todo", "view")

# def test_removed_from_group_loses_access(s, anna, piotr):
#     befriend(s, anna, piotr)
#     gid = make_group(s, anna, [piotr])
#     share(s, anna, "group", gid)
#     s.query(GroupMember).filter_by(group_id=gid, user_id=piotr).delete()
#     s.commit()
#     assert not can_access(s, piotr, anna, "todo", "view")

# def test_non_member_of_shared_group_has_no_access(s, anna, piotr, ola):
#     befriend(s, anna, piotr)
#     befriend(s, anna, ola)
#     gid = make_group(s, anna, [piotr])       
#     share(s, anna, "group", gid)
#     assert not can_access(s, ola, anna, "todo", "view")

# def test_other_users_group_does_not_grant_access(s, anna, piotr, ola):
#     """Piotr jest w grupie Oli, ale Ola nie jest właścicielką planu."""
#     befriend(s, anna, piotr)
#     befriend(s, ola, piotr)
#     gid = make_group(s, ola, [piotr])
#     share(s, ola, "group", gid)
#     assert not can_access(s, piotr, anna, "todo", "view")

# def test_highest_permission_wins(s, anna, piotr):
#     befriend(s, anna, piotr)
#     gid = make_group(s, anna, [piotr])
#     share(s, anna, "user", piotr, permission="view")
#     share(s, anna, "group", gid, permission="comment")
#     assert can_access(s, piotr, anna, "todo", "comment")

# def test_revoked_share_removes_access(s, anna, piotr):
#     befriend(s, anna, piotr)
#     sh = share(s, anna, "user", piotr)
#     assert can_access(s, piotr, anna, "todo", "view")
#     s.delete(sh)
#     s.commit()
#     assert not can_access(s, piotr, anna, "todo", "view")

# def test_unknown_action_is_denied(s, anna, piotr):
#     befriend(s, anna, piotr)
#     share(s, anna, "user", piotr, permission="comment")
#     assert not can_access(s, piotr, anna, "todo", "edit")