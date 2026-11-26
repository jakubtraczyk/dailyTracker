from sqlalchemy import select, or_, and_
from sqlalchemy.orm import Session
from .models import Friendship, GroupMember, Group, Share

LEVELS = {"view": 1, "comment": 2}

def _are_friends(s:Session, a:int, b:int) -> bool:
    f = s.scalars(select(Friendship).where(
        or_(and_(Friendship.requester_id == a, Friendship.addressee_id == b),
        and_(Friendship.requester_id == b, Friendship.addressee_id == a)))).first()

    return f is not None and f.status == "accepted"

def can_access(s:Session, viewer_id:int, owner_id:int, module:str, action:str) -> bool:
    if viewer_id == owner_id:
        return True
    if action not in LEVELS or not _are_friends(s, viewer_id, owner_id):
        return False

    group_ids = select(GroupMember.group_id).join(Group, Group.id == GroupMember.group_id).where(
        GroupMember.user_id == viewer_id, Group.owner_id == owner_id
    )

    shares = s.scalars(select(Share).where(
        Share.owner_id == owner_id, Share.module == module,
        or_(and_(Share.grantee_type == "user", Share.grantee_id == viewer_id),
            and_(Share.grantee_type == "group", Share.grantee_id.in_(group_ids))))).all()

    best = max((LEVELS[x.permission] for x in shares), default=0)
    return best >= LEVELS[action]

    