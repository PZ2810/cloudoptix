from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from dataclasses import replace

import pytest
from fastapi import HTTPException
from botocore.exceptions import ClientError

from app.aws import AWS, SDK, check_trust
from app.settings import Settings


def test_retry_and_endpoint_config():
    assert SDK.retries["total_max_attempts"] == 1
    assert SDK.ignore_configured_endpoint_urls


def test_explicit_profile_and_identity(monkeypatch, tmp_path):
    path = tmp_path / "example"
    path.write_text("[pilot]\naws_access_key_id=temporary\naws_secret_access_key=example\naws_session_token=token\n",
                    encoding="utf-8-sig")
    expiry = datetime.now(timezone.utc) + timedelta(minutes=20)
    settings = Settings(origin="https://example.test", secure=True, live=True,
                        principal="arn:aws:iam::999999999999:role/Platform",
                        profile="pilot", credentials_file=str(path),
                        platform_expires=expiry.isoformat(), accounts=("111111111111",))
    adapter = AWS(settings)
    calls = []
    class STS:
        def get_caller_identity(self):
            return {"Account": "999999999999", "Arn": "arn:aws:sts::999999999999:assumed-role/Platform/session"}

        def assume_role(self, **kwargs):
            calls.append(kwargs)
            if kwargs["ExternalId"] != "expected":
                raise ClientError({"Error": {"Code": "AccessDenied"}}, "AssumeRole")
            return {"Credentials": {"AccessKeyId": "target", "SecretAccessKey": "secret",
                                    "SessionToken": "temporary", "Expiration": expiry}}
    class TargetSTS:
        def get_caller_identity(self):
            return {"Account": "111111111111", "Arn": "arn:aws:sts::111111111111:assumed-role/CloudOptixReadOnly/session"}
    def session(**kwargs):
        assert kwargs["aws_session_token"]
        role = {"Arn": "arn:aws:iam::111111111111:role/cloudoptix/CloudOptixReadOnly",
                "AssumeRolePolicyDocument": {"Version": "2012-10-17", "Statement": [
                    {"Effect": "Allow", "Principal": {"AWS": settings.principal}, "Action": "sts:AssumeRole",
                     "Condition": {"StringEquals": {"sts:ExternalId": "expected"}}}]}}
        clients = {"sts": TargetSTS(), "iam": SimpleNamespace(get_role=lambda **kw: {"Role": role}),
                   "ec2": SimpleNamespace(describe_regions=lambda **kw: {"Regions": [{"RegionName": "us-east-1"}]})}
        return SimpleNamespace(client=lambda service, **options: STS() if kwargs["aws_access_key_id"] == "temporary"
                               else clients[service])
    monkeypatch.setattr("app.aws.boto3.Session", session)
    arn = "arn:aws:iam::111111111111:role/cloudoptix/CloudOptixReadOnly"
    with pytest.raises(HTTPException):
        adapter.connect(arn, "wrong", lambda: None)
    target, regions = adapter.connect(arn, "expected", lambda: None)
    assert regions == ("us-east-1",)
    assert target.expires == expiry
    assert calls[-1]["DurationSeconds"] == 900
    monkeypatch.setattr(TargetSTS, "get_caller_identity", lambda self: {"Account": "222222222222", "Arn": "wrong"})
    with pytest.raises(HTTPException, match="identity mismatch"):
        adapter.connect(arn, "expected", lambda: None)
    assert not AWS(replace(settings, platform_expires="2000-01-01T00:00:00+00:00")).available()



def test_exact_trust_rejects_extra_principals_or_wrong_external():
    arn = "arn:aws:iam::111111111111:role/cloudoptix/CloudOptixReadOnly"
    principal = "arn:aws:iam::999999999999:role/Platform"
    statement = {"Effect": "Allow", "Principal": {"AWS": principal}, "Action": "sts:AssumeRole",
                 "Condition": {"StringEquals": {"sts:ExternalId": "expected"}}}
    role = {"Arn": arn, "AssumeRolePolicyDocument": {"Version": "2012-10-17", "Statement": [statement]}}
    check_trust(role, arn, principal, "expected")
    with pytest.raises(HTTPException):
        check_trust(role, arn, principal, "wrong")
    statement["Principal"] = {"AWS": [principal, "arn:aws:iam::123456789012:root"]}
    with pytest.raises(HTTPException):
        check_trust(role, arn, principal, "expected")
