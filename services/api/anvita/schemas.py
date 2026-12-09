import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from .models import Role


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class SignupIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)
    workspace_name: str = Field(min_length=1, max_length=200)
    region: Literal["in-mumbai", "eu-frankfurt", "us-virginia"] = "in-mumbai"


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)


class RefreshIn(BaseModel):
    refresh_token: str = Field(max_length=200)


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class WorkspaceOut(ORM):
    id: uuid.UUID
    name: str
    slug: str
    region: str
    plan: str
    credits_total: int
    credits_used: int


class MembershipOut(BaseModel):
    workspace: WorkspaceOut
    role: Role


class UserOut(ORM):
    id: uuid.UUID
    email: str
    name: str
    language: str


class MeOut(BaseModel):
    user: UserOut
    memberships: list[MembershipOut]


class MemberOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    email: str
    role: Role
    status: str
    created_at: datetime


class InviteIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    role: Role = Role.member


class InviteOut(MemberOut):
    invite_token: str


class AcceptInviteIn(BaseModel):
    token: str
    password: str = Field(max_length=200)


class RoleIn(BaseModel):
    role: Role


class ApiKeyIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    role: Role = Role.member
    scopes: list[str] = Field(default_factory=list)


class ApiKeyOut(ORM):
    id: uuid.UUID
    name: str
    prefix: str
    role: Role
    scopes: list[str]
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None


class ApiKeyCreated(ApiKeyOut):
    secret: str


class AuditOut(ORM):
    id: int
    ts: datetime
    actor_type: str
    actor_name: str
    action: str
    target: str
    meta: dict[str, Any]
    ip: str | None
    hash: str


class Page[T](BaseModel):
    items: list[T]
    next_cursor: str | None = None
