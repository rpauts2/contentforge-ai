from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    plan: str
    is_admin: int = 0
    generations_used: int = 0
    stripe_subscription_id: str = ""
    created_at: datetime | None = None


class AuthResponse(BaseModel):
    token: str
    user: UserOut


class CheckoutOut(BaseModel):
    checkout_url: str


class BillingPortalOut(BaseModel):
    portal_url: str
