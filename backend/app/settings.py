from dataclasses import dataclass
import os
import re
from datetime import datetime, timezone

ROLE = re.compile(r"arn:aws:iam::([0-9]{12}):role/cloudoptix/CloudOptixReadOnly")
PRINCIPAL = re.compile(r"arn:aws:iam::([0-9]{12}):role/[A-Za-z0-9+=,.@_/-]{1,512}")


@dataclass(frozen=True)
class Settings:
    origin: str = "http://localhost:5173"
    secure: bool = False
    live: bool = False
    principal: str = ""
    profile: str = ""
    credentials_file: str = ""
    platform_expires: str = ""
    accounts: tuple[str, ...] = ()
    idle: int = 900
    absolute: int = 3600
    capacity: int = 64
    cooldown: int = 900
    ce_audit: int = 5
    ce_account: int = 10
    ce_global: int = 50

    @classmethod
    def from_env(cls):
        def limit(name, maximum):
            value = int(os.getenv(name, str(maximum)))
            if not 1 <= value <= maximum:
                raise ValueError(f"{name} must be between 1 and {maximum}")
            return value
        return cls(
            origin=os.getenv("APP_ORIGIN", "http://localhost:5173"),
            secure=os.getenv("SECURE_COOKIE", "false") == "true",
            live=os.getenv("LIVE_AWS_ENABLED", "false") == "true",
            principal=os.getenv("PLATFORM_PRINCIPAL_ARN", ""),
            profile=os.getenv("PLATFORM_PROFILE", ""),
            credentials_file=os.getenv("PLATFORM_CREDENTIALS_FILE", ""),
            platform_expires=os.getenv("PLATFORM_EXPIRES_AT", ""),
            accounts=tuple(a.strip() for a in os.getenv("PILOT_ACCOUNTS", "").split(",") if a.strip()),
            capacity=limit("SESSION_CAPACITY", 64),
            idle=limit("IDLE_TTL_SECONDS", 900),
            absolute=limit("ABSOLUTE_TTL_SECONDS", 3600),
            ce_audit=limit("CE_ATTEMPTS_PER_AUDIT", 5),
            ce_account=limit("CE_ATTEMPTS_PER_ACCOUNT_DAY", 10),
            ce_global=limit("CE_ATTEMPTS_GLOBAL_DAY", 50),
        )

    def platform_deadline(self):
        try:
            expiry = datetime.fromisoformat(self.platform_expires)
            if expiry.tzinfo is not None:
                return expiry.astimezone(timezone.utc)
        except ValueError:
            pass
        return datetime.min.replace(tzinfo=timezone.utc)

    def enabled(self):
        return bool(self.live and self.secure and self.origin.startswith("https://")
                    and PRINCIPAL.fullmatch(self.principal) and self.profile
                    and self.credentials_file and self.accounts and all(re.fullmatch(r"[0-9]{12}", a) for a in self.accounts)
                    and self.platform_deadline() > datetime.now(timezone.utc))

