from dataclasses import dataclass, field
from datetime import datetime, timezone
from secrets import token_urlsafe
from threading import RLock, BoundedSemaphore
from time import monotonic
from fastapi import HTTPException


@dataclass
class Session:
    sid: str = field(default_factory=lambda: token_urlsafe(32))
    external: str = field(default_factory=lambda: token_urlsafe(32))
    csrf: str = field(default_factory=lambda: token_urlsafe(32))
    born: float = field(default_factory=monotonic)
    touched: float = field(default_factory=monotonic)
    target: object = None
    account: str = ""
    regions: tuple = ()
    result: dict | None = None
    busy: bool = False
    verify_attempts: int = 0
    active: bool = True


class Store:
    def __init__(self, config):
        self.config = config
        self.lock = RLock()
        self.sessions = {}
        self.slots = BoundedSemaphore(2)
        self.ip = {}
        self.audits = {}
        self.verifications = {}
        self.daily = {}
        self.day = None
        self.total = 0

    def drop(self, session):
        with self.lock:
            self.sessions.pop(session.sid, None)
            session.active = False
            session.target = None
            session.result = None
            session.external = ""
            session.csrf = ""
            session.account = ""
            session.regions = ()

    def purge(self):
        with self.lock:
            now = monotonic()
            for s in list(self.sessions.values()):
                if (now - s.touched >= self.config.idle or now - s.born >= self.config.absolute
                        or (s.target and s.target.expires <= datetime.now(timezone.utc))):
                    self.drop(s)

    def start(self, old):
        with self.lock:
            self.purge()
            if old:
                self.drop(old)
            if len(self.sessions) >= self.config.capacity:
                raise HTTPException(429, "Session capacity reached; try later.")
            s = Session()
            self.sessions[s.sid] = s
            return s

    def get(self, sid, connected=False, touch=True):
        with self.lock:
            self.purge()
            s = self.sessions.get(sid)
            if not s or (connected and not s.target):
                raise HTTPException(401, "Session expired or disconnected.")
            if touch:
                s.touched = monotonic()
            return s

    def check(self, s):
        with self.lock:
            self.purge()
            if not s.active or self.sessions.get(s.sid) is not s:
                raise HTTPException(401, "Session expired or disconnected.")

    def rotate(self, s):
        self.check(s)
        del self.sessions[s.sid]
        s.sid = token_urlsafe(32)
        s.csrf = token_urlsafe(32)
        s.touched = monotonic()
        self.sessions[s.sid] = s

    def rate(self, ip):
        with self.lock:
            now = monotonic()
            self.ip = {key: [t for t in times if now - t < 60]
                       for key, times in self.ip.items() if any(now - t < 60 for t in times)}
            if ip not in self.ip and len(self.ip) >= 256:
                raise HTTPException(429, "Request capacity reached.")
            times = self.ip.setdefault(ip, [])
            if len(times) >= 12 or sum(map(len, self.ip.values())) >= 120:
                raise HTTPException(429, "Request rate exceeded.")
            times.append(now)

    def reserve_verification(self, session, account):
        with self.lock:
            now = monotonic()
            self.verifications = {key: [t for t in times if now - t < 60]
                                  for key, times in self.verifications.items()
                                  if any(now - t < 60 for t in times)}
            if session.verify_attempts >= 5 or (account not in self.verifications and len(self.verifications) >= 256):
                raise HTTPException(429, "Verification limit reached; start a new session later.")
            times = self.verifications.setdefault(account, [])
            if len(times) >= 3:
                raise HTTPException(429, "Account verification rate exceeded.")
            session.verify_attempts += 1
            times.append(now)

    def reserve_audit(self, account):
        with self.lock:
            now = monotonic()
            self.audits = {key: [t for t in times if now - t < 3600]
                           for key, times in self.audits.items() if any(now - t < 3600 for t in times)}
            if account not in self.audits and len(self.audits) >= 256:
                raise HTTPException(429, "Audit capacity reached.")
            times = self.audits.setdefault(account, [])
            if len(times) >= 2 or (times and now - times[-1] < self.config.cooldown):
                raise HTTPException(429, "Account audit cooldown or hourly limit reached.")
            times.append(now)

    def reserve_ce(self, account, attempts):
        with self.lock:
            day = datetime.now(timezone.utc).date()
            if day != self.day:
                self.day, self.total, self.daily = day, 0, {}
            if (attempts >= self.config.ce_audit or self.total >= self.config.ce_global
                    or self.daily.get(account, 0) >= self.config.ce_account):
                raise HTTPException(429, "Cost Explorer attempt limit reached.")
            self.total += 1
            self.daily[account] = self.daily.get(account, 0) + 1

