"""Request authentication, workspace resolution and role checks."""

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass

import jwt
from fastapi import Depends, Header, Request
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .db import sessionmaker, set_tenant, system_session, utcnow
from .errors import ApiError, forbidden
from .models import ROLE_RANK, ApiKey, AuthSession, Membership, Role, User
from .security.apikeys import PREFIX
from .security.tokens import decode_access_token, sha256


@dataclass(frozen=True)
class Principal:
    workspace_id: uuid.UUID
    role: Role
    name: str
    user_id: uuid.UUID | None = None
    email: str | None = None
    api_key_id: uuid.UUID | None = None

    @property
    def actor_type(self) -> str:
        return "api_key" if self.api_key_id else "user"

    @property
    def actor_id(self) -> str:
        return str(self.api_key_id or self.user_id)

    def at_least(self, role: Role) -> bool:
        return ROLE_RANK[self.role] >= ROLE_RANK[role]


def client_ip(request: Request) -> str | None:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else None


async def _from_api_key(token: str) -> Principal:
    async with system_session() as s:
        key = (await s.execute(select(ApiKey).where(ApiKey.key_hash == sha256(token)))).scalar_one_or_none()
        if not key or key.revoked_at:
            raise ApiError(401, "invalid_api_key", "API key is invalid or revoked")
        await s.execute(update(ApiKey).where(ApiKey.id == key.id).values(last_used_at=utcnow()))
        return Principal(workspace_id=key.workspace_id, role=key.role, name=f"API key · {key.name}", api_key_id=key.id)


async def _from_jwt(token: str, workspace_header: str | None) -> Principal:
    try:
        claims = decode_access_token(token)
    except jwt.ExpiredSignatureError as e:
        raise ApiError(401, "token_expired", "Access token expired") from e
    except jwt.InvalidTokenError as e:
        raise ApiError(401, "invalid_token", "Invalid access token") from e
    user_id, session_id = uuid.UUID(claims["sub"]), uuid.UUID(claims["sid"])
    async with system_session() as s:
        sess = await s.get(AuthSession, session_id)
        if not sess or sess.revoked_at or sess.user_id != user_id:
            raise ApiError(401, "session_revoked", "Session has been signed out")
        user = await s.get(User, user_id)
        if not user or not user.is_active:
            raise ApiError(401, "user_inactive", "Account is disabled")
        q = select(Membership).where(Membership.user_id == user_id, Membership.status == "active")
        if workspace_header:
            try:
                q = q.where(Membership.workspace_id == uuid.UUID(workspace_header))
            except ValueError as e:
                raise ApiError(400, "bad_workspace", "X-Workspace-Id must be a UUID") from e
        membership = (await s.execute(q.order_by(Membership.created_at))).scalars().first()
        if not membership:
            raise forbidden("You are not a member of this workspace")
        return Principal(
            workspace_id=membership.workspace_id, role=membership.role, name=user.name, user_id=user.id, email=user.email
        )


async def get_principal(
    authorization: str | None = Header(default=None),
    x_workspace_id: str | None = Header(default=None),
) -> Principal:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise ApiError(401, "unauthenticated", "Missing bearer token")
    token = authorization[7:].strip()
    if token.startswith(PREFIX):
        return await _from_api_key(token)
    return await _from_jwt(token, x_workspace_id)


def require(role: Role):
    async def checker(p: Principal = Depends(get_principal)) -> Principal:
        if not p.at_least(role):
            raise forbidden(f"Requires the {role.value} role or higher")
        return p

    return checker


async def get_db(p: Principal = Depends(get_principal)) -> AsyncIterator[AsyncSession]:
    """A transaction scoped to the caller's workspace (row-level security enforced)."""
    async with sessionmaker()() as session:
        async with session.begin():
            await set_tenant(session, p.workspace_id)
            yield session
