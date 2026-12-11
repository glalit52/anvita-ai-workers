import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import audit
from ..db import system_session
from ..deps import Principal, client_ip, get_db, get_principal, require
from ..errors import ApiError, bad_request, not_found
from ..models import ApiKey, Membership, Role, User, Workspace
from ..schemas import ApiKeyCreated, ApiKeyIn, ApiKeyOut, InviteIn, InviteOut, MemberOut, RoleIn, WorkspaceOut
from ..security.apikeys import new_api_key
from .auth import invite_token

router = APIRouter(prefix="/v1", tags=["workspace"])


@router.get("/workspace", response_model=WorkspaceOut)
async def get_workspace(p: Principal = Depends(get_principal)) -> Workspace:
    async with system_session() as s:
        ws = await s.get(Workspace, p.workspace_id)
        if not ws:
            raise not_found("workspace")
        return ws


def _member_out(m: Membership) -> MemberOut:
    return MemberOut(id=m.id, user_id=m.user_id, name=m.user.name, email=m.user.email, role=m.role, status=m.status, created_at=m.created_at)


@router.get("/members", response_model=list[MemberOut])
async def list_members(p: Principal = Depends(get_principal)) -> list[MemberOut]:
    async with system_session() as s:
        rows = (await s.execute(select(Membership).where(Membership.workspace_id == p.workspace_id).order_by(Membership.created_at))).scalars()
        return [_member_out(m) for m in rows]


@router.post("/members", response_model=InviteOut, status_code=201)
async def invite_member(body: InviteIn, request: Request, p: Principal = Depends(require(Role.admin))) -> InviteOut:
    if body.role == Role.owner and p.role != Role.owner:
        raise ApiError(403, "forbidden", "Only owners can invite owners")
    email = body.email.lower()
    async with system_session() as s:
        user = (await s.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if not user:
            user = User(email=email, name=body.name)
            s.add(user)
            await s.flush()
        exists = (await s.execute(select(Membership).where(Membership.workspace_id == p.workspace_id, Membership.user_id == user.id))).scalar_one_or_none()
        if exists:
            raise ApiError(409, "already_member", "This person is already in the workspace")
        m = Membership(workspace_id=p.workspace_id, user_id=user.id, role=body.role, status="invited")
        s.add(m)
        await s.flush()
        await s.refresh(m, ["user"])
        await audit.record(s, p.workspace_id, "member.invited", f"{email} as {body.role.value}", actor_type=p.actor_type, actor_id=p.actor_id, actor_name=p.name, ip=client_ip(request))
        # Delivered by email in production; returned here so admins can share it directly.
        return InviteOut(**_member_out(m).model_dump(), invite_token=invite_token(m.id))


@router.patch("/members/{member_id}", response_model=MemberOut)
async def change_role(member_id: uuid.UUID, body: RoleIn, request: Request, p: Principal = Depends(require(Role.admin))) -> MemberOut:
    async with system_session() as s:
        m = await s.get(Membership, member_id)
        if not m or m.workspace_id != p.workspace_id:
            raise not_found("member")
        if Role.owner in (m.role, body.role) and p.role != Role.owner:
            raise ApiError(403, "forbidden", "Only owners can change owner roles")
        if m.role == Role.owner and body.role != Role.owner:
            owners = (await s.execute(select(func.count()).where(Membership.workspace_id == p.workspace_id, Membership.role == Role.owner))).scalar_one()
            if owners <= 1:
                raise bad_request("A workspace needs at least one owner", "last_owner")
        old, m.role = m.role, body.role
        await audit.record(s, p.workspace_id, "member.role_changed", f"{m.user.email}: {old.value} → {body.role.value}", actor_type=p.actor_type, actor_id=p.actor_id, actor_name=p.name, ip=client_ip(request))
        return _member_out(m)


@router.delete("/members/{member_id}", status_code=204)
async def remove_member(member_id: uuid.UUID, request: Request, p: Principal = Depends(require(Role.admin))) -> None:
    async with system_session() as s:
        m = await s.get(Membership, member_id)
        if not m or m.workspace_id != p.workspace_id:
            raise not_found("member")
        if m.role == Role.owner:
            raise bad_request("Transfer ownership before removing an owner", "owner_protected")
        await audit.record(s, p.workspace_id, "member.removed", m.user.email, actor_type=p.actor_type, actor_id=p.actor_id, actor_name=p.name, ip=client_ip(request))
        await s.delete(m)


@router.get("/api-keys", response_model=list[ApiKeyOut])
async def list_keys(db: AsyncSession = Depends(get_db), p: Principal = Depends(require(Role.admin))) -> list[ApiKey]:
    return list((await db.execute(select(ApiKey).order_by(ApiKey.created_at.desc()))).scalars())


@router.post("/api-keys", response_model=ApiKeyCreated, status_code=201)
async def create_key(body: ApiKeyIn, request: Request, db: AsyncSession = Depends(get_db), p: Principal = Depends(require(Role.admin))) -> ApiKeyCreated:
    from ..models import ROLE_RANK

    if ROLE_RANK[body.role] > ROLE_RANK[p.role]:
        raise ApiError(403, "forbidden", "A key can't have more access than you")
    secret, prefix, digest = new_api_key()
    key = ApiKey(workspace_id=p.workspace_id, name=body.name, prefix=prefix, key_hash=digest, scopes=body.scopes, role=body.role, created_by=p.user_id)
    db.add(key)
    await db.flush()
    await audit.record(db, p.workspace_id, "api_key.created", f"{body.name} ({body.role.value})", actor_type=p.actor_type, actor_id=p.actor_id, actor_name=p.name, ip=client_ip(request))
    return ApiKeyCreated(**ApiKeyOut.model_validate(key).model_dump(), secret=secret)


@router.delete("/api-keys/{key_id}", status_code=204)
async def revoke_key(key_id: uuid.UUID, request: Request, db: AsyncSession = Depends(get_db), p: Principal = Depends(require(Role.admin))) -> None:
    from ..db import utcnow

    key = await db.get(ApiKey, key_id)
    if not key:
        raise not_found("API key")
    key.revoked_at = utcnow()
    await audit.record(db, p.workspace_id, "api_key.revoked", key.name, actor_type=p.actor_type, actor_id=p.actor_id, actor_name=p.name, ip=client_ip(request))
