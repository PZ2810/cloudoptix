from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor

import boto3
from botocore.stub import Stubber, ANY
from fastapi import HTTPException

from app.audit import Audit
from app.aws import SDK
from app.session import Store
from app.settings import Settings


class StubTarget:
    def __init__(self):
        self.expires = datetime.now(timezone.utc) + timedelta(minutes=15)
        self.clients = {}
        self.stubs = {}
        self.session = boto3.Session(aws_access_key_id="test", aws_secret_access_key="test",
                                     aws_session_token="test", region_name="us-east-1")

    def client(self, service, region="us-east-1"):
        key = service, region
        if key not in self.clients:
            client = self.session.client(service, region_name=region, config=SDK)
            self.clients[key] = client
            self.stubs[key] = Stubber(client)
            self.stubs[key].activate()
        return self.clients[key]

    def stub(self, service, region="us-east-1"):
        self.client(service, region)
        return self.stubs[service, region]

    def assert_done(self):
        for stub in self.stubs.values():
            stub.assert_no_pending_responses()
            stub.deactivate()


def worker():
    store = Store(Settings())
    session = store.start(None)
    target = StubTarget()
    session.target = target
    session.account = "111111111111"
    return Audit(store, session, target, session.account), target


def test_real_sdk_metadata_model_and_pagination():
    audit, target = worker()
    for service, operation, key, params, token, token_out in [
        ("ec2", "describe_nat_gateways", "NatGateways", {"MaxResults": 100}, "NextToken", "NextToken"),
        ("elbv2", "describe_load_balancers", "LoadBalancers", {"PageSize": 100}, "Marker", "NextMarker"),
        ("rds", "describe_db_instances", "DBInstances", {"MaxRecords": 100}, "Marker", "Marker"),
        ("dynamodb", "list_tables", "TableNames", {"Limit": 100}, "ExclusiveStartTableName", "LastEvaluatedTableName"),
        ("ecs", "list_clusters", "clusterArns", {"maxResults": 100}, "nextToken", "nextToken"),
        ("eks", "list_clusters", "clusters", {"maxResults": 100}, "nextToken", "nextToken"),
        ("sns", "list_topics", "Topics", {}, "NextToken", "NextToken"),
        ("sqs", "list_queues", "QueueUrls", {"MaxResults": 100}, "NextToken", "NextToken"),
    ]:
        stub = target.stub(service)
        stub.add_response(operation, {key: [], token_out: "abc"}, params)
        stub.add_response(operation, {key: []}, {**params, token: "abc"})
    audit.extra_inventory("us-east-1")
    assert len(audit.inventory) == 8
    assert all(row["complete"] and row["count"] == 0 for row in audit.inventory)
    assert audit.calls == 16
    target.assert_done()


def test_real_sdk_ce_pagination_and_throttling_attempt():
    audit, target = worker()
    stub = target.stub("ce")
    expected = {"TimePeriod": ANY, "Granularity": "MONTHLY", "Metrics": ["UnblendedCost"],
                "GroupBy": [{"Type": "DIMENSION", "Key": "SERVICE"}]}
    stub.add_response("get_cost_and_usage", {"ResultsByTime": [], "NextPageToken": "next"}, expected)
    stub.add_client_error("get_cost_and_usage", service_error_code="ThrottlingException",
                          expected_params={**expected, "NextPageToken": "next"})
    result = audit.cost("SERVICE", 6)
    assert result["complete"] is False
    assert result["periods"] == []
    assert audit.attempts == 2
    target.assert_done()


def test_real_sdk_budgets_anomaly_and_s3_models():
    audit, target = worker()
    target.stub("budgets").add_response("describe_budgets", {"Budgets": []},
                                         {"AccountId": "111111111111", "MaxResults": 100})
    target.stub("ce").add_response("get_anomalies", {"Anomalies": []},
                                  {"DateInterval": ANY, "MaxResults": 100})
    assert audit.governance()["anomalies_complete"]
    target.stub("s3").add_response("list_buckets", {"Buckets": [], "ContinuationToken": "next"},
                                  {"MaxBuckets": 100})
    target.stub("s3").add_response("list_buckets", {"Buckets": []},
                                  {"MaxBuckets": 100, "ContinuationToken": "next"})
    assert audit.pages("s3", "us-east-1", "list_buckets", "Buckets", "ContinuationToken",
                       MaxBuckets=100) == ([], True)
    target.assert_done()


def test_concurrent_reservations_are_atomic():
    store = Store(Settings(ce_account=10, ce_global=5))
    def reserve(_):
        try:
            store.reserve_ce("111111111111", 0)
            return True
        except HTTPException:
            return False
    with ThreadPoolExecutor(max_workers=10) as pool:
        assert sum(pool.map(reserve, range(20))) == 5
    assert store.total == 5

