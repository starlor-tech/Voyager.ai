import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional

import aiosqlite
import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field
from google.oauth2 import id_token as google_id_token
from google.auth.transport import requests as google_requests
from dotenv import load_dotenv

from currency_utils import get_currency_meta, get_inr_fx_rates

load_dotenv(override=True)

JWT_SECRET = os.getenv("JWT_SECRET_KEY", "change-this-secret-in-env")
JWT_ALGORITHM = "HS256"
REMEMBER_ME_DAYS = int(os.getenv("REMEMBER_ME_DAYS", "10"))

router = APIRouter(prefix="/auth", tags=["Authentication"])
security = HTTPBearer()


# --------------------------------------------------
# DATABASE SETUP (CALLED ONCE IN LIFESPAN)
# --------------------------------------------------

async def init_auth_tables(db_conn: aiosqlite.Connection):
    await db_conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            is_verified INTEGER DEFAULT 0,
            otp_code TEXT,
            otp_expires_at REAL,
            created_at REAL NOT NULL,
            auth_provider TEXT DEFAULT 'local',
            avatar_url TEXT,
            country TEXT DEFAULT 'India',
            currency TEXT DEFAULT 'INR'
        )
    """)
    await db_conn.execute("""
        CREATE TABLE IF NOT EXISTS user_sessions (
            refresh_token TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            email TEXT NOT NULL,
            expires_at REAL NOT NULL,
            last_active_at REAL NOT NULL
        )
    """)
    await db_conn.commit()


async def upgrade_auth_schema(db_conn: aiosqlite.Connection):
    for col_def in [
        "auth_provider TEXT DEFAULT 'local'",
        "avatar_url TEXT",
        "country TEXT DEFAULT 'India'",
        "currency TEXT DEFAULT 'INR'",
    ]:
        try:
            await db_conn.execute(f"ALTER TABLE users ADD COLUMN {col_def}")
        except Exception:
            pass
    await db_conn.commit()


# --------------------------------------------------
# TOKEN, LOCALE & PASSWORD HELPERS
# --------------------------------------------------

def create_access_token(
    user_id: str,
    email: str,
    country: str = "India",
    currency: str = "INR",
    hours: int = 1,
) -> str:
    payload = {
        "sub": user_id,
        "email": email,
        "country": country,
        "currency": currency,
        "exp": datetime.now(timezone.utc) + timedelta(hours=hours),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> Dict[str, str]:
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return {
            "user_id": payload["sub"],
            "email": payload["email"],
            "country": payload.get("country", "India"),
            "currency": payload.get("currency", "INR"),
        }
    except Exception:
        raise HTTPException(status_code=401, detail="Session expired or invalid token.")


def _build_user_locale_payload(country: str) -> dict:
    meta = get_currency_meta(country)
    rates = get_inr_fx_rates()
    rate = 1.0 if meta["currency"] == "INR" else float(rates.get(meta["currency"], 0.0118))
    return {
        "country": meta["country"],
        "currency": meta["currency"],
        "currency_symbol": meta["symbol"],
        "default_hub": meta["default_hub"],
        "fx_rate_from_inr": rate,
    }


# --------------------------------------------------
# SCHEMAS & ROUTES (/auth/signup, /verify-otp, /login, /refresh, /google, /me)
# --------------------------------------------------

class SignupRequest(BaseModel):
    user_id: str = Field(..., min_length=3, max_length=32)
    email: EmailStr
    password: str = Field(..., min_length=6)
    country: str = "India"


class VerifyOtpRequest(BaseModel):
    email: EmailStr
    otp: str


class LoginRequest(BaseModel):
    user_id: str
    password: str
    country: Optional[str] = None
    remember_me: bool = False


class RefreshRequest(BaseModel):
    refresh_token: str


class GoogleAuthRequest(BaseModel):
    credential: str
    country: Optional[str] = None


def register_auth_routes(get_db_conn):
    """Binds the shared SQLite connection to the auth router."""

    @router.post("/signup")
    async def signup(req: SignupRequest):
        from services import send_email_async

        db = get_db_conn()
        otp = f"{secrets.randbelow(900000) + 100000}"
        pw_hash = bcrypt.hashpw(req.password.encode(), bcrypt.gensalt()).decode()
        meta = get_currency_meta(req.country)

        try:
            await db.execute(
                """
                INSERT INTO users (
                    user_id, email, password_hash, is_verified, otp_code, otp_expires_at,
                    created_at, auth_provider, country, currency
                )
                VALUES (?, ?, ?, 0, ?, ?, ?, 'local', ?, ?)
                """,
                (
                    req.user_id.strip(),
                    req.email.lower(),
                    pw_hash,
                    otp,
                    time.time() + 600,
                    time.time(),
                    meta["country"],
                    meta["currency"],
                ),
            )
            await db.commit()
        except aiosqlite.IntegrityError:
            raise HTTPException(status_code=400, detail="User ID or Email already exists.")

        await send_email_async(
            to_email=req.email,
            subject="Verify Your VoyagerAI Travel Planner Account (OTP)",
            body_text=f"Hi {req.user_id},\n\nYour 6-digit verification OTP is: {otp}\nValid for 10 minutes.",
        )
        return {"message": "Account created. Check your email for the 6-digit OTP."}

    @router.post("/verify-otp")
    async def verify_otp(req: VerifyOtpRequest):
        db = get_db_conn()
        async with db.execute(
            "SELECT user_id, otp_code, otp_expires_at, is_verified, COALESCE(country, 'India') FROM users WHERE email = ?",
            (req.email.lower(),),
        ) as cursor:
            row = await cursor.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Account not found.")

        user_id, stored_otp, expires_at, is_verified, country = row
        if is_verified:
            return {"message": "Already verified. Please log in."}
        if time.time() > (expires_at or 0):
            raise HTTPException(status_code=400, detail="OTP expired.")
        if req.otp.strip() != stored_otp:
            raise HTTPException(status_code=400, detail="Incorrect OTP.")

        locale = _build_user_locale_payload(country)
        await db.execute(
            "UPDATE users SET is_verified = 1, otp_code = NULL WHERE email = ?",
            (req.email.lower(),),
        )
        await db.commit()

        token = create_access_token(
            user_id=user_id,
            email=req.email.lower(),
            country=locale["country"],
            currency=locale["currency"],
            hours=24,
        )
        return {
            "message": "Verified!",
            "access_token": token,
            "token_type": "bearer",
            "user_id": user_id,
            "email": req.email.lower(),
            **locale,
        }

    @router.post("/login")
    async def login(req: LoginRequest):
        db = get_db_conn()
        async with db.execute(
            "SELECT user_id, email, password_hash, is_verified, COALESCE(country, 'India') FROM users WHERE user_id = ?",
            (req.user_id.strip(),),
        ) as cursor:
            row = await cursor.fetchone()

        if not row:
            raise HTTPException(status_code=401, detail="Invalid user ID or password.")
        if row[2] == "GOOGLE_OAUTH_USER":
            raise HTTPException(status_code=400, detail="This account uses Google Sign-In. Please click Continue with Google.")
        if not bcrypt.checkpw(req.password.encode(), row[2].encode()):
            raise HTTPException(status_code=401, detail="Invalid user ID or password.")
        if not row[3]:
            raise HTTPException(status_code=403, detail="Please verify your OTP first.")

        user_id, email, saved_country = row[0], row[1], row[4]
        chosen_country = req.country.strip() if req.country and req.country.strip() else saved_country
        locale = _build_user_locale_payload(chosen_country)

        if locale["country"] != saved_country:
            await db.execute(
                "UPDATE users SET country = ?, currency = ? WHERE user_id = ?",
                (locale["country"], locale["currency"], user_id),
            )
            await db.commit()

        if req.remember_me:
            access_token = create_access_token(
                user_id, email, locale["country"], locale["currency"], hours=1
            )
            refresh_token = secrets.token_urlsafe(48)
            now = time.time()
            expires_at = now + (REMEMBER_ME_DAYS * 86400)
            await db.execute(
                "INSERT INTO user_sessions VALUES (?, ?, ?, ?, ?)",
                (refresh_token, user_id, email, expires_at, now),
            )
            await db.commit()
            return {
                "access_token": access_token,
                "refresh_token": refresh_token,
                "token_type": "bearer",
                "user_id": user_id,
                "email": email,
                "remember_me": True,
                **locale,
            }

        return {
            "access_token": create_access_token(
                user_id, email, locale["country"], locale["currency"], hours=24
            ),
            "refresh_token": None,
            "token_type": "bearer",
            "user_id": user_id,
            "email": email,
            "remember_me": False,
            **locale,
        }

    @router.post("/refresh")
    async def refresh_session(req: RefreshRequest):
        db = get_db_conn()
        now = time.time()
        async with db.execute(
            "SELECT user_id, email, expires_at FROM user_sessions WHERE refresh_token = ?",
            (req.refresh_token,),
        ) as cursor:
            row = await cursor.fetchone()

        if not row:
            raise HTTPException(status_code=401, detail="Invalid session. Please sign in.")

        user_id, email, expires_at = row
        if now > expires_at:
            await db.execute("DELETE FROM user_sessions WHERE refresh_token = ?", (req.refresh_token,))
            await db.commit()
            raise HTTPException(status_code=401, detail="Signed out due to inactivity.")

        async with db.execute(
            "SELECT COALESCE(country, 'India') FROM users WHERE user_id = ?",
            (user_id,),
        ) as cur:
            u_row = await cur.fetchone()
        locale = _build_user_locale_payload(u_row[0] if u_row else "India")

        new_expires = now + (REMEMBER_ME_DAYS * 86400)
        await db.execute(
            "UPDATE user_sessions SET expires_at = ?, last_active_at = ? WHERE refresh_token = ?",
            (new_expires, now, req.refresh_token),
        )
        await db.commit()
        return {
            "access_token": create_access_token(
                user_id, email, locale["country"], locale["currency"], hours=1
            ),
            "refresh_token": req.refresh_token,
            "user_id": user_id,
            "email": email,
            **locale,
        }

    @router.post("/google")
    async def login_with_google(req: GoogleAuthRequest):
        client_id = os.getenv("GOOGLE_CLIENT_ID")
        if not client_id:
            raise HTTPException(status_code=500, detail="GOOGLE_CLIENT_ID is not configured on server.")

        try:
            idinfo = google_id_token.verify_oauth2_token(
                req.credential,
                google_requests.Request(),
                client_id,
            )
        except Exception:
            raise HTTPException(status_code=401, detail="Invalid or expired Google credential.")

        email = idinfo.get("email", "").lower().strip()
        picture = idinfo.get("picture", "")
        if not email:
            raise HTTPException(status_code=400, detail="Google account did not share an email address.")

        db = get_db_conn()
        async with db.execute(
            "SELECT user_id, email, COALESCE(country, 'India') FROM users WHERE LOWER(email) = ?",
            (email,),
        ) as cur:
            row = await cur.fetchone()

        if row:
            user_id, saved_country = row[0], row[2]
            chosen_country = req.country.strip() if req.country and req.country.strip() else saved_country
            locale = _build_user_locale_payload(chosen_country)
            await db.execute(
                """
                UPDATE users
                SET is_verified = 1, avatar_url = COALESCE(?, avatar_url), country = ?, currency = ?
                WHERE user_id = ?
                """,
                (picture, locale["country"], locale["currency"], user_id),
            )
            await db.commit()
        else:
            locale = _build_user_locale_payload(req.country or "India")
            base_name = email.split("@")[0].replace(".", "_")
            user_id = f"{base_name}_{secrets.randbelow(900) + 100}"
            await db.execute(
                """
                INSERT INTO users (
                    user_id, email, password_hash, is_verified, created_at,
                    auth_provider, avatar_url, country, currency
                )
                VALUES (?, ?, 'GOOGLE_OAUTH_USER', 1, ?, 'google', ?, ?, ?)
                """,
                (user_id, email, time.time(), picture, locale["country"], locale["currency"]),
            )
            await db.commit()

        access_token = create_access_token(
            user_id=user_id,
            email=email,
            country=locale["country"],
            currency=locale["currency"],
            hours=24,
        )
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user_id": user_id,
            "email": email,
            "avatar_url": picture,
            **locale,
        }

    @router.get("/me")
    async def get_me(current_user: Dict[str, str] = Depends(get_current_user)):
        db = get_db_conn()
        async with db.execute(
            "SELECT user_id, email, avatar_url, auth_provider, COALESCE(country, 'India') FROM users WHERE user_id = ?",
            (current_user["user_id"],),
        ) as cur:
            row = await cur.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="User not found.")

        locale = _build_user_locale_payload(row[4])
        return {
            "user_id": row[0],
            "email": row[1],
            "avatar_url": row[2],
            "auth_provider": row[3] or "local",
            **locale,
        }

    return router