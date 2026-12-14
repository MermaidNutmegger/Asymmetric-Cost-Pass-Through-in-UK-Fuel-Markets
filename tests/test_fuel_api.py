"""Offline simulated responses only."""
from datetime import datetime, timezone
import json
from types import SimpleNamespace

import pytest

from rf import fuel_api as api


def fake(status, data):
    return SimpleNamespace(status_code=status, json=lambda: data, content=json.dumps(data).encode())


@pytest.fixture
def session(monkeypatch):
    monkeypatch.setattr(api, "sleep", lambda _: None)
    replies = []
    def request(method, url, **options):
        assert options["allow_redirects"] is False
        assert url.startswith(api.BASE + "/")
        if method == "GET":
            assert options["headers"]["Authorization"] == "Bearer example"
        else:
            assert set(options["json"]) == {"client_id", "client_secret"}
        return replies.pop(0)
    return SimpleNamespace(request=request, replies=replies)


def test_token(session, tmp_path):
    path = tmp_path / ".env"
    path.write_text("FUEL_FINDER_CLIENT_ID=id\nFUEL_FINDER_CLIENT_SECRET=example\n")
    session.replies.append(fake(200, {"success": True, "data": {"access_token": "example"}}))
    assert api.authenticate(session, path) == "example"


@pytest.mark.parametrize("status", [302, 401, 403, 404, 429, 503])
def test_errors_redacted(session, tmp_path, status):
    session.replies.append(fake(status, "sensitive"))
    with pytest.raises(api.PilotError) as exc:
        api.download(session, "example", "prices", tmp_path)
    assert str(exc.value) == f"prices batch 1 HTTP {status}"
    assert not list(tmp_path.iterdir())


def test_paging(session, tmp_path):
    session.replies.extend([fake(200, [{"node_id": n}]) for n in ("a", "b")])
    session.replies.append(fake(404, {}))
    assert api.download(session, "example", "stations", tmp_path) == {"a", "b"}
    assert len((tmp_path / "sources.md").read_text().splitlines()) == 2


@pytest.mark.parametrize("second", [fake(200, [{"node_id": "a"}]), fake(500, {})])
def test_partial_download(session, tmp_path, second):
    session.replies.extend([fake(200, [{"node_id": "a"}]), second])
    with pytest.raises(api.PilotError):
        api.download(session, "example", "stations", tmp_path)
    assert not (tmp_path / "download.json").exists()


def test_timestamp_and_grade():
    now = datetime(2026, 12, 13, tzinfo=timezone.utc)
    item = dict(price=130, fuel_type="E10", price_last_updated=now.isoformat(),
                price_change_effective_timestamp=now.isoformat())
    assert api.check_prices([{"fuel_prices": [item]}], now) == now
    for bad in ("2026-12-14T00:00:00Z", "2026-12-13", None):
        with pytest.raises(api.PilotError):
            api.check_prices([{"fuel_prices": [dict(item, price_last_updated=bad)]}], now)
    with pytest.raises(api.PilotError):
        api.check_prices([{"fuel_prices": [item, item]}], now)
