from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm

from modules.auth import service
from modules.auth.schemas import (
    ForgotPasswordRequest,
    ResetPasswordRequest,
    VerifyOTPRequest,
)

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login")
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    return service.login_user(form_data.username, form_data.password)


@router.post("/forgot-password")
def forgot_password(data: ForgotPasswordRequest):
    return service.request_password_reset(data)


@router.post("/verify-otp")
def verify_otp(data: VerifyOTPRequest):
    return service.verify_otp(data)


@router.post("/reset-password")
def reset_password(data: ResetPasswordRequest):
    return service.reset_password(data)
