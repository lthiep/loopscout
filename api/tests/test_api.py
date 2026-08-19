from fastapi.testclient import TestClient

from app.main import app


def test_route_lifecycle_and_gpx() -> None:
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
        assert client.get(f"/v1/shared/{token}").status_code == 200

        gpx = client.get(f"/v1/routes/{route_id}/gpx", headers=headers)
        assert gpx.status_code == 200
        assert b"<trkseg>" in gpx.content
        assert gpx.headers["content-type"].startswith("application/gpx+xml")

        revoked = client.delete(f"/v1/routes/{route_id}/share", headers=headers)
        assert revoked.status_code == 204
        assert client.get(f"/v1/shared/{token}").status_code == 404
