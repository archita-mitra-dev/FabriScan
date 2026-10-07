"""Maruti FabriScan - Security, Authentication & Role-Based Access Control.
Implements Argon2id password hashing, JWT generation/validation, and RBAC enforcement.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, List
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.core.config import settings
from app.core.constants import UserRole
from app.core.exceptions import AuthenticationFailedException, UnauthorizedOperationException

# Argon2id password hasher instance
_password_hasher = PasswordHasher()

# HTTP Bearer scheme for Swagger / OpenAPI
http_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Hashes a password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plain password against an Argon2id hash."""
    try:
        return _password_hasher.verify(hashed_password, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def create_access_token(
    user_id: str,
    username: str,
    role: str,
    station_scope: Optional[str] = None,
    supplier_code: Optional[str] = None,
    expires_delta: Optional[timedelta] = None
) -> str:
    """Creates a signed JWT access token with role and scope claims."""
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)

    payload: Dict[str, Any] = {
        "sub": user_id,
        "username": username,
        "role": role,
        "station_scope": station_scope,
        "supplier_code": supplier_code,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp())
    }

    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decodes and validates a JWT access token."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM]
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "TOKEN_EXPIRED", "message": "Access token has expired"}
        )
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_TOKEN", "message": "Could not validate credentials"}
        )


class AuthenticatedUser:
    """Represents the authenticated principal from a validated JWT."""
    def __init__(self, payload: Dict[str, Any]):
        self.user_id: str = payload["sub"]
        self.username: str = payload["username"]
        self.role: str = payload["role"]
        self.station_scope: Optional[str] = payload.get("station_scope")
        self.supplier_code: Optional[str] = payload.get("supplier_code")

    def has_role(self, *roles: UserRole) -> bool:
        allowed = {r.value if isinstance(r, UserRole) else str(r) for r in roles}
        return self.role in allowed or self.role == UserRole.SYSTEM_ADMINISTRATOR.value


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(http_bearer)
) -> AuthenticatedUser:
    """Dependency extracting the authenticated user from the Authorization header."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "NOT_AUTHENTICATED", "message": "Authentication credentials were not provided"}
        )
    payload = decode_access_token(credentials.credentials)
    return AuthenticatedUser(payload)


def require_roles(*allowed_roles: UserRole):
    """Factory dependency enforcing RBAC permissions."""
    async def role_checker(current_user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        # Administrators have universal bypass
        if current_user.role == UserRole.SYSTEM_ADMINISTRATOR.value:
            return current_user

        role_strings = [r.value for r in allowed_roles]
        if current_user.role not in role_strings:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "FORBIDDEN_INSUFFICIENT_ROLE",
                    "message": f"Operation requires one of roles: {role_strings}",
                    "current_role": current_user.role
                }
            )
        return current_user
    return role_checker


# Convenient pre-configured role dependencies
require_admin = require_roles(UserRole.SYSTEM_ADMINISTRATOR)
require_supervisor = require_roles(UserRole.PLANT_QA_SUPERVISOR)
require_inspector_or_above = require_roles(UserRole.LINE_QC_INSPECTOR, UserRole.PLANT_QA_SUPERVISOR)
require_supplier_qa = require_roles(UserRole.SUPPLIER_QA)
