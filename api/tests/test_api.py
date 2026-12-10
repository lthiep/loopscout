import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.auth import CurrentUser, require_user
from app.config import Settings
from app.main import app, settings


def test_public_router_mode_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PUBLIC_ROUTER_MODE", raising=False)
    assert Settings(_env_file=None).public_router_mode == "browser"
    monkeypatch.setenv("PUBLIC_ROUTER_MODE", "hash")
    assert Settings(_env_file=None).public_router_mode == "hash"
    monkeypatch.setenv("PUBLIC_ROUTER_MODE", "invalid")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize("router_mode", ["browser", "hash"])
@pytest.mark.parametrize("web_url", ["", "https://loopscout.example/app/"])
def test_route_lifecycle_and_gpx(
    monkeypatch: pytest.MonkeyPatch, router_mode: str, web_url: str
) -> None:
    monkeypatch.setattr(settings, "public_router_mode", router_mode)
    monkeypatch.setattr(settings, "public_web_url", web_url)
    with TestClient(app) as client:
        search = client.get("/v1/locations/search", params={"q": "Golden"})
        assert search.status_code == 200
        assert search.json()[0]["primary"] == "Golden Gate Park"

        reverse = client.get("/v1/locations/reverse", params={"lat": 37.7694, "lon": -122.4862})
        assert reverse.status_code == 200
        assert reverse.json()["coordinate"] == {"lat": 37.7694, "lon": -122.4862}

        generated = client.post(
            "/v1/routes/generate",
            json={
                "start": {"lat": 37.7694, "lon": -122.4862},
                "start_label": "Golden Gate Park",
                "activity": "running",
                "distance_m": 5000,
                "surface_preference": "mixed",
                "hill_preference": "neutral",
                "units": "metric",
            },
        )
        assert generated.status_code == 200
        candidate = generated.json()["candidates"][0]

        unauthenticated = client.post(
            "/v1/routes",
            json={
                "name": "Morning loop",
                "surface_preference": "mixed",
                "hill_preference": "neutral",
                "candidate": candidate,
            },
        )
        assert unauthenticated.status_code == 401

        headers = {"X-Dev-User": "enabled"}
        saved = client.post(
            "/v1/routes",
            headers=headers,
            json={
                "name": "Morning loop",
                "surface_preference": "mixed",
                "hill_preference": "neutral",
                "candidate": candidate,
            },
        )
        assert saved.status_code == 201
        route_id = saved.json()["id"]

        listing = client.get("/v1/routes", headers=headers)
        assert route_id in [route["id"] for route in listing.json()]

        share = client.post(f"/v1/routes/{route_id}/share", headers=headers)
        assert share.status_code == 200
        token = share.json()["share_url"].rsplit("/", 1)[1]
        base_url = web_url.rstrip("/") if web_url else "http://testserver"
        prefix = "/#" if router_mode == "hash" else ""
        assert share.json()["share_url"] == f"{base_url}{prefix}/shared/{token}"
        assert client.get(f"/v1/shared/{token}").status_code == 200
        public_gpx = client.get(f"/v1/shared/{token}/gpx")
        assert public_gpx.status_code == 200
        assert b"<trkseg>" in public_gpx.content
        assert public_gpx.headers["content-type"].startswith("application/gpx+xml")

        # Override authentication with a distinct identity; dev headers always use one user.
        with monkeypatch.context() as other_user:
            other_user.setitem(
                app.dependency_overrides,
                require_user,
                lambda: CurrentUser(id="00000000-0000-0000-0000-000000000002"),
            )
            other_listing = client.get("/v1/routes")
            assert other_listing.status_code == 200
            assert route_id not in [route["id"] for route in other_listing.json()]
            private_url = f"/v1/routes/{route_id}"
            assert client.get(private_url).status_code == 404
            assert client.patch(private_url, json={"name": "Not yours"}).status_code == 404
            assert client.delete(private_url).status_code == 404
            assert client.post(f"{private_url}/share").status_code == 404
            assert client.delete(f"{private_url}/share").status_code == 404
            assert client.get(f"{private_url}/gpx").status_code == 404

        owned = client.get(f"/v1/routes/{route_id}", headers=headers)
        assert owned.status_code == 200
        assert owned.json()["name"] == "Morning loop"
        assert client.get(f"/v1/shared/{token}").status_code == 200

        gpx = client.get(f"/v1/routes/{route_id}/gpx", headers=headers)
        assert gpx.status_code == 200
        assert b"<trkseg>" in gpx.content
        assert gpx.headers["content-type"].startswith("application/gpx+xml")

        revoked = client.delete(f"/v1/routes/{route_id}/share", headers=headers)
        assert revoked.status_code == 204
        assert client.get(f"/v1/shared/{token}").status_code == 404
        assert client.get(f"/v1/shared/{token}/gpx").status_code == 404

        updated = client.patch(
            f"/v1/routes/{route_id}", headers=headers, json={"name": "Evening loop"}
        )
        assert updated.status_code == 200
        assert updated.json()["name"] == "Evening loop"
        assert client.delete(f"/v1/routes/{route_id}", headers=headers).status_code == 204
        assert client.get(f"/v1/routes/{route_id}", headers=headers).status_code == 404
