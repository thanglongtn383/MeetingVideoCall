from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import get_current_user
from app.models import User
from app.org import all_units, build_tree, descendant_ids, member_counts
from app.routers.friends import find_friendship
from app.schemas import OrgMemberOut, OrgNodeOut

router = APIRouter(prefix="/api/org", tags=["org"])


@router.get("/tree", response_model=list[OrgNodeOut])
def org_tree(me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_tree(all_units(db), member_counts(db))


@router.get("/members", response_model=list[OrgMemberOut])
def org_members(
    unit_id: int | None = Query(default=None, gt=0),
    q: str | None = Query(default=None, max_length=50),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        select(User)
        .options(joinedload(User.unit))
        .where(User.id != me.id, User.is_active == True, User.approval_status == "approved")
    )
    if unit_id is not None:
        units = all_units(db)
        query = query.where(User.unit_id.in_(descendant_ids(units, unit_id)))
    if q:
        query = query.where(
            or_(
                User.username.contains(q.lower(), autoescape=True),
                User.display_name.contains(q, autoescape=True),
            )
        )
    users = db.scalars(query.order_by(User.display_name).limit(300)).all()

    members = []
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
        members.append(
            OrgMemberOut(
                id=user.id,
                username=user.username,
                display_name=user.display_name,
                phone=user.phone,
                unit_id=user.unit_id,
                unit_name=user.unit.name if user.unit else None,
                is_unit_head=user.is_unit_head,
                relation=relation,
                friendship_id=friendship.id if friendship else None,
            )
        )
    return members
