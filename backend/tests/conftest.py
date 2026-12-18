import pytest
from botocore.endpoint import Endpoint


@pytest.fixture(autouse=True)
def forbid_real_aws(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("A real AWS request was attempted during tests")

    monkeypatch.setattr(Endpoint, "make_request", blocked)
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "testing")

