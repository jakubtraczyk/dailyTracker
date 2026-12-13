from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, delete, select

from .models import User, Friendship, Share, Group, GroupMember
from .permissions import _are_friends, LEVELS

APP_MODULES = {"todo", "games", "location", "diet"}

def _get_user(s:Session, user_id:int) -> User:
    user = s.get(User, user_id)
    if user is None:
        raise ValueError("Nie ma takiego uzytkownika")
    return user

#hidden methods

def _find_friendship(s:Session, a:int, b:int) -> Friendship:
    return s.scalar(select(Friendship).where(
        or_(and_(Friendship.requester_id == a, Friendship.addressee_id == b),
            and_(Friendship.requester_id == b, Friendship.addressee_id == a))
    ))

def _cut_ties(s:Session, a:int, b:int) -> None:
    #delete shares between users/groups
    for owner, other in ((a, b), (b, a)):
        s.execute(delete(Share).where(Share.owner_id == owner, Share.grantee_type == "user",
                                      Share.grantee_id == other))
        owner_groups = select(Group.id).where(Group.owner_id == owner)
        s.execute(delete(GroupMember).where(GroupMember.group_id.in_(owner_groups), GroupMember.user_id == other))

def _owned_group(s:Session, owner_id:int, group_id:int) -> Group:
    group = s.get(Group, group_id)
    if group is None:
        raise ValueError("Nie ma takiej grupy")
    if group.owner_id != owner_id:
        raise PermissionError("To nie jest twoja grupa")
    return group

# Friends

def send_friend_request(s:Session, requester_id:int, addressee_id:int) -> Friendship:
    if requester_id == addressee_id:
        raise ValueError("Nie możesz dodać samego siebie")
    _get_user(s,addressee_id)
    friendship = _find_friendship(s, requester_id, addressee_id)
    if friendship is None:
        f = Friendship(requester_id = requester_id, addressee_id = addressee_id, status="pending")
        s.add(f)
        s.commit()
        return f
    if friendship.status == "blocked":
        raise ValueError("Nie można wysyłać zaproszenia tej osobie")
    if friendship.status == "accepted":
        raise ValueError("Już jesteście znajomymi")
    if friendship.requester_id == requester_id:
        raise ValueError("Zaproszenie zostało już wysłane")

    friendship.status = "accepted"
    s.commit()
    return friendship

def respond_to_request(s:Session, adressee_id:int, friendship_id:int, accept:bool) -> Friendship:
    friendship = s.get(Friendship, friendship_id)
    if friendship is None or friendship.status != "pending":
        raise ValueError("Nie ma takiego zaproszenia")
    if friendship.addressee_id != adressee_id:
        raise PermissionError("Tylko adresat może odpowiedzieć na zaproszenie")
    if accept:
        friendship.status = "accepted"
        s.commit()
        return friendship
    s.delete(friendship)
    s.commit()
    return None

def remove_friend(s:Session, user_id:int, other_id:int) -> None:
    friendship = _find_friendship(s, user_id, other_id)
    if friendship is None or friendship.status != "accepted":
        raise ValueError("Nie jesteście znajomymi")
    _cut_ties(s, user_id, other_id)
    s.delete(friendship)
    s.commit()

def block_user(s:Session, blocker_id:int, target_id:int) -> Friendship:
    if blocker_id == target_id:
        raise ValueError("Nie można zablokować samego siebie")
    _get_user(s, target_id)

    friendship = _find_friendship(s, blocker_id, target_id)
    if friendship is not None and friendship.status == "blocked":
        if friendship.requester_id == blocker_id:
            return friendship
        raise ValueError("Nie można zablokować tej osoby")

    _cut_ties(s, blocker_id, target_id)
    if friendship is not None:
        s.delete(friendship)
        s.flush()
    block = Friendship(requester_id=blocker_id, addressee_id=target_id, status = "blocked")
    s.add(block)
    s.commit()
    return block

def unblock_user(s:Session, blocker_id:int, target_id:int) -> None:
    blocked = _find_friendship(s, blocker_id, target_id)
    if blocked is None or blocked.status != "blocked" or blocked.requester_id != blocker_id: #3rd checks if blocked user try to change relationship's status
        raise ValueError("Ta osoba nie jest przez Ciebie zablokowana")
    s.delete(blocked)
    s.commit()

def list_friends(s:Session, user_id:int) -> list[User]:
    friendships = s.scalars(select(Friendship).where(or_(Friendship.requester_id == user_id,
                                                     Friendship.addressee_id == user_id),
                                                     Friendship.status == "accepted")).all()

    #ids - get ids from friendships that are not user_id
    ids = [f.addressee_id if f.requester_id == user_id else f.requester_id for f in friendships]
    if not ids:
        return []
    return list(s.scalars(select(User).where(User.id.in_(ids)).order_by(User.username)))
    
def list_incoming_requests(s:Session, user_id:int) ->list[Friendship]:
    return list(s.scalars(select(Friendship).where(Friendship.status == "pending", 
                                         Friendship.addressee_id == user_id)))

#Groups

def create_group(s:Session, owner_id:int, name:str) -> Group:
    name = name.strip()
    if not name:
        raise ValueError("Nazwa grupy nie może być pusta")
    group = Group(owner_id=owner_id, name=name)
    s.add(group)
    s.commit()
    return group

def add_to_group(s:Session, owner_id:int, group_id:int, user_id:int) -> None:
    _owned_group(s, owner_id, group_id)
    if not _are_friends(s, owner_id, user_id):
        raise ValueError("Do grupy można dodać tylko znajomych")
    if s.get(GroupMember, (group_id, user_id)) is None:
        s.add(GroupMember(group_id=group_id, user_id=user_id))
        s.commit()

def remove_from_group(s:Session, owner_id:int, group_id:int, user_id:int) -> None:
    _owned_group(s, owner_id, group_id)
    s.execute(delete(GroupMember).where(GroupMember.group_id == group_id, 
                                        GroupMember.user_id == user_id))
    s.commit()

def delete_group(s:Session, owner_id:int, group_id:int) -> None:
    group = _owned_group(s, owner_id, group_id)
    s.execute(delete(GroupMember).where(GroupMember.group_id == group_id))
    s.execute(delete(Share).where(Share.grantee_type == "group", Share.grantee_id == group_id))
    s.delete(group)
    s.commit()

#Shares

def share_module(s:Session, owner_id:int, module:str, grantee_type:str, 
                 grantee_id:int, permission:str) -> Share:
    if module not in APP_MODULES:
        raise ValueError("Nieznany moduł")
    if permission not in LEVELS:
        raise ValueError("Nieznany poziom uprawnień")

    if grantee_type == "user":
        if grantee_id == owner_id:
            raise ValueError("Nie musisz udostępniać sobie")
        if not _are_friends(s, owner_id, grantee_id):
            raise ValueError("Można udostępniać tylko znajomym")
    elif grantee_type == "group":
            _owned_group(s, owner_id, grantee_id)
    else:
        raise ValueError("Nieznany typ odbiorcy")

    share = s.scalar(select(Share).where(Share.owner_id == owner_id, Share.module == module,
                                          Share.grantee_type == grantee_type, Share.grantee_id == grantee_id))

    if share is None:
        share = Share(owner_id=owner_id, module=module, grantee_type=grantee_type, grantee_id=grantee_id,
                      permission=permission)
        s.add(share)
    else:
        share.permission = permission
    s.commit()
    return share

def revoke_share(s:Session, owner_id:int, module:str, grantee_type:str, grantee_id:int) -> None:
    share = s.scalar(select(Share).where(Share.owner_id == owner_id, Share.module == module,
                                         Share.grantee_type == grantee_type, Share.grantee_id == grantee_id))

    if share is None:
        raise ValueError("Nie ma takiego udostępnienia")
    s.delete(share)
    s.commit()

def list_shares(s:Session, owner_id:int) -> list[Share]:
    return list(s.scalars(select(Share).where(Share.owner_id == owner_id)))