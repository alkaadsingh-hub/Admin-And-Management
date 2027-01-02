import hashlib
import hmac
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from core.database import password_resets_collection, users_collection
from core.email_service import send_otp_email
from core.security import create_access_token, hash_password, verify_password
from modules.auth.schemas import (
    ForgotPasswordRequest,
    ResetPasswordRequest,
    VerifyOTPRequest,
)


logger = logging.getLogger("uvicorn.error")


def _find_user_by_email(email: str):
    user = users_collection.find_one({"email": email})
    if user is not None:
        return user
    return users_collection.find_one(
        {"email": {"$regex": f"^{re.escape(email)}$", "$options": "i"}}
    )


def hash_reset_value(value: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{value}".encode()).hexdigest()


def login_user(username: str, password: str) -> dict:
    user = users_collection.find_one({"email": username})

    if not user or not verify_password(password, user["password"]):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    token = create_access_token({"sub": user["email"]})

    return {
        "access_token": token,
        "token_type": "bearer",
        "role": user["role"]
    }


def request_password_reset(data: ForgotPasswordRequest) -> dict:
    email = data.email.strip().lower()
    user = _find_user_by_email(email)

    # Use the same response whether the account exists or not.
    response = {
        "message": "If an account exists for this email, an OTP has been sent."
    }

    if user is None:
        logger.warning("Password reset skipped: no user found for %s", email)
        return response

    otp = f"{secrets.randbelow(1000000):06d}"
    salt = secrets.token_hex(16)
    otp_hash = hash_reset_value(otp, salt)
    now = datetime.now(timezone.utc)

    password_resets_collection.update_one(
        {"email": email},
        {
            "$set": {
                "email": email,
                "otp_hash": otp_hash,
                "salt": salt,
                "attempts": 0,
                "verified": False,
                "expires_at": now + timedelta(minutes=5)
            },
            "$unset": {
                "reset_token_hash": "",
                "reset_expires_at": ""
            }
        },
        upsert=True
    )

    try:
        send_otp_email(email, otp)
    except Exception:
        logger.exception("Failed to send OTP email to %s", email)
        password_resets_collection.delete_one({"email": email})
        raise HTTPException(
            status_code=503,
            detail="Unable to send OTP email. Please try again later."
        )

    logger.info("OTP email sent successfully to %s", email)
    return response


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def verify_otp(data: VerifyOTPRequest) -> dict:
    email = data.email.strip().lower()
    otp = data.otp

    reset_data = password_resets_collection.find_one({"email": email})

    if (
        reset_data is None
        or reset_data.get("verified")
        or "otp_hash" not in reset_data
        or "salt" not in reset_data
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired OTP"
        )

    now = datetime.now(timezone.utc)

    if _ensure_utc(reset_data["expires_at"]) <= now:
        raise HTTPException(
            status_code=400,
            detail="OTP has expired"
        )

    if reset_data.get("attempts", 0) >= 5:
        raise HTTPException(
            status_code=429,
            detail="Too many incorrect attempts. Request a new OTP."
        )

    entered_hash = hash_reset_value(otp, reset_data["salt"])

    if not hmac.compare_digest(entered_hash, reset_data["otp_hash"]):
        password_resets_collection.update_one(
            {"_id": reset_data["_id"]},
            {"$inc": {"attempts": 1}}
        )
        raise HTTPException(
            status_code=400,
            detail="Invalid OTP"
        )

    reset_token = secrets.token_urlsafe(32)
    token_salt = secrets.token_hex(16)
    token_hash = hash_reset_value(reset_token, token_salt)
    reset_expiry = now + timedelta(minutes=10)

    password_resets_collection.update_one(
        {"_id": reset_data["_id"]},
        {
            "$set": {
                "verified": True,
                "reset_token_hash": token_hash,
                "reset_token_salt": token_salt,
                "expires_at": reset_expiry
            },
            "$unset": {
                "otp_hash": "",
                "salt": ""
            }
        }
    )

    return {
        "message": "OTP verified successfully",
        "reset_token": reset_token
    }


def reset_password(data: ResetPasswordRequest) -> dict:
    email = data.email.strip().lower()
    reset_token = data.reset_token

    reset_data = password_resets_collection.find_one(
        {"email": email, "verified": True}
    )

    if (
        reset_data is None
        or "reset_token_hash" not in reset_data
        or "reset_token_salt" not in reset_data
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired reset token"
        )

    now = datetime.now(timezone.utc)

    if _ensure_utc(reset_data["expires_at"]) <= now:
        raise HTTPException(
            status_code=400,
            detail="Reset token has expired"
        )

    entered_hash = hash_reset_value(reset_token, reset_data["reset_token_salt"])

    if not hmac.compare_digest(entered_hash, reset_data["reset_token_hash"]):
        raise HTTPException(
            status_code=400,
            detail="Invalid reset token"
        )

    new_hashed_password = hash_password(data.new_password)

    user = _find_user_by_email(email)
    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    consumed = password_resets_collection.find_one_and_delete(
        {
            "_id": reset_data["_id"],
            "verified": True,
            "reset_token_hash": entered_hash,
            "expires_at": {"$gt": now}
        }
    )

    if consumed is None:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired reset token"
        )

    result = users_collection.update_one(
        {"_id": user["_id"]},
        {"$set": {"password": new_hashed_password}}
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    return {
        "message": "Password reset successfully. Please login with your new password."
    }
