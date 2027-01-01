from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import OrgUnit, User


def all_units(db: Session) -> dict[int, OrgUnit]:
    return {unit.id: unit for unit in db.scalars(select(OrgUnit)).all()}


def member_counts(db: Session) -> dict[int, int]:
    counts: dict[int, int] = {}
    for unit_id in db.scalars(select(User.unit_id).where(User.unit_id.is_not(None))).all():
        counts[unit_id] = counts.get(unit_id, 0) + 1
    return counts


def descendant_ids(units: dict[int, OrgUnit], root_id: int) -> set[int]:
    children: dict[int, list[int]] = {}
    for unit in units.values():
        if unit.parent_id is not None:
            children.setdefault(unit.parent_id, []).append(unit.id)
    found: set[int] = set()
    stack = [root_id]
    while stack:
        current = stack.pop()
        if current in found:
            continue
        found.add(current)
        stack.extend(children.get(current, []))
    return found


def ancestor_ids(units: dict[int, OrgUnit], unit_id: int) -> set[int]:
    found: set[int] = set()
    current: int | None = unit_id
    while current is not None and current in units and current not in found:
        found.add(current)
        current = units[current].parent_id
    return found


def build_tree(units: dict[int, OrgUnit], counts: dict[int, int]) -> list[dict]:
    children: dict[int | None, list[OrgUnit]] = {}
    for unit in units.values():
        children.setdefault(unit.parent_id, []).append(unit)

    def node(unit: OrgUnit) -> dict:
        kids = sorted(children.get(unit.id, []), key=lambda u: u.name.lower())
        return {
            "id": unit.id,
            "name": unit.name,
            "kind": unit.kind,
            "member_count": counts.get(unit.id, 0),
            "children": [node(kid) for kid in kids],
        }

    roots = sorted(children.get(None, []), key=lambda u: u.name.lower())
    return [node(root) for root in roots]


def approver_ids(db: Session, host: User) -> set[int]:
    approvers = {host.id}
    if host.unit_id is not None:
        units = all_units(db)
        chain = list(ancestor_ids(units, host.unit_id))
        heads = db.scalars(
            select(User.id).where(
                User.unit_id.in_(chain),
                User.is_unit_head == True,
                User.is_active == True,
                User.approval_status == "approved",
            )
        ).all()
        approvers.update(heads)
    return approvers
