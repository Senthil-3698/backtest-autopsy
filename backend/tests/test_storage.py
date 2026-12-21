import io

import pytest
from fastapi.testclient import TestClient

from backtest_autopsy.storage import LocalStorage, S3Storage, StorageError

TRADES = b"entry_time,exit_time,symbol,side,quantity,entry_price,exit_price\n" + b"".join(
    f"2024-01-{d:02d},2024-01-{d + 1:02d},AAA,long,10,100,{100 + (d % 3) - 1}\n".encode() for d in range(1, 28)
)


class FakeS3:
    """Minimal in-memory stand-in for the boto3 S3 client calls we use."""

    def __init__(self):
        self.objects: dict[tuple[str, str], bytes] = {}
        self.put_kwargs: list[dict] = []

    def put_object(self, Bucket, Key, Body, **kw):  # noqa: N803 - boto3 casing
        self.objects[(Bucket, Key)] = Body
        self.put_kwargs.append(kw)

    def get_object(self, Bucket, Key):  # noqa: N803
        if (Bucket, Key) not in self.objects:
            raise KeyError(Key)
        return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}

    def delete_object(self, Bucket, Key):  # noqa: N803
        self.objects.pop((Bucket, Key), None)


def test_local_storage_roundtrip_and_legacy_absolute_paths(tmp_path):
    st = LocalStorage(tmp_path / "uploads")
    st.put("a.csv", b"x")
    assert st.get("a.csv") == b"x"
    # rows written before the storage layer stored absolute paths inside the upload dir
    assert st.get(str((tmp_path / "uploads" / "a.csv").resolve())) == b"x"
    st.delete("a.csv")
    st.delete("a.csv")  # idempotent
    with pytest.raises(StorageError):
        st.get("a.csv")


def test_local_storage_refuses_keys_outside_base(tmp_path):
    st = LocalStorage(tmp_path / "uploads")
    (tmp_path / "secret.txt").write_bytes(b"s")
    for key in ("../secret.txt", str(tmp_path / "secret.txt")):
        with pytest.raises(StorageError):
            st.get(key)


def test_s3_storage_prefix_encryption_and_key_validation():
    fake = FakeS3()
    st = S3Storage("bucket", "uploads/", client=fake)
    st.put("a.csv", b"x")
    assert fake.objects == {("bucket", "uploads/a.csv"): b"x"}
    assert fake.put_kwargs[0]["ServerSideEncryption"] == "AES256"
    assert st.get("a.csv") == b"x"
    st.delete("a.csv")
    with pytest.raises(StorageError):
        st.get("a.csv")
    for bad in ("../a.csv", "x/a.csv", ".hidden"):
        with pytest.raises(StorageError):
            st.put(bad, b"x")
    S3Storage("bucket", client=fake, sse="").put("b.csv", b"y")
    assert "ServerSideEncryption" not in fake.put_kwargs[-1]
    with pytest.raises(StorageError):
        S3Storage("", client=fake)


def test_api_full_flow_on_object_storage(tmp_path, monkeypatch, db_url):
    """Upload, validate, analyse and delete with uploads held only in the object store."""
    monkeypatch.setenv("BA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BA_DATABASE_URL", db_url)
    monkeypatch.setenv("BA_RATE_LIMIT_PER_MINUTE", "1000")
    from backtest_autopsy import api
    from backtest_autopsy.config import get_settings

    fake = FakeS3()
    monkeypatch.setattr(api, "make_storage", lambda s: S3Storage("bkt", "uploads", client=fake))
    get_settings.cache_clear()
    with TestClient(api.app) as c:
        ds = c.post("/api/v1/datasets", files={"file": ("t.csv", TRADES, "text/csv")}).json()["dataset"]
        assert list(fake.objects) == [("bkt", f"uploads/{ds['id']}.csv")]
        assert not (tmp_path / "uploads" / f"{ds['id']}.csv").exists()
        assert c.post(f"/api/v1/datasets/{ds['id']}/validate", json={"kind": "trades", "mapping": {}}).status_code == 200
        a = c.post("/api/v1/analyses", json={"dataset_id": ds["id"], "kind": "trades"}).json()
        import time

        for _ in range(100):
            st = c.get(f"/api/v1/analyses/{a['id']}").json()
            if st["status"] in ("completed", "failed"):
                break
            time.sleep(0.1)
        assert st["status"] == "completed", st.get("error")
        assert c.delete(f"/api/v1/datasets/{ds['id']}").status_code == 204
        assert fake.objects == {}
    get_settings.cache_clear()
