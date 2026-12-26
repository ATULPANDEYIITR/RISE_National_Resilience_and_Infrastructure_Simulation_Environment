"""FastAPI application factory for named-user RISE operations."""
from __future__ import annotations

import json
import math
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.orm.exc import StaleDataError
from starlette.concurrency import run_in_threadpool
from starlette.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from rise_simulator import (
    ENGINE_VERSION, MAX_SCENARIO_BYTES, ScenarioValidationError,
    compare_scenarios, parse_scenario, simulate,
)

from .audit import record_event
from .config import Settings
from .db import make_engine, make_session_factory, session_dependency
from .models import AuditEvent, CaseNote, InvestigationCase, Role, User
from .permissions import ROLE_DEFINITIONS, permission_codes, role_slugs
from .schemas import (
    AssignmentRequest, CaseCreateRequest, CaseUpdateRequest, ComparisonCommand,
    LoginRequest, NoteCreateRequest, PasswordChangeRequest, SimulationCommand,
    UserCreateRequest, UserRolesRequest, UserStatusRequest,
)
from .security import (
    create_access_token, decode_access_token, hash_password,
    validate_password, verify_password,
)

APP_VERSION = "1.6.0"
ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web"
EXAMPLES_DIR = ROOT / "examples"
DEFAULT_DISRUPTION_THRESHOLD = 0.999999
bearer = HTTPBearer(auto_error=False)


def _json_time(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _user_payload(user: User) -> dict[str, Any]:
    codes = sorted(permission_codes(user))
    return {
        "id": str(user.id),
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "is_active": user.is_active,
        "must_change_password": user.must_change_password,
        "roles": sorted(role_slugs(user)),
        "permissions": codes,
        "created_at": _json_time(user.created_at),
    }


def _case_payload(case: InvestigationCase) -> dict[str, Any]:
    return {
        "id": str(case.id),
        "case_number": case.case_number,
        "title": case.title,
        "summary": case.summary,
        "category": case.category,
        "status": case.status,
        "priority": case.priority,
        "classification": case.classification,
        "assigned_to_user_id": str(case.assigned_to_user_id) if case.assigned_to_user_id else None,
        "assigned_to_name": case.assigned_to.full_name if case.assigned_to else None,
        "created_by_user_id": str(case.created_by_user_id),
        "created_by_name": case.created_by.full_name if case.created_by else None,
        "version": case.version,
        "created_at": _json_time(case.created_at),
        "updated_at": _json_time(case.updated_at),
    }


def _note_payload(note: CaseNote) -> dict[str, Any]:
    return {
        "id": str(note.id),
        "case_id": str(note.case_id),
        "body": note.body,
        "author_user_id": str(note.author_user_id),
        "author_name": note.author.full_name if note.author else None,
        "created_at": _json_time(note.created_at),
    }


def _audit_payload(event: AuditEvent) -> dict[str, Any]:
    return {
        "id": str(event.id),
        "actor_user_id": str(event.actor_user_id) if event.actor_user_id else None,
        "actor_username": event.actor.username if event.actor else None,
        "action": event.action,
        "resource_type": event.resource_type,
        "resource_id": event.resource_id,
        "details": event.details,
        "created_at": _json_time(event.created_at),
    }


def _normalise_datetime(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _role_map(session: Session) -> dict[str, Role]:
    return {role.slug: role for role in session.scalars(select(Role)).all()}


def _validate_roles(session: Session, slugs: list[str]) -> list[Role]:
    unique = sorted(set(slugs))
    if not unique:
        raise HTTPException(status_code=422, detail="At least one role is required.")
    roles = _role_map(session)
    missing = [slug for slug in unique if slug not in roles]
    if missing:
        raise HTTPException(status_code=422, detail=f"Unknown role(s): {', '.join(missing)}.")
    return [roles[slug] for slug in unique]


def _permissions(user: User) -> set[str]:
    return permission_codes(user)


def _can_read_case(case: InvestigationCase, user: User) -> bool:
    permissions = _permissions(user)
    if "cases:read:any" in permissions:
        return True
    if not (case.assigned_to_user_id == user.id or case.created_by_user_id == user.id):
        return False
    roles = role_slugs(user)
    allowed = {"internal"}
    if "investigator" in roles:
        allowed.add("restricted")
    return case.classification in allowed


def _can_update_case(case: InvestigationCase, user: User) -> bool:
    permissions = _permissions(user)
    if "cases:update:any" in permissions:
        return True
    return (
        "cases:update:assigned" in permissions
        and (case.assigned_to_user_id == user.id or case.created_by_user_id == user.id)
        and case.classification in ({"internal", "restricted"} if "investigator" in role_slugs(user) else {"internal"})
    )


def _accessible_case(session: Session, case_id: UUID, user: User) -> InvestigationCase:
    case = session.scalar(
        select(InvestigationCase)
        .options(selectinload(InvestigationCase.assigned_to), selectinload(InvestigationCase.created_by))
        .where(InvestigationCase.id == case_id)
    )
    if case is None or not _can_read_case(case, user):
        raise HTTPException(status_code=404, detail="Investigation case not found.")
    return case


def _validate_assignee(session: Session, user_id: UUID | None) -> User | None:
    if user_id is None:
        return None
    assignee = session.scalar(
        select(User).options(selectinload(User.roles).selectinload(Role.permissions)).where(User.id == user_id)
    )
    if assignee is None or not assignee.is_active:
        raise HTTPException(status_code=422, detail="Assignee must be an active named user.")
    if not ({"investigator", "analyst", "viewer"} & role_slugs(assignee)):
        raise HTTPException(status_code=422, detail="Cases can only be assigned to an active investigator, analyst, or viewer.")
    return assignee


def _ensure_operational_account(user: User) -> None:
    if user.must_change_password:
        raise HTTPException(status_code=403, detail="Password change required before using RISE.")


def _require_case_read(user: User) -> None:
    _ensure_operational_account(user)
    permissions = _permissions(user)
    if not ({"cases:read:any", "cases:read:assigned"} & permissions):
        raise HTTPException(status_code=403, detail="Permission required: cases:read.")


def _require_case_note_read(user: User) -> None:
    _ensure_operational_account(user)
    permissions = _permissions(user)
    if not ({"notes:read:any", "notes:read:assigned"} & permissions):
        raise HTTPException(status_code=403, detail="Permission required: notes:read.")


def _protect_last_admin(session: Session, target: User, *, new_active: bool, new_roles: list[Role] | None = None) -> None:
    current_roles = role_slugs(target)
    replacement_roles = {role.slug for role in new_roles} if new_roles is not None else current_roles
    if not target.is_active or "administrator" not in current_roles:
        return
    if new_active and "administrator" in replacement_roles:
        return
    active_admin_count = session.scalar(
        select(func.count(User.id))
        .join(User.roles)
        .where(User.is_active.is_(True), Role.slug == "administrator")
    ) or 0
    if active_admin_count <= 1:
        raise HTTPException(status_code=409, detail="The last active administrator cannot be demoted or deactivated.")


class RequestBodyLimitMiddleware:
    """Reject oversized write requests before JSON decoding."""
    def __init__(self, application, maximum_bytes: int) -> None:
        self.application = application
        self.maximum_bytes = maximum_bytes

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or scope.get("method") not in {"POST", "PUT", "PATCH"}:
            await self.application(scope, receive, send)
            return
        raw_length = next(
            (value.decode("latin-1") for key, value in scope.get("headers", []) if key.lower() == b"content-length"),
            None,
        )
        if raw_length is not None:
            try:
                length = int(raw_length)
            except ValueError:
                response = JSONResponse({"detail": "Invalid Content-Length header."}, status_code=400)
                await response(scope, receive, send)
                return
            if length < 0 or length > self.maximum_bytes:
                response = JSONResponse({"detail": f"Request body exceeds {self.maximum_bytes} bytes."}, status_code=413)
                await response(scope, receive, send)
                return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                continue
            body.extend(message.get("body", b""))
            if len(body) > self.maximum_bytes:
                response = JSONResponse({"detail": f"Request body exceeds {self.maximum_bytes} bytes."}, status_code=413)
                await response(scope, receive, send)
                return
            if not message.get("more_body", False):
                break
        delivered = False

        async def replay_receive():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.application(scope, replay_receive, send)


def create_app(settings: Settings | None = None, engine=None) -> FastAPI:
    active_settings = settings or Settings.from_env()
    db_engine = engine or make_engine(active_settings.database_url)
    session_factory = make_session_factory(db_engine)

    application = FastAPI(
        title="RISE National Resilience API",
        version=APP_VERSION,
        docs_url="/api/docs" if os.getenv("RISE_ENABLE_API_DOCS", "false").lower() == "true" else None,
        redoc_url=None,
        openapi_url=None,
    )
    application.state.settings = active_settings
    application.state.engine = db_engine
    application.state.session_factory = session_factory
    application.add_middleware(RequestBodyLimitMiddleware, maximum_bytes=MAX_SCENARIO_BYTES)
    application.add_middleware(TrustedHostMiddleware, allowed_hosts=list(active_settings.allowed_hosts))

    @application.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    def get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    def get_current_user(
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
        session: Session = Depends(get_db),
    ) -> User:
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise HTTPException(status_code=401, detail="A bearer access token is required.", headers={"WWW-Authenticate": "Bearer"})
        try:
            claims = decode_access_token(credentials.credentials, active_settings)
            user_id = UUID(claims["sub"])
        except (jwt.PyJWTError, ValueError, KeyError, TypeError):
            raise HTTPException(status_code=401, detail="Access token is invalid or expired.", headers={"WWW-Authenticate": "Bearer"})
        user = session.scalar(
            select(User)
            .options(selectinload(User.roles).selectinload(Role.permissions))
            .where(User.id == user_id)
        )
        if user is None or not user.is_active or claims.get("ver") != user.auth_version:
            raise HTTPException(status_code=401, detail="Access token is invalid or expired.", headers={"WWW-Authenticate": "Bearer"})
        return user

    def require_permission(permission: str):
        def dependency(user: User = Depends(get_current_user)) -> User:
            if user.must_change_password:
                raise HTTPException(status_code=403, detail="Password change required before using RISE.")
            if permission not in _permissions(user):
                raise HTTPException(status_code=403, detail=f"Permission required: {permission}.")
            return user
        return dependency

    @application.exception_handler(ScenarioValidationError)
    async def scenario_validation_handler(request: Request, exc: ScenarioValidationError):
        return JSONResponse(status_code=422, content={"error": "scenario_validation", "detail": str(exc)})

    def configured_threshold() -> float:
        raw = os.getenv("RISE_DISRUPTION_THRESHOLD", str(DEFAULT_DISRUPTION_THRESHOLD))
        try:
            value = float(raw)
        except (TypeError, ValueError, OverflowError) as exc:
            raise HTTPException(status_code=503, detail="RISE_DISRUPTION_THRESHOLD must be a finite number in (0, 1].") from exc
        if not math.isfinite(value) or not 0.0 < value <= 1.0:
            raise HTTPException(status_code=503, detail="RISE_DISRUPTION_THRESHOLD must be a finite number in (0, 1].")
        return value

    def builtin_scenarios() -> dict[str, tuple[Path, dict[str, Any]]]:
        result: dict[str, tuple[Path, dict[str, Any]]] = {}
        for path in sorted(EXAMPLES_DIR.glob("*.json")):
            raw = json.loads(path.read_text(encoding="utf-8"))
            parsed = parse_scenario(raw)
            if parsed.id in result:
                raise RuntimeError(f"Duplicate built-in scenario identifier: {parsed.id}")
            result[parsed.id] = (path, raw)
        return result

    @application.get("/", include_in_schema=False)
    def index():
        return FileResponse(WEB_DIR / "index.html")

    @application.get("/healthz")
    def health():
        return {"status": "ok", "app_version": APP_VERSION, "engine_version": ENGINE_VERSION}

    @application.get("/readyz")
    def readiness(session: Session = Depends(get_db)):
        try:
            session.execute(text("SELECT 1"))
            database_connected = True
            token_configured = len(active_settings.jwt_secret.encode("utf-8")) >= 32
            scenarios_ready = len(builtin_scenarios()) > 0
        except Exception:
            database_connected = False
            scenarios_ready = False
            token_configured = False
        ready = database_connected and scenarios_ready and token_configured
        payload = {
            "status": "ready" if ready else "not_ready",
            "app_version": APP_VERSION,
            "engine_version": ENGINE_VERSION,
            "database_connected": database_connected,
            "builtin_scenarios_ready": scenarios_ready,
            "jwt_secret_configured": token_configured,
        }
        return JSONResponse(payload, status_code=200 if ready else 503)

    @application.post("/api/auth/token")
    def login(command: LoginRequest, request: Request, session: Session = Depends(get_db)):
        username = command.username.strip().lower()
        user = session.scalar(
            select(User).options(selectinload(User.roles).selectinload(Role.permissions)).where(User.username == username)
        )
        now = datetime.now(timezone.utc)
        if user is not None and user.locked_until is not None:
            locked_until = _normalise_datetime(user.locked_until)
            if locked_until and locked_until > now:
                verify_password(command.password, user.password_hash)
                raise HTTPException(status_code=401, detail="Invalid username or password.")
            user.locked_until = None
            user.failed_login_attempts = 0
        valid = verify_password(command.password, user.password_hash if user else None)
        if user is None or not user.is_active or not valid:
            locked = False
            if user is not None:
                user.failed_login_attempts += 1
                if user.failed_login_attempts >= active_settings.login_max_failures:
                    user.locked_until = now + timedelta(minutes=active_settings.login_lockout_minutes)
                    locked = True
                record_event(
                    session,
                    actor_user_id=user.id,
                    action="auth.login_failed",
                    resource_type="user",
                    resource_id=str(user.id),
                    details={"locked": locked},
                )
            else:
                record_event(
                    session,
                    actor_user_id=None,
                    action="auth.login_failed",
                    resource_type="authentication",
                    details={"reason": "invalid_credentials"},
                )
            session.commit()
            raise HTTPException(status_code=401, detail="Invalid username or password.")
        user.failed_login_attempts = 0
        user.locked_until = None
        token, expires_in = create_access_token(user, active_settings)
        record_event(
            session,
            actor_user_id=user.id,
            action="auth.login",
            resource_type="user",
            resource_id=str(user.id),
            details={"username": user.username},
        )
        session.commit()
        return {
            "access_token": token,
            "token_type": "bearer",
            "expires_in": expires_in,
            "user": _user_payload(user),
        }

    @application.get("/api/auth/me")
    def me(user: User = Depends(get_current_user)):
        payload = _user_payload(user)
        payload["password_change_required"] = user.must_change_password
        return payload

    @application.post("/api/auth/change-password")
    def change_password(
        command: PasswordChangeRequest,
        user: User = Depends(get_current_user),
        session: Session = Depends(get_db),
    ):
        if not verify_password(command.current_password, user.password_hash):
            raise HTTPException(status_code=400, detail="Current password is incorrect.")
        try:
            validate_password(command.new_password)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if verify_password(command.new_password, user.password_hash):
            raise HTTPException(status_code=422, detail="Choose a password different from the current password.")
        user.password_hash = hash_password(command.new_password)
        user.must_change_password = False
        user.auth_version += 1
        user.failed_login_attempts = 0
        user.locked_until = None
        record_event(
            session,
            actor_user_id=user.id,
            action="auth.password_changed",
            resource_type="user",
            resource_id=str(user.id),
        )
        session.commit()
        return {"message": "Password changed. Sign in again with the new password."}

    @application.post("/api/auth/logout")
    def logout(user: User = Depends(get_current_user), session: Session = Depends(get_db)):
        user.auth_version += 1
        record_event(
            session,
            actor_user_id=user.id,
            action="auth.logout",
            resource_type="user",
            resource_id=str(user.id),
        )
        session.commit()
        return {"message": "All active sessions for this account have been revoked."}

    @application.get("/api/config", dependencies=[Depends(get_current_user)])
    def config(user: User = Depends(get_current_user)):
        if user.must_change_password:
            raise HTTPException(status_code=403, detail="Password change required before using RISE.")
        return {
            "app_version": APP_VERSION,
            "engine_version": ENGINE_VERSION,
            "default_disruption_threshold": configured_threshold(),
            "max_scenario_bytes": MAX_SCENARIO_BYTES,
            "authentication": "named-user",
        }

    @application.get("/api/roles")
    def list_roles(
        user: User = Depends(require_permission("roles:read")),
        session: Session = Depends(get_db),
    ):
        roles = session.scalars(select(Role).options(selectinload(Role.permissions)).order_by(Role.slug)).all()
        return {"items": [
            {
                "slug": role.slug,
                "name": role.name,
                "description": role.description,
                "permissions": sorted(permission.code for permission in role.permissions),
            }
            for role in roles
        ]}

    @application.get("/api/users")
    def list_users(
        q: str | None = Query(default=None, max_length=120),
        active: bool | None = None,
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        user: User = Depends(require_permission("users:read")),
        session: Session = Depends(get_db),
    ):
        stmt = select(User).options(selectinload(User.roles)).order_by(User.username)
        count_stmt = select(func.count(User.id))
        if active is not None:
            stmt = stmt.where(User.is_active.is_(active))
            count_stmt = count_stmt.where(User.is_active.is_(active))
        if q:
            term = f"%{q.strip()}%"
            condition = or_(User.username.ilike(term), User.email.ilike(term), User.full_name.ilike(term))
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)
        total = session.scalar(count_stmt) or 0
        items = session.scalars(stmt.limit(limit).offset(offset)).all()
        return {"items": [_user_payload(item) for item in items], "total": total, "limit": limit, "offset": offset}

    @application.post("/api/users", status_code=201)
    def create_user(
        command: UserCreateRequest,
        actor: User = Depends(require_permission("users:create")),
        session: Session = Depends(get_db),
    ):
        if session.scalar(select(User.id).where(or_(User.username == command.username, User.email == command.email))) is not None:
            raise HTTPException(status_code=409, detail="Username or email is already registered.")
        roles = _validate_roles(session, command.role_slugs)
        temporary_password = secrets.token_urlsafe(24)
        user = User(
            username=command.username,
            email=command.email,
            full_name=command.full_name.strip(),
            password_hash=hash_password(temporary_password),
            is_active=True,
            must_change_password=True,
            roles=roles,
        )
        session.add(user)
        try:
            session.flush()
            record_event(
                session,
                actor_user_id=actor.id,
                action="user.created",
                resource_type="user",
                resource_id=str(user.id),
                details={"roles": sorted(role_slugs(user))},
            )
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail="Username or email is already registered.") from exc
        return {"user": _user_payload(user), "temporary_password": temporary_password, "delivery": "shown_once"}

    @application.patch("/api/users/{user_id}/status")
    def update_user_status(
        user_id: UUID,
        command: UserStatusRequest,
        actor: User = Depends(require_permission("users:update")),
        session: Session = Depends(get_db),
    ):
        target = session.scalar(select(User).options(selectinload(User.roles)).where(User.id == user_id))
        if target is None:
            raise HTTPException(status_code=404, detail="User not found.")
        if target.id == actor.id and not command.is_active:
            raise HTTPException(status_code=409, detail="You cannot deactivate your own account.")
        _protect_last_admin(session, target, new_active=command.is_active)
        target.is_active = command.is_active
        target.auth_version += 1
        target.failed_login_attempts = 0
        target.locked_until = None
        record_event(
            session,
            actor_user_id=actor.id,
            action="user.status_changed",
            resource_type="user",
            resource_id=str(target.id),
            details={"is_active": command.is_active},
        )
        session.commit()
        return {"user": _user_payload(target)}

    @application.put("/api/users/{user_id}/roles")
    def update_user_roles(
        user_id: UUID,
        command: UserRolesRequest,
        actor: User = Depends(require_permission("users:update")),
        session: Session = Depends(get_db),
    ):
        target = session.scalar(select(User).options(selectinload(User.roles)).where(User.id == user_id))
        if target is None:
            raise HTTPException(status_code=404, detail="User not found.")
        if target.id == actor.id:
            raise HTTPException(status_code=409, detail="Use another administrator to change your own roles.")
        roles = _validate_roles(session, command.role_slugs)
        _protect_last_admin(session, target, new_active=target.is_active, new_roles=roles)
        target.roles = roles
        target.auth_version += 1
        record_event(
            session,
            actor_user_id=actor.id,
            action="user.roles_changed",
            resource_type="user",
            resource_id=str(target.id),
            details={"roles": sorted(role.slug for role in roles)},
        )
        session.commit()
        return {"user": _user_payload(target)}


    @application.post("/api/users/{user_id}/reset-password")
    async def reset_user_password(
        user_id: UUID,
        actor: User = Depends(require_permission("users:update")),
        session: Session = Depends(get_db),
    ):
        target = session.scalar(select(User).where(User.id == user_id))
        if target is None:
            raise HTTPException(status_code=404, detail="User not found.")
        if target.id == actor.id:
            raise HTTPException(status_code=409, detail="Use the password-change workflow to change your own password.")
        temporary_password = secrets.token_urlsafe(24)
        target.password_hash = hash_password(temporary_password)
        target.must_change_password = True
        target.auth_version += 1
        target.failed_login_attempts = 0
        target.locked_until = None
        record_event(
            session,
            actor_user_id=actor.id,
            action="user.password_reset",
            resource_type="user",
            resource_id=str(target.id),
            details={"must_change_password": True},
        )
        session.commit()
        return {"user": _user_payload(target), "temporary_password": temporary_password, "delivery": "shown_once"}

    @application.get("/api/scenarios", dependencies=[Depends(require_permission("simulations:run"))])
    def list_scenarios():
        items = []
        for scenario_id, (_, raw) in builtin_scenarios().items():
            scenario = parse_scenario(raw)
            items.append({
                "id": scenario_id,
                "name": scenario.name,
                "description": scenario.description,
                "horizon_days": scenario.horizon_days,
                "node_count": len(scenario.nodes),
                "dependency_count": len(scenario.dependencies),
                "event_count": len(scenario.events),
            })
        return {"items": items}

    @application.get("/api/scenarios/{scenario_id}", dependencies=[Depends(require_permission("simulations:run"))])
    def get_scenario(scenario_id: str):
        match = builtin_scenarios().get(scenario_id)
        if match is None:
            raise HTTPException(status_code=404, detail="Built-in scenario not found.")
        return {"scenario": match[1]}

    @application.post("/api/scenarios/validate", dependencies=[Depends(require_permission("simulations:run"))])
    def validate_scenario(command: SimulationCommand):
        scenario = parse_scenario(command.scenario)
        return {
            "valid": True,
            "scenario": {
                "id": scenario.id,
                "name": scenario.name,
                "horizon_days": scenario.horizon_days,
                "node_count": len(scenario.nodes),
                "dependency_count": len(scenario.dependencies),
                "event_count": len(scenario.events),
                "dependency_order": list(scenario.topological_order),
            },
        }

    @application.post("/api/simulations", dependencies=[Depends(require_permission("simulations:run"))])
    async def run_simulation(command: SimulationCommand):
        scenario = parse_scenario(command.scenario)
        threshold = command.disruption_threshold if command.disruption_threshold is not None else configured_threshold()
        return await run_in_threadpool(simulate, scenario, disruption_threshold=threshold)

    @application.post("/api/comparisons", dependencies=[Depends(require_permission("simulations:run"))])
    async def run_comparison(command: ComparisonCommand):
        baseline = parse_scenario(command.baseline)
        scenario = parse_scenario(command.scenario)
        threshold = command.disruption_threshold if command.disruption_threshold is not None else configured_threshold()
        return await run_in_threadpool(
            compare_scenarios, baseline, scenario, disruption_threshold=threshold
        )

    @application.get("/api/cases")
    def list_cases(
        q: str | None = Query(default=None, max_length=160),
        status_filter: str | None = Query(default=None, alias="status", pattern="^(open|in_progress|closed|archived)$"),
        priority: str | None = Query(default=None, pattern="^(low|normal|high|critical)$"),
        classification: str | None = Query(default=None, pattern="^(internal|restricted|confidential)$"),
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        user: User = Depends(get_current_user),
        session: Session = Depends(get_db),
    ):
        _require_case_read(user)
        stmt = select(InvestigationCase).options(
            selectinload(InvestigationCase.assigned_to), selectinload(InvestigationCase.created_by)
        )
        count_stmt = select(func.count(InvestigationCase.id))
        if "cases:read:any" not in _permissions(user):
            access = or_(
                InvestigationCase.assigned_to_user_id == user.id,
                InvestigationCase.created_by_user_id == user.id,
            )
            stmt = stmt.where(access)
            count_stmt = count_stmt.where(access)
            permitted_classifications = {"internal"}
            if "investigator" in role_slugs(user):
                permitted_classifications.add("restricted")
            classification_access = InvestigationCase.classification.in_(permitted_classifications)
            stmt = stmt.where(classification_access)
            count_stmt = count_stmt.where(classification_access)
        if status_filter:
            stmt = stmt.where(InvestigationCase.status == status_filter)
            count_stmt = count_stmt.where(InvestigationCase.status == status_filter)
        if priority:
            stmt = stmt.where(InvestigationCase.priority == priority)
            count_stmt = count_stmt.where(InvestigationCase.priority == priority)
        if classification:
            stmt = stmt.where(InvestigationCase.classification == classification)
            count_stmt = count_stmt.where(InvestigationCase.classification == classification)
        if q:
            term = f"%{q.strip()}%"
            search = or_(
                InvestigationCase.case_number.ilike(term),
                InvestigationCase.title.ilike(term),
                InvestigationCase.summary.ilike(term),
            )
            stmt = stmt.where(search)
            count_stmt = count_stmt.where(search)
        total = session.scalar(count_stmt) or 0
        cases = session.scalars(stmt.order_by(InvestigationCase.created_at.desc()).limit(limit).offset(offset)).all()
        return {"items": [_case_payload(case) for case in cases], "total": total, "limit": limit, "offset": offset}

    @application.post("/api/cases", status_code=201)
    def create_case(
        command: CaseCreateRequest,
        actor: User = Depends(require_permission("cases:create")),
        session: Session = Depends(get_db),
    ):
        if command.assigned_to_user_id is not None:
            if "cases:assign" not in _permissions(actor):
                raise HTTPException(status_code=403, detail="Permission required: cases:assign.")
            assignee = _validate_assignee(session, command.assigned_to_user_id)
        else:
            assignee = None
        if command.classification != "internal" and "cases:update:any" not in _permissions(actor):
            raise HTTPException(status_code=403, detail="Only case managers can create restricted or confidential cases.")
        case = InvestigationCase(
            case_number=f"RISE-{datetime.now(timezone.utc):%Y%m%d}-{secrets.token_hex(4).upper()}",
            title=command.title.strip(),
            summary=command.summary.strip(),
            category=command.category.strip(),
            priority=command.priority,
            classification=command.classification,
            assigned_to=assignee,
            created_by_user_id=actor.id,
        )
        session.add(case)
        session.flush()
        record_event(
            session,
            actor_user_id=actor.id,
            action="case.created",
            resource_type="investigation_case",
            resource_id=str(case.id),
            details={"case_number": case.case_number, "priority": case.priority, "classification": case.classification},
        )
        session.commit()
        return {"case": _case_payload(case)}

    @application.get("/api/cases/{case_id}")
    def get_case(
        case_id: UUID,
        user: User = Depends(get_current_user),
        session: Session = Depends(get_db),
    ):
        _require_case_read(user)
        return {"case": _case_payload(_accessible_case(session, case_id, user))}

    @application.patch("/api/cases/{case_id}")
    def update_case(
        case_id: UUID,
        command: CaseUpdateRequest,
        actor: User = Depends(get_current_user),
        session: Session = Depends(get_db),
    ):
        case = session.scalar(
            select(InvestigationCase)
            .options(selectinload(InvestigationCase.assigned_to), selectinload(InvestigationCase.created_by))
            .where(InvestigationCase.id == case_id)
        )
        _ensure_operational_account(actor)
        if case is None or not _can_update_case(case, actor):
            raise HTTPException(status_code=404, detail="Investigation case not found.")
        if case.version != command.expected_version:
            raise HTTPException(status_code=409, detail="This case was changed by another user. Reload it and retry.")
        changes = command.model_dump(exclude_unset=True, exclude={"expected_version"})
        if not changes:
            raise HTTPException(status_code=422, detail="At least one case field must be changed.")
        if "classification" in changes and changes["classification"] != "internal" and "cases:update:any" not in _permissions(actor):
            raise HTTPException(status_code=403, detail="Only case managers can set restricted or confidential classification.")
        if case.status == "archived" and changes.get("status") not in (None, "archived"):
            raise HTTPException(status_code=409, detail="Archived cases cannot be reopened.")
        if any(value is None for value in changes.values()):
            raise HTTPException(status_code=422, detail="Case fields cannot be null; omit fields you do not want to change.")
        for key, value in changes.items():
            if isinstance(value, str) and key in {"title", "summary", "category"}:
                value = value.strip()
            setattr(case, key, value)
        try:
            session.flush()
        except StaleDataError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail="This case was changed by another user. Reload it and retry.") from exc
        record_event(
            session,
            actor_user_id=actor.id,
            action="case.updated",
            resource_type="investigation_case",
            resource_id=str(case.id),
            details={"changed_fields": sorted(changes), "version": case.version},
        )
        session.commit()
        return {"case": _case_payload(case)}

    @application.post("/api/cases/{case_id}/assignment")
    def assign_case(
        case_id: UUID,
        command: AssignmentRequest,
        actor: User = Depends(require_permission("cases:assign")),
        session: Session = Depends(get_db),
    ):
        case = _accessible_case(session, case_id, actor)
        if case.version != command.expected_version:
            raise HTTPException(status_code=409, detail="This case was changed by another user. Reload it and retry.")
        assignee = _validate_assignee(session, command.assigned_to_user_id)
        previous = str(case.assigned_to_user_id) if case.assigned_to_user_id else None
        case.assigned_to = assignee
        try:
            session.flush()
        except StaleDataError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail="This case was changed by another user. Reload it and retry.") from exc
        record_event(
            session,
            actor_user_id=actor.id,
            action="case.assigned",
            resource_type="investigation_case",
            resource_id=str(case.id),
            details={"previous_assignee_user_id": previous, "assigned_to_user_id": str(assignee.id) if assignee else None},
        )
        session.commit()
        return {"case": _case_payload(case)}

    @application.get("/api/cases/{case_id}/notes")
    def list_case_notes(
        case_id: UUID,
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        user: User = Depends(get_current_user),
        session: Session = Depends(get_db),
    ):
        _require_case_note_read(user)
        case = _accessible_case(session, case_id, user)
        stmt = (
            select(CaseNote)
            .options(selectinload(CaseNote.author))
            .where(CaseNote.case_id == case.id)
            .order_by(CaseNote.created_at.desc())
        )
        total = session.scalar(select(func.count(CaseNote.id)).where(CaseNote.case_id == case.id)) or 0
        notes = session.scalars(stmt.limit(limit).offset(offset)).all()
        return {"items": [_note_payload(note) for note in notes], "total": total, "limit": limit, "offset": offset}

    @application.post("/api/cases/{case_id}/notes", status_code=201)
    def add_case_note(
        case_id: UUID,
        command: NoteCreateRequest,
        actor: User = Depends(get_current_user),
        session: Session = Depends(get_db),
    ):
        _ensure_operational_account(actor)
        permissions = _permissions(actor)
        case = _accessible_case(session, case_id, actor)
        allowed = (
            "notes:create:any" in permissions
            or (
                "notes:create:assigned" in permissions
                and (case.assigned_to_user_id == actor.id or case.created_by_user_id == actor.id)
            )
        )
        if not allowed:
            raise HTTPException(status_code=403, detail="Permission required: notes:create.")
        body = command.body.strip()
        if not body:
            raise HTTPException(status_code=422, detail="Case note cannot be empty.")
        note = CaseNote(case_id=case.id, author_user_id=actor.id, body=body)
        session.add(note)
        session.flush()
        record_event(
            session,
            actor_user_id=actor.id,
            action="case.note_added",
            resource_type="investigation_case",
            resource_id=str(case.id),
            details={"note_id": str(note.id), "body_length": len(note.body)},
        )
        session.commit()
        return {"note": _note_payload(note)}

    @application.get("/api/audit-events")
    def list_audit_events(
        resource_type: str | None = Query(default=None, max_length=48),
        resource_id: str | None = Query(default=None, max_length=80),
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        user: User = Depends(require_permission("audit:read")),
        session: Session = Depends(get_db),
    ):
        stmt = select(AuditEvent).options(selectinload(AuditEvent.actor)).order_by(AuditEvent.created_at.desc())
        count_stmt = select(func.count(AuditEvent.id))
        if resource_type:
            stmt = stmt.where(AuditEvent.resource_type == resource_type)
            count_stmt = count_stmt.where(AuditEvent.resource_type == resource_type)
        if resource_id:
            stmt = stmt.where(AuditEvent.resource_id == resource_id)
            count_stmt = count_stmt.where(AuditEvent.resource_id == resource_id)
        total = session.scalar(count_stmt) or 0
        events = session.scalars(stmt.limit(limit).offset(offset)).all()
        return {"items": [_audit_payload(event) for event in events], "total": total, "limit": limit, "offset": offset}

    application.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")
    return application


app = create_app()
