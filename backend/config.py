"""Typed configuration loaded from environment / .env file."""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the ELTELI backend.

    Values are read from environment variables, or from a .env file
    located alongside the app (not committed to git). See .env.example.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ---- App ----------------------------------------------------------------
    app_env: str = Field("production", description="'production' or 'development'")
    host: str = Field("127.0.0.1", description="Bind address")
    port: int = Field(8000, description="Bind port")

    # Rate limiting
    rate_limit_per_hour: int = Field(
        5,
        description="Maximum number of form submissions per IP per hour",
    )

    # File upload limits
    max_file_size_mb: int = Field(5, description="Max size per uploaded image")
    max_files_per_submission: int = Field(5, description="Max images per submission")
    max_total_payload_mb: int = Field(30, description="Hard cap on combined payload")

    # ---- SMTP / Email -------------------------------------------------------
    # Recommended: Gmail with an App Password (not the account password).
    smtp_host: str = Field("smtp.gmail.com", description="SMTP server host")
    smtp_port: int = Field(587, description="SMTP port (587=STARTTLS, 465=SSL)")
    smtp_user: str = Field("", description="SMTP username")
    smtp_password: str = Field("", description="SMTP password / app password")
    smtp_use_tls: bool = Field(True, description="Use STARTTLS")
    mail_from: str = Field("", description="From address for outgoing mail")
    mail_from_name: str = Field("ELTELI Kontaktformular", description="From display name")
    mail_to: str = Field("", description="Recipient address (owner)")

    # ---- Telegram -----------------------------------------------------------
    telegram_bot_token: str = Field("", description="Bot token from @BotFather")
    telegram_chat_id: str = Field(
        "",
        description="Chat ID to notify (user ID or group ID). "
        "Get yours by messaging @userinfobot.",
    )

    # ---- File-based submission log -----------------------------------------
    # Always-on fallback: every submission is appended to this JSONL file and
    # attachments are stored in SUBMISSIONS_DIR. Works even when SMTP and
    # Telegram are both empty — so you never lose a submission.
    submissions_log_path: str = Field(
        "submissions.log",
        description="JSON Lines file, relative to backend CWD",
    )
    submissions_dir: str = Field(
        "submissions",
        description="Directory where image attachments are saved",
    )

    # ---- CORS ---------------------------------------------------------------
    # Comma-separated origins allowed to POST the contact form.
    # In production, nginx serves the static frontend on the same host, so
    # usually you don't need CORS at all. This is a safety net for dev use.
    cors_allow_origins: str = Field("", description="Comma-separated list")

    @property
    def notifications_enabled(self) -> bool:
        """Always True — file logging is the always-on fallback channel."""
        return True

    @property
    def email_enabled(self) -> bool:
        return bool(self.smtp_user and self.smtp_password and self.mail_to)

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

    @property
    def max_total_payload_bytes(self) -> int:
        return self.max_total_payload_mb * 1024 * 1024

    @property
    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_allow_origins.split(",")
            if origin.strip()
        ]


# Module-level singleton. Import `settings` everywhere.
settings = Settings()
