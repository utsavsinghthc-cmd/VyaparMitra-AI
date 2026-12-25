import os
import smtplib
import ssl
from email.message import EmailMessage


class OTPConfigurationError(ValueError):
    pass


class OTPDeliveryError(RuntimeError):
    pass


def _smtp_settings():
    required = {
        "SMTP_HOST": os.getenv("SMTP_HOST", "").strip(),
        "SMTP_USERNAME": os.getenv("SMTP_USERNAME", "").strip(),
        "SMTP_PASSWORD": os.getenv("SMTP_PASSWORD", ""),
        "SMTP_FROM_EMAIL": os.getenv("SMTP_FROM_EMAIL", "").strip(),
    }
    missing = [key for key, value in required.items() if not value]
    if missing:
        raise OTPConfigurationError(
            "Email OTP delivery is not configured. Set: "
            + ", ".join(missing)
            + "."
        )

    try:
        port = int(os.getenv("SMTP_PORT", "587"))
    except ValueError as exc:
        raise OTPConfigurationError("SMTP_PORT must be a valid port number.") from exc
    if not 1 <= port <= 65535:
        raise OTPConfigurationError("SMTP_PORT must be between 1 and 65535.")

    use_ssl = os.getenv("SMTP_USE_SSL", "false").strip().lower()
    if use_ssl not in {"true", "false", "1", "0", "yes", "no"}:
        raise OTPConfigurationError("SMTP_USE_SSL must be true or false.")

    return {
        "host": required["SMTP_HOST"],
        "port": port,
        "username": required["SMTP_USERNAME"],
        "password": required["SMTP_PASSWORD"],
        "from_email": required["SMTP_FROM_EMAIL"],
        "use_ssl": use_ssl in {"true", "1", "yes"},
    }


def validate_otp_configuration(secret_key) -> None:
    _smtp_settings()
    key = (
        secret_key if isinstance(secret_key, bytes)
        else str(secret_key or "").encode("utf-8")
    )
    if (len(key) < 32 or key == b"local-dev-key-change-in-production"
            or b"replace-with" in key.lower()):
        raise OTPConfigurationError(
            "Set FLASK_SECRET_KEY to a unique random value of at least 32 characters "
            "before enabling email verification."
        )


def send_registration_otp(recipient: str, otp: str, ttl_seconds: int = 300) -> None:
    settings = _smtp_settings()
    message = EmailMessage()
    message["Subject"] = "Your VyaparMitra verification code"
    message["From"] = settings["from_email"]
    message["To"] = recipient
    expiry_minutes = max(1, (ttl_seconds + 59) // 60)
    message.set_content(
        "Use this code to verify your VyaparMitra account: "
        f"{otp}\n\nThe code expires in {expiry_minutes} minute(s). "
        "Do not share it with anyone."
    )

    try:
        if settings["use_ssl"]:
            with smtplib.SMTP_SSL(
                settings["host"], settings["port"],
                timeout=10, context=ssl.create_default_context(),
            ) as smtp:
                smtp.login(settings["username"], settings["password"])
                smtp.send_message(message)
        else:
            with smtplib.SMTP(settings["host"], settings["port"], timeout=10) as smtp:
                smtp.ehlo()
                smtp.starttls(context=ssl.create_default_context())
                smtp.ehlo()
                smtp.login(settings["username"], settings["password"])
                smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise OTPDeliveryError(
            "The verification email could not be delivered. Check SMTP settings."
        ) from exc
