from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import get_current_user
from app.models import Friendship, User
from app.realtime import hub
from app.schemas import (
    FriendBulkIn,
    FriendBulkOut,
    FriendOut,
    FriendRequestIn,
    FriendsOut,
    FriendshipOut,
    SkippedOut,
    UserSearchOut,
)

router = APIRouter(prefix="/api", tags=["friends"])

FRIEND_OPTIONS = (joinedload(Friendship.requester), joinedload(Friendship.addressee))


def find_friendship(db: Session, a_id: int, b_id: int) -> Friendship | None:
    return db.scalar(
        select(Friendship).where(
            or_(
                and_(Friendship.requester_id == a_id, Friendship.addressee_id == b_id),
                and_(Friendship.requester_id == b_id, Friendship.addressee_id == a_id),
            )
        )
    )


def are_friends(db: Session, a_id: int, b_id: int) -> bool:
    friendship = find_friendship(db, a_id, b_id)
    return friendship is not None and friendship.status == "accepted"


def _create_request(db: Session, me: User, target: User) -> Friendship:
    friendship = Friendship(requester_id=me.id, addressee_id=target.id, status="pending")
    db.add(friendship)
    db.flush()
    return friendship


@router.get("/users/search", response_model=list[UserSearchOut])
def search_users(
    q: str = Query(min_length=1, max_length=50),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    users = db.scalars(
        select(User)
        .where(
            User.id != me.id,
            User.is_active == True,
            User.approval_status == "approved",
            or_(
                User.username.contains(q.lower(), autoescape=True),
                User.display_name.contains(q, autoescape=True),
            ),
        )
        .order_by(User.username)
        .limit(20)
    ).all()
    results = []
    for user in users:
        friendship = find_friendship(db, me.id, user.id)
        if friendship is None:
            relation = "none"
        elif friendship.status == "accepted":
            relation = "friends"
        elif friendship.requester_id == me.id:
            relation = "outgoing"
        else:
            relation = "incoming"
        results.append(
            UserSearchOut(
                id=user.id,
                username=user.username,
                display_name=user.display_name,
                relation=relation,
                friendship_id=friendship.id if friendship else None,
            )
        )
    return results


@router.get("/friends", response_model=FriendsOut)
def list_friends(me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Friendship)
        .options(*FRIEND_OPTIONS)
        .where(or_(Friendship.requester_id == me.id, Friendship.addressee_id == me.id))
    ).all()
    friends: list[FriendOut] = []
    incoming: list[FriendshipOut] = []
    outgoing: list[FriendshipOut] = []
    for fs in rows:
        if fs.status == "accepted":
            other = fs.addressee if fs.requester_id == me.id else fs.requester
            friends.append(FriendOut(id=other.id, username=other.username, display_name=other.display_name, friendship_id=fs.id))
        elif fs.addressee_id == me.id:
            incoming.append(FriendshipOut.model_validate(fs))
        else:
            outgoing.append(FriendshipOut.model_validate(fs))
    friends.sort(key=lambda u: u.display_name.lower())
    return FriendsOut(friends=friends, incoming=incoming, outgoing=outgoing)


@router.post("/friends/requests", response_model=FriendshipOut, status_code=status.HTTP_201_CREATED)
def send_request(
    payload: FriendRequestIn,
    background: BackgroundTasks,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target = db.scalar(
        select(User).where(
            User.username == payload.username.lower(),
            User.is_active == True,
            User.approval_status == "approved",
        )
    )
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy người dùng")
    if target.id == me.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Không thể kết bạn với chính mình")
    if find_friendship(db, me.id, target.id) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Đã có lời mời hoặc đã là bạn bè")
    friendship = _create_request(db, me, target)
    db.commit()
    friendship = db.scalar(select(Friendship).options(*FRIEND_OPTIONS).where(Friendship.id == friendship.id))
    background.add_task(
        hub.send_to_user,
        target.id,
        {"type": "friend_request", "data": {"id": friendship.id, "from": me.display_name}},
    )
    return FriendshipOut.model_validate(friendship)


@router.post("/friends/requests/bulk", response_model=FriendBulkOut)
def send_bulk_requests(
    payload: FriendBulkIn,
    background: BackgroundTasks,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sent: list[int] = []
    skipped: list[SkippedOut] = []
    for user_id in dict.fromkeys(payload.user_ids):
        if user_id == me.id:
            skipped.append(SkippedOut(user_id=user_id, reason="Không thể kết bạn với chính mình"))
            continue
        target = db.get(User, user_id)
        if target is None or not target.is_active or target.approval_status != "approved":
            skipped.append(SkippedOut(user_id=user_id, reason="Không tìm thấy người dùng"))
            continue
        if find_friendship(db, me.id, target.id) is not None:
            skipped.append(SkippedOut(user_id=user_id, reason="Đã là bạn bè hoặc đã có lời mời"))
            continue
        friendship = _create_request(db, me, target)
        sent.append(target.id)
        background.add_task(
            hub.send_to_user,
            target.id,
            {"type": "friend_request", "data": {"id": friendship.id, "from": me.display_name}},
        )
    db.commit()
    return FriendBulkOut(sent=sent, skipped=skipped)


@router.post("/friends/requests/{friendship_id}/accept", response_model=FriendshipOut)
def accept_request(
    friendship_id: int,
    background: BackgroundTasks,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    friendship = db.scalar(select(Friendship).options(*FRIEND_OPTIONS).where(Friendship.id == friendship_id))
    if friendship is None or friendship.addressee_id != me.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy lời mời")
    if friendship.status != "accepted":
        friendship.status = "accepted"
        db.commit()
        background.add_task(
            hub.send_to_user,
            friendship.requester_id,
            {"type": "friend_accepted", "data": {"id": friendship.id, "by": me.display_name}},
        )
    return FriendshipOut.model_validate(friendship)


@router.delete("/friends/{friendship_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_friendship(
    friendship_id: int,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    friendship = db.get(Friendship, friendship_id)
    if friendship is None or me.id not in (friendship.requester_id, friendship.addressee_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy quan hệ bạn bè")
    db.delete(friendship)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
