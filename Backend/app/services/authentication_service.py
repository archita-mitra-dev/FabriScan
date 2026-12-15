"""Maruti FabriScan - Authentication & User Administration Service.
Specification: MSIL-FS-SRS-2026-V1.0 Section 3.3, 6.3.
"""

from typing import Optional, Tuple, List
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.repositories.user import UserRepository
from app.services.audit_service import AuditService
from app.schemas.auth import LoginRequest, TokenResponse, UserCreate, UserResponse
from app.core.security import hash_password, verify_password, create_access_token
from app.core.exceptions import AuthenticationFailedException, FabriScanException
from app.core.constants import UserRole, AuditEventType
from app.utils.timestamps import now_utc
from app.core.logging import logger
from app.core.config import settings


class AuthenticationService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = UserRepository(session)
        self.audit_service = AuditService(session)

    async def authenticate(self, req: LoginRequest) -> TokenResponse:
        """Authenticates user credentials and issues a signed JWT token."""
        user = await self.repo.get_by_username(req.username)
        if not user or not user.is_active:
            raise AuthenticationFailedException("Invalid username or password")

        if not verify_password(req.password, user.password_hash):
            raise AuthenticationFailedException("Invalid username or password")

        token = create_access_token(
            user_id=str(user.user_id),
            username=user.username,
            role=user.role,
            station_scope=user.station_scope,
            supplier_code=user.supplier_code
        )

        # Audit successful login
        await self.audit_service.record_audit_event(
            event_type=AuditEventType.USER_LOGIN.value,
            action="LOGIN_SUCCESS",
            resource_type="user",
            resource_id=str(user.user_id),
            payload={"username": user.username, "role": user.role},
            user_id=user.user_id
        )

        return TokenResponse(
            access_token=token,
            token_type="bearer",
            user=UserResponse.model_validate(user)
        )

    async def register_user(self, req: UserCreate, creator_user_id: Optional[UUID] = None) -> User:
        """Registers a new user account with Argon2id password hashing."""
        existing_u = await self.repo.get_by_username(req.username)
        if existing_u:
            raise FabriScanException(f"Username '{req.username}' already registered", "USERNAME_TAKEN", 409)

        existing_e = await self.repo.get_by_email(req.email)
        if existing_e:
            raise FabriScanException(f"Email '{req.email}' already registered", "EMAIL_TAKEN", 409)

        hashed = hash_password(req.password)
        user = User(
            username=req.username,
            email=req.email,
            password_hash=hashed,
            full_name=req.full_name,
            role=req.role.value,
            supplier_code=req.supplier_code,
            station_scope=req.station_scope,
            is_active=True,
            created_at=now_utc()
        )
        created = await self.repo.create(user)

        await self.audit_service.record_audit_event(
            event_type=AuditEventType.USER_ROLE_CHANGED.value,
            action="CREATE_USER",
            resource_type="user",
            resource_id=str(created.user_id),
            payload={"username": user.username, "role": user.role},
            user_id=creator_user_id
        )
        return created

    async def seed_default_users(self) -> None:
        """Seed demo personas in development or when explicitly enabled."""
        if settings.APP_ENV != "development" and not settings.ENABLE_DEMO_ACCOUNTS:
            logger.info("Default demo accounts are disabled.")
            return

        defaults = [
            ("admin", "admin@maruti.co.in", "Admin@12345", "System IT Administrator", UserRole.SYSTEM_ADMINISTRATOR.value, None),
            ("supervisor", "supervisor@maruti.co.in", "Super@12345", "Plant QA Shift Supervisor", UserRole.PLANT_QA_SUPERVISOR.value, None),
            ("inspector", "inspector@maruti.co.in", "Insp@12345", "Line 04 QC Inspector", UserRole.LINE_QC_INSPECTOR.value, None),
            ("tata_qa", "tata_qa@tatasteel.com", "Tata@12345", "Tata Steel Vendor QA", UserRole.SUPPLIER_QA.value, "TATA_STEEL_BOKARO"),
        ]

        for username, email, pwd, name, role, supp in defaults:
            # Preserve any existing account (including an operator-changed
            # password) while filling in demo users missing from a persistent DB.
            if await self.repo.get_by_username(username) or await self.repo.get_by_email(email):
                continue
            user = User(
                username=username,
                email=email,
                password_hash=hash_password(pwd),
                full_name=name,
                role=role,
                supplier_code=supp,
                is_active=True,
                created_at=now_utc()
            )
            await self.repo.create(user)
        logger.info("Demo personas verified in database")
