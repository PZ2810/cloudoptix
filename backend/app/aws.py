from datetime import datetime, timezone
import boto3
import configparser
import json
from urllib.parse import unquote
from pathlib import Path
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException

from .settings import ROLE

SDK = Config(connect_timeout=3, read_timeout=6, retries={"total_max_attempts": 1},
             ignore_configured_endpoint_urls=True)
AWS_ERRORS = (BotoCoreError, ClientError)


def check_trust(role, arn, principal, external):
    # IAM returns a decoded policy through Boto3; accept the documented encoded shape too.
    policy = role.get("AssumeRolePolicyDocument")
    if isinstance(policy, str):
        try:
            policy = json.loads(unquote(policy))
        except ValueError:
            policy = None
    if role.get("Arn") != arn or not isinstance(policy, dict):
        raise HTTPException(403, "Customer role trust could not be verified.")
    statements = policy.get("Statement")
    if not isinstance(statements, list) or len(statements) != 1 or not isinstance(statements[0], dict):
        raise HTTPException(403, "Customer role must use the exact generated trust policy.")
    actual = {key: value for key, value in statements[0].items() if key != "Sid"}
    expected = {"Effect": "Allow", "Principal": {"AWS": principal}, "Action": "sts:AssumeRole",
                "Condition": {"StringEquals": {"sts:ExternalId": external}}}
    if policy.get("Version") != "2012-10-17" or actual != expected:
        raise HTTPException(403, "Customer role must use the exact generated trust policy.")


class Target:
    def __init__(self, credentials, expires):
        self.expires = expires
        self.clients = {}
        self.session = boto3.Session(
            aws_access_key_id=credentials["AccessKeyId"],
            aws_secret_access_key=credentials["SecretAccessKey"],
            aws_session_token=credentials["SessionToken"],
            region_name="us-east-1",
        )

    def client(self, service, region="us-east-1"):
        key = (service, region)
        if key not in self.clients:
            self.clients[key] = self.session.client(service, region_name=region, config=SDK)
        return self.clients[key]


class AWS:
    def __init__(self, settings):
        self.settings = settings

    def available(self):
        return self.settings.enabled()

    def connect(self, arn, external, guard):
        if not self.available():
            raise HTTPException(503, "Live connection is disabled or platform identity expired.")
        match = ROLE.fullmatch(arn)
        if not match or match[1] not in self.settings.accounts:
            raise HTTPException(403, "Role or account is outside the pilot allowlist.")
        try:
            # Explicit profile and frozen temporary credentials. Never use the default client.
            profile = configparser.ConfigParser(interpolation=None)
            try:
                profile.read(Path(self.settings.credentials_file), encoding="utf-8-sig")
                creds = profile[self.settings.profile]
                access = creds["aws_access_key_id"]
                secret = creds["aws_secret_access_key"]
                token = creds["aws_session_token"]
            except (KeyError, OSError, configparser.Error):
                raise HTTPException(503, "Explicit temporary platform profile unavailable.") from None
            if not all((access, secret, token)):
                raise HTTPException(503, "Temporary platform identity required.")
            platform = boto3.Session(aws_access_key_id=access, aws_secret_access_key=secret,
                                     aws_session_token=token, region_name="us-east-1")
            sts = platform.client("sts", region_name="us-east-1", config=SDK)
            guard()
            identity = sts.get_caller_identity()
            account = self.settings.principal.split(":")[4]
            name = self.settings.principal.rsplit("/", 1)[-1]
            expected = f"arn:aws:sts::{account}:assumed-role/{name}/"
            if identity["Account"] != account or not identity["Arn"].startswith(expected):
                raise HTTPException(503, "Platform identity mismatch.")
            guard()
            response = sts.assume_role(RoleArn=arn, RoleSessionName="CloudOptixSession",
                                       ExternalId=external, DurationSeconds=900)
            credentials = response["Credentials"]
            target = Target(credentials, min(credentials["Expiration"], self.settings.platform_deadline()))
            guard()
            actual = target.client("sts").get_caller_identity()
            expected = f"arn:aws:sts::{match[1]}:assumed-role/CloudOptixReadOnly/"
            if actual["Account"] != match[1] or not actual["Arn"].startswith(expected):
                raise HTTPException(403, "Assumed identity mismatch.")
            if target.expires <= datetime.now(timezone.utc):
                raise HTTPException(503, "Temporary credentials expired.")
            guard()
            role = target.client("iam").get_role(RoleName="CloudOptixReadOnly")["Role"]
            check_trust(role, arn, self.settings.principal, external)
            guard()
            regions = target.client("ec2").describe_regions(AllRegions=False)["Regions"]
            return target, tuple(sorted({r["RegionName"] for r in regions}))
        except AWS_ERRORS:
            raise HTTPException(403, "AWS verification failed. Check role trust, external ID and permissions.") from None

