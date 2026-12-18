from datetime import datetime, timedelta, timezone
from threading import Event, Thread
from dataclasses import replace

import pytest
from botocore.exceptions import ClientError
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import create_app, safe_cell
from app.settings import Settings
from app.session import Store

A = "111111111111"
B = "222222222222"
ORIGIN = "http://testserver"
REGION = "us-east-1"
SETTINGS = Settings(origin=ORIGIN, principal="arn:aws:iam::999999999999:role/Platform",
                    accounts=(A, B))


def denied():
    return ClientError({"Error": {"Code": "AccessDenied", "Message": "private"}}, "test")


class Target:
    def __init__(self, account, mode="normal"):
        self.account, self.mode = account, mode
        self.expires = datetime.now(timezone.utc) + timedelta(minutes=15)
        self.calls = []
        self.entered, self.release = Event(), Event()

    def client(self, service, region):
        return self

    def get_cost_and_usage(self, **args):
        self.calls.append(("ce", args))
        if self.mode == "denied":
            raise denied()
        if self.mode == "block":
            self.entered.set()
            assert self.release.wait(5)
        if self.mode == "empty":
            return {"ResultsByTime": []}
        if self.mode == "pages":
            token = args.get("NextPageToken")
            result = {"NextPageToken": "1"} if not token else {}
        else:
            result = {}
        result["ResultsByTime"] = [{"TimePeriod": {"Start": args["TimePeriod"]["Start"], "End": args["TimePeriod"]["End"]},
                                    "Estimated": True, "Groups": [{"Keys": ["EC2"], "Metrics": {"UnblendedCost": {"Amount": "1.23", "Unit": "USD"}}}]}]
        return result

    def describe_volumes(self, **args):
        return {"Volumes": [{"State": "available", "VolumeId": "vol-" + self.account, "Size": 10}]}

    def describe_addresses(self, **args):
        return {"Addresses": [{"AllocationId": "eipalloc-" + self.account}]}

    def describe_snapshots(self, **args):
        assert args["OwnerIds"] == ["self"]
        return {"Snapshots": [{"SnapshotId": "snap-" + self.account, "OwnerId": self.account,
                               "State": "completed", "StartTime": datetime.now(timezone.utc) - timedelta(days=100)}]}

    def describe_instances(self, **args):
        return {"Reservations": [{"Instances": [{"InstanceId": "i-" + self.account, "State": {"Name": "running"}}]}]}

    def get_metric_statistics(self, **args):
        if self.mode == "missing":
            return {"Datapoints": []}
        return {"Datapoints": [{"Timestamp": args["StartTime"] + timedelta(hours=h), "Average": 2.0} for h in range(168)]}

    def describe_budgets(self, **args):
        return {"Budgets": [{"BudgetName": "Cost", "BudgetType": "COST", "TimeUnit": "MONTHLY", "BudgetLimit": {"Amount": "10", "Unit": "USD"}}]}

    def get_anomalies(self, **args):
        return {"Anomalies": []}

    def __getattr__(self, name):
        keys = {"describe_nat_gateways": "NatGateways", "describe_load_balancers": "LoadBalancers",
                "describe_db_instances": "DBInstances", "list_tables": "TableNames",
                "list_clusters": "clusters", "list_topics": "Topics", "list_queues": "QueueUrls",
                "list_buckets": "Buckets"}
        if name in keys:
            return lambda **kwargs: {keys[name]: []}
        raise AttributeError(name)


class Adapter:
    def __init__(self, mode="normal"):
        self.mode = mode
        self.calls = []
        self.targets = {}

    def available(self):
        return True

    def connect(self, arn, external, guard):
        guard()
        self.calls.append((arn, external))
        if self.mode == "bad":
            raise HTTPException(403, "Verification failed")
        account = arn.split(":")[4]
        target = Target(account, self.mode)
        self.targets[account] = target
        return target, (REGION, "us-west-2")


def post(client, path, body=None, csrf=None, origin=ORIGIN):
    headers = {"Origin": origin}
    if csrf:
        headers["X-CSRF-Token"] = csrf
    return client.post("/api/" + path, json=body or {}, headers=headers)


def connect(client, account=A):
    start = post(client, "connect/start")
    assert start.status_code == 200
    old = client.cookies.get("cloudoptix_session")
    pending = start.json()
    assert pending["external_id"]
    template = client.get("/api/template")
    assert pending["external_id"] in template.text
    assert SETTINGS.principal in template.text
    response = post(client, "connect/verify", {"role_arn": f"arn:aws:iam::{account}:role/cloudoptix/CloudOptixReadOnly"}, pending["csrf"])
    assert response.status_code == 200
    assert client.cookies.get("cloudoptix_session") != old
    return response.json()["csrf"], old


def audit(client, csrf, **kwargs):
    return post(client, "audits", {"regions": [REGION], "consent": True, **kwargs}, csrf)


def app_with(mode="normal", **settings):
    adapter = Adapter(mode)
    return create_app(replace(SETTINGS, **settings), adapter), adapter


def test_disconnected_and_disabled():
    app, adapter = app_with()
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/connect/status").json()["state"] == "disconnected"
    assert client.get("/api/audits/current").status_code == 401
    assert client.get("/api/audits/current/export.csv").status_code == 401
    assert audit(client, "wrong").status_code == 401
    assert client.get("/api/template").status_code == 401
    assert not adapter.calls
    assert post(TestClient(create_app(SETTINGS)), "connect/start").status_code == 503


def test_origin_csrf_role_and_failure():
    app, adapter = app_with("bad")
    client = TestClient(app)
    assert post(client, "connect/start", origin="http://evil").status_code == 403
    s = post(client, "connect/start").json()
    assert post(client, "connect/verify", {"role_arn": "bad"}, s["csrf"]).status_code == 403
    arn = f"arn:aws:iam::{A}:role/cloudoptix/CloudOptixReadOnly"
    assert post(client, "connect/verify", {"role_arn": arn}, "wrong").status_code == 403
    assert not adapter.calls
    assert post(client, "connect/verify", {"role_arn": arn}, s["csrf"]).status_code == 403
    assert client.get("/api/connect/status").json()["state"] == "pending"
    assert adapter.calls[0][1] == s["external_id"]


def test_two_tenants_csv_and_cached_reads():
    app, adapter = app_with()
    ca, cb = TestClient(app), TestClient(app)
    ta, old = connect(ca, A)
    tb, _ = connect(cb, B)
    assert adapter.calls[0][1] != adapter.calls[1][1]
    assert audit(ca, ta).status_code == 200
    assert cb.get("/api/audits/current").json()["result"] is None
    assert ca.get("/api/audits/current").json()["result"]["findings"][0]["resource"] == "vol-" + A
    assert audit(cb, tb).status_code == 200
    csv_a, csv_b = ca.get("/api/audits/current/export.csv"), cb.get("/api/audits/current/export.csv")
    assert A in csv_a.text and B not in csv_a.text
    assert B in csv_b.text and A not in csv_b.text
    assert csv_a.headers["cache-control"] == "no-store, private"
    assert len(adapter.targets[A].calls) == 2
    assert audit(ca, ta).status_code == 429
    stale = TestClient(app, cookies={"cloudoptix_session": old})
    assert stale.get("/api/audits/current").status_code == 401
    assert post(ca, "connect/disconnect", csrf=ta).status_code == 200
    assert ca.get("/api/audits/current").status_code == 401
    assert cb.get("/api/audits/current").status_code == 200


@pytest.mark.parametrize("mode,expected", [("normal", 4), ("missing", 3), ("empty", 4), ("denied", 4), ("pages", 4)])
def test_audit_outcomes(mode, expected):
    app, _ = app_with(mode)
    c = TestClient(app)
    token, _ = connect(c)
    result = audit(c, token).json()
    assert len(result["findings"]) == expected
    if mode in ("empty", "denied"):
        assert result["cost"]["periods"] == []
    if mode == "denied":
        assert not result["cost"]["complete"]
    if mode == "pages":
        assert result["cost"]["periods"][0]["totals"]["USD"] == "2.46"
        assert result["ce_attempts"] == 4
    if mode == "missing":
        assert any("insufficient" in w for w in result["warnings"])


def test_consent_region_quota_and_extension():
    app, _ = app_with(ce_audit=2)
    c = TestClient(app)
    token, _ = connect(c)
    assert audit(c, token, consent=False).status_code == 403
    assert audit(c, token, regions=["evil"]).status_code == 422
    response = audit(c, token, extensions=True).json()
    assert response["ce_attempts"] == 2
    assert response["governance"]["budgets"][0]["name"] == "Cost"
    assert not response["governance"]["anomalies_complete"]
    assert any(i["kind"] == "S3 buckets" for i in response["inventory"])


def test_disconnect_inflight():
    app, adapter = app_with("block")
    c = TestClient(app)
    token, _ = connect(c)
    target = adapter.targets[A]
    results = []
    worker = Thread(target=lambda: results.append(audit(c, token)))
    worker.start()
    assert target.entered.wait(5)
    assert post(c, "connect/disconnect", csrf=token).status_code == 200
    target.release.set()
    worker.join(10)
    assert results[0].status_code == 401
    assert c.get("/api/audits/current").status_code == 401
    assert len(target.calls) == 1


def test_expiry_and_invalid_cookie():
    app, adapter = app_with()
    c = TestClient(app)
    token, _ = connect(c)
    adapter.targets[A].expires = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert audit(c, token).status_code == 401
    assert not adapter.targets[A].calls
    tampered = TestClient(app, cookies={"cloudoptix_session": "guessed"})
    assert tampered.get("/api/audits/current").status_code == 401


def test_csv_injection_and_account_global_quota():
    for value in ("=1+1", " +cmd", "-4", "@cmd", "\ttext", "\ntext"):
        assert safe_cell(value).startswith("'")
    store = Store(replace(SETTINGS, ce_account=1, ce_global=2))
    store.reserve_ce(A, 0)
    with pytest.raises(HTTPException):
        store.reserve_ce(A, 0)
    store.reserve_ce(B, 0)
    with pytest.raises(HTTPException):
        store.reserve_ce("333333333333", 0)



def test_idle_absolute_and_secure_cookie():
    app, _ = app_with(secure=True, origin="https://testserver")
    c = TestClient(app, base_url="https://testserver")
    response = post(c, "connect/start", origin="https://testserver")
    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    assert "secure" in cookie and "httponly" in cookie and "samesite=strict" in cookie
    store = app.state.store
    session = store.sessions[c.cookies.get("cloudoptix_session")]
    old_touch = session.touched
    assert c.get("/api/connect/status").json()["state"] == "pending"
    assert session.touched == old_touch
    session.touched -= SETTINGS.idle + 1
    assert c.get("/api/connect/status").json()["state"] == "disconnected"
    assert not session.active and not session.external and not session.csrf
    response = post(c, "connect/start", origin="https://testserver")
    assert response.status_code == 200
    session = store.sessions[c.cookies.get("cloudoptix_session")]
    session.born -= SETTINGS.absolute + 1
    assert c.get("/api/connect/status").json()["state"] == "disconnected"


def test_no_private_input_in_validation_error():
    app, _ = app_with()
    client = TestClient(app)
    response = post(client, "connect/verify", {"role_arn": "x" * 200})
    assert response.status_code == 422
    assert "x" * 200 not in response.text
    assert response.json()["detail"] == "Invalid request."
