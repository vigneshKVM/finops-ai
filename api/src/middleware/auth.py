import os
import jwt
from fastapi import HTTPException, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv

load_dotenv()

JWT_SECRET = os.getenv("JWT_SECRET")

# HTTPBearer tells FastAPI to look for "Authorization: Bearer <token>" header
security = HTTPBearer()


def get_current_user(credentials: HTTPAuthorizationCredentials = Security(security)) -> dict:
    """
    FastAPI dependency — verifies the JWT and returns the decoded payload.

    How dependencies work in FastAPI:
        In Express you write middleware that calls next().
        In FastAPI you write a function and declare it as a Depends() parameter.
        FastAPI calls it automatically before your route handler runs.

        Example usage in a route:
            @router.get("/jobs")
            def list_jobs(user = Depends(get_current_user)):
                tenant_id = user["tenant_id"]

    Raises HTTPException(401) if the token is missing, expired, or invalid.
    """
    token = credentials.credentials

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
