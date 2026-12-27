from pydantic import BaseModel, EmailStr


# Pydantic BaseModel is like a Zod schema in TypeScript.
# You define the fields and their types.
# FastAPI reads these and automatically validates incoming request bodies.
# If a required field is missing or has the wrong type, FastAPI returns a 422 error.

class RegisterRequest(BaseModel):
    business_name: str
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class AuthResponse(BaseModel):
    token: str
    tenant_id: str
    user_id: str
    email: str
    role: str
