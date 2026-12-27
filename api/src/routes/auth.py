import os
import jwt
import bcrypt
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException
from dotenv import load_dotenv

load_dotenv()

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db import execute_query, execute_write
from models.auth import RegisterRequest, LoginRequest, AuthResponse

router = APIRouter(prefix="/auth", tags=["auth"])

JWT_SECRET      = os.getenv("JWT_SECRET")
JWT_EXPIRY_HOURS = int(os.getenv("JWT_EXPIRY_HOURS", "24"))


def _create_token(user_id: str, tenant_id: str, email: str, role: str) -> str:
    """
    Creates a signed JWT token containing the user's identity.

    The token payload (the data inside) contains:
        - user_id and tenant_id: used to identify who is making the request
        - exp: expiry timestamp — jwt library rejects expired tokens automatically

    The token is signed with JWT_SECRET using HS256 algorithm.
    Anyone can read the payload (it's base64 encoded, not encrypted).
    But nobody can forge a valid signature without knowing the secret.
    """
    payload = {
        "user_id":   user_id,
        "tenant_id": tenant_id,
        "email":     email,
        "role":      role,
        "exp":       datetime.utcnow() + timedelta(hours=JWT_EXPIRY_HOURS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


@router.post("/register", response_model=AuthResponse)
def register(body: RegisterRequest):
    """
    Creates a new tenant and admin user.
    Returns a JWT token so the user is immediately logged in.
    """
    # Check if email is already registered
    existing = execute_query(
        "SELECT id FROM users WHERE email = %s",
        (body.email,)
    )
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    # Hash the password — never store plain text passwords
    # bcrypt.hashpw takes bytes, so we encode the string first
    password_hash = bcrypt.hashpw(
        body.password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    # Create tenant
    tenant = execute_write(
        "INSERT INTO tenants (name) VALUES (%s) RETURNING id",
        (body.business_name,)
    )
    tenant_id = str(tenant[0]["id"])

    # Create admin user
    user = execute_write(
        """
        INSERT INTO users (tenant_id, email, password_hash, role)
        VALUES (%s, %s, %s, 'admin')
        RETURNING id
        """,
        (tenant_id, body.email, password_hash)
    )
    user_id = str(user[0]["id"])

    token = _create_token(user_id, tenant_id, body.email, "admin")

    return AuthResponse(
        token=token,
        tenant_id=tenant_id,
        user_id=user_id,
        email=body.email,
        role="admin"
    )


@router.post("/login", response_model=AuthResponse)
def login(body: LoginRequest):
    """
    Verifies email + password and returns a JWT token.
    """
    users = execute_query(
        "SELECT id, tenant_id, email, password_hash, role FROM users WHERE email = %s",
        (body.email,)
    )
    if not users:
        # Return same error for wrong email and wrong password
        # This prevents attackers from knowing which one is wrong
        raise HTTPException(status_code=401, detail="Invalid email or password")

    user = users[0]

    # bcrypt.checkpw compares the plain password against the stored hash
    password_matches = bcrypt.checkpw(
        body.password.encode("utf-8"),
        user["password_hash"].encode("utf-8")
    )
    if not password_matches:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = _create_token(
        str(user["id"]),
        str(user["tenant_id"]),
        user["email"],
        user["role"]
    )

    return AuthResponse(
        token=token,
        tenant_id=str(user["tenant_id"]),
        user_id=str(user["id"]),
        email=user["email"],
        role=user["role"]
    )
