import re
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select, update

from .. import audit
from ..agents.policy import default_policies
from ..config import get_settings
from ..db import system_session, utcnow
from ..deps import Principal, client_ip, get_principal
from ..errors import ApiError, bad_request
from ..models import AuthSession, Membership, Organization, Policy, Role, User, Workspace
from ..schemas import (
    AcceptInviteIn,
    LoginIn,
    MembershipOut,
    MeOut,
    RefreshIn,
    SignupIn,
    TokenOut,
    UserOut,
    WorkspaceOut,
)
from ..security.passwords import hash_password, validate_password, verify_password
from ..security.ratelimit import hit
from ..security.tokens import ALGORITHM, create_access_token, new_refresh_token, sha256

router = APIRouter(prefix="/v1/auth", tags=["auth"])

MAX_FAILED = 5
LOCK_MINUTES = 15
FREE_MAIL = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com", "proton.me", "rediffmail.com"}


def _slug(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "workspace"
    return f"{base}-{uuid.uuid4().hex[:6]}"


async def _issue(s, user: User, request: Request) -> TokenOut:
    settings = get_settings()
    token, digest = new_refresh_token()
    sess = AuthSession(
        user_id=user.id,
        refresh_hash=digest,
        user_agent=(request.headers.get("user-agent") or "")[:400],
        ip=client_ip(request),
        expires_at=utcnow() + timedelta(seconds=settings.refresh_token_ttl_seconds),
    )
    s.add(sess)
    await s.flush()
    return TokenOut(
        access_token=create_access_token(user.id, sess.id), refresh_token=token, expires_in=settings.access_token_ttl_seconds
    )


async def _throttle(request: Request, bucket: str) -> None:
    ok, _ = await hit(f"{bucket}:{client_ip(request)}", get_settings().auth_rate_limit_per_minute)
    if not ok:
        raise ApiError(429, "rate_limited", "Too many attempts. Try again in a minute.")


@router.post("/signup", response_model=TokenOut, status_code=201)
async def signup(body: SignupIn, request: Request) -> TokenOut:
    if not get_settings().signup_enabled:
        raise ApiError(403, "signup_disabled", "Self-serve signup is disabled")
    await _throttle(request, "signup")
    if err := validate_password(body.password):
        raise bad_request(err, "weak_password")
    email = body.email.lower()
    async with system_session() as s:
        if (await s.execute(select(User.id).where(User.email == email))).first():
            raise ApiError(409, "email_taken", "An account with this email already exists")
        org = Organization(name=body.workspace_name)
        s.add(org)
        await s.flush()
        ws = Workspace(org_id=org.id, name=body.workspace_name, slug=_slug(body.workspace_name), region=body.region)
        user = User(email=email, name=body.name, password_hash=hash_password(body.password))
        s.add_all([ws, user])
        await s.flush()
        s.add(Membership(workspace_id=ws.id, user_id=user.id, role=Role.owner))
        domain = email.rsplit("@", 1)[-1]
        for p in default_policies(None if domain in FREE_MAIL else domain):
            s.add(Policy(workspace_id=ws.id, **p))
        await audit.record(s, ws.id, "workspace.created", ws.name, actor_id=str(user.id), actor_name=user.name, ip=client_ip(request))
        return await _issue(s, user, request)


@router.post("/login", response_model=TokenOut)
async def login(body: LoginIn, request: Request) -> TokenOut:
    await _throttle(request, "login")
    error: ApiError | None = None
    # Errors are raised after the transaction commits so failed-attempt counters persist.
    async with system_session() as s:
        user = (await s.execute(select(User).where(User.email == body.email.lower()))).scalar_one_or_none()
        now = datetime.now(UTC)
        if user and user.locked_until and user.locked_until > now:
            error = ApiError(423, "account_locked", "Too many failed attempts. Try again later.")
        elif not user or not user.password_hash or not user.is_active or not verify_password(user.password_hash, body.password):
            if user:
                user.failed_logins += 1
                if user.failed_logins >= MAX_FAILED:
                    user.locked_until = now + timedelta(minutes=LOCK_MINUTES)
                    user.failed_logins = 0
            # Same response whether or not the email exists (no account enumeration).
            error = ApiError(401, "invalid_credentials", "Email or password is incorrect")
        else:
            user.failed_logins, user.locked_until, user.last_login_at = 0, None, now
            tokens = await _issue(s, user, request)
    if error:
        raise error
    return tokens


@router.post("/refresh", response_model=TokenOut)
async def refresh(body: RefreshIn, request: Request) -> TokenOut:
    async with system_session() as s:
        sess = (await s.execute(select(AuthSession).where(AuthSession.refresh_hash == sha256(body.refresh_token)))).scalar_one_or_none()
        if not sess or sess.revoked_at or sess.expires_at < datetime.now(UTC):
            raise ApiError(401, "invalid_refresh", "Session expired. Sign in again.")
        user = await s.get(User, sess.user_id)
        if not user or not user.is_active:
            raise ApiError(401, "user_inactive", "Account is disabled")
        sess.revoked_at = utcnow()  # rotate: each refresh token works once
        return await _issue(s, user, request)


@router.post("/logout", status_code=204)
async def logout(p: Principal = Depends(get_principal), request: Request = None) -> None:  # type: ignore[assignment]
    if not p.user_id:
        return
    async with system_session() as s:
        await s.execute(update(AuthSession).where(AuthSession.user_id == p.user_id, AuthSession.revoked_at.is_(None)).values(revoked_at=utcnow()))


@router.get("/me", response_model=MeOut)
async def me(p: Principal = Depends(get_principal)) -> MeOut:
    if not p.user_id:
        raise ApiError(400, "not_a_user", "API keys have no user profile")
    async with system_session() as s:
        user = await s.get(User, p.user_id)
        rows = (
            await s.execute(
                select(Membership, Workspace)
                .join(Workspace, Workspace.id == Membership.workspace_id)
                .where(Membership.user_id == p.user_id, Membership.status == "active")
            )
        ).all()
        return MeOut(
            user=UserOut.model_validate(user),
            memberships=[MembershipOut(workspace=WorkspaceOut.model_validate(w), role=m.role) for m, w in rows],
        )


def invite_token(membership_id: uuid.UUID) -> str:
    s = get_settings()
    claims = {"mid": str(membership_id), "typ": "invite", "exp": datetime.now(UTC) + timedelta(days=7)}
    return jwt.encode(claims, s.jwt_secret.get_secret_value(), algorithm=ALGORITHM)


@router.post("/accept-invite", response_model=TokenOut)
async def accept_invite(body: AcceptInviteIn, request: Request) -> TokenOut:
    try:
        claims = jwt.decode(body.token, get_settings().jwt_secret.get_secret_value(), algorithms=[ALGORITHM])
        if claims.get("typ") != "invite":
            raise jwt.InvalidTokenError
    except jwt.InvalidTokenError as e:
        raise ApiError(400, "invalid_invite", "Invite link is invalid or expired") from e
    if err := validate_password(body.password):
        raise bad_request(err, "weak_password")
    async with system_session() as s:
        m = await s.get(Membership, uuid.UUID(claims["mid"]))
        if not m or m.status != "invited":
            raise ApiError(400, "invalid_invite", "Invite was already used or revoked")
        user = await s.get(User, m.user_id)
        assert user
        user.password_hash = hash_password(body.password)
        m.status = "active"
        await audit.record(s, m.workspace_id, "member.joined", user.email, actor_id=str(user.id), actor_name=user.name)
        return await _issue(s, user, request)
