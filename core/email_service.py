import os
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _open_smtp_connection(smtp_server: str, smtp_port: int, context: ssl.SSLContext):
    if smtp_port == 465:
        server = smtplib.SMTP_SSL(smtp_server, smtp_port, timeout=15, context=context)
        server.ehlo()
        return server

    server = smtplib.SMTP(smtp_server, smtp_port, timeout=15)
    server.ehlo()
    server.starttls(context=context)
    server.ehlo()
    return server


def _send_email(receiver_email: str, subject: str, body: str):
    smtp_server = (os.getenv("SMTP_SERVER") or "").strip()
    smtp_port_raw = (os.getenv("SMTP_PORT") or "587").strip()
    sender_email = (os.getenv("SMTP_EMAIL") or "").strip()
    sender_password = (os.getenv("SMTP_PASSWORD") or "").strip()

    if not all([smtp_server, sender_email, sender_password]):
        raise ValueError("SMTP settings are missing from .env")

    try:
        smtp_port = int(smtp_port_raw)
    except ValueError as exc:
        raise ValueError(f"Invalid SMTP_PORT value: {smtp_port_raw!r}") from exc

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender_email
    message["To"] = receiver_email
    message.set_content(body)

    context = ssl.create_default_context()

    try:
        with _open_smtp_connection(smtp_server, smtp_port, context) as server:
            server.login(sender_email, sender_password)
            server.send_message(message)
    except smtplib.SMTPServerDisconnected:
        with _open_smtp_connection(smtp_server, smtp_port, context) as server:
            auth_methods = server.esmtp_features.get("auth", "").upper().split()
            if "LOGIN" not in auth_methods:
                raise
            server.esmtp_features["auth"] = "LOGIN"
            server.login(sender_email, sender_password)
            server.send_message(message)


def send_otp_email(receiver_email: str, otp: str):
    body = f"""
Hello,

Your OTP for resetting your password is:

{otp}

This OTP is valid for 5 minutes.

If you did not request a password reset, please ignore this email.

Regards,
Support Team
"""
    _send_email(receiver_email, "Password Reset OTP", body)


def send_welcome_email(receiver_email: str, name: str, default_password: str):
    body = f"""
Hello {name},

Your account has been created by the administrator.

Login Email: {receiver_email}
Default Password: {default_password}

This is your default password. Please log in and change it to a new password using the change-password option.

Regards,
Support Team
"""
    _send_email(receiver_email, "Your Account Has Been Created", body)
