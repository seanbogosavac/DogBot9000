import aiohttp
from aiohttp.test_utils import TestClient, TestServer
from PIL import Image

from dogbot import settings
from dogbot.web import server
from tests.conftest import image_bytes, noise_bytes, run

CSRF = {"X-Requested-With": "dogbot"}


def with_client(test):
    """Run `test(client)` against the app served on a random local port."""
    async def runner():
        async with TestClient(TestServer(server.create_app())) as client:
            return await test(client)
    return run(runner())


def upload_form(name, data):
    form = aiohttp.FormData()
    form.add_field("file", data, filename=name)
    return form


def test_the_pages_are_served(folders):
    async def test(client):
        for path in ("/health", "/", "/gallery", "/static/style.css", "/static/common.js"):
            response = await client.get(path)
            assert response.status == 200, path
    with_client(test)


def test_uploads_go_to_the_folder_of_their_kind(folders):
    async def test(client):
        normal = await client.post("/api/upload/normal", data=upload_form("rex.png", noise_bytes(1)), headers=CSRF)
        secret = await client.post("/api/upload/secret", data=upload_form("ghost.png", noise_bytes(2)), headers=CSRF)
        assert (await normal.json())["results"] == [{"name": "rex.png", "status": "added", "detail": ""}]
        assert secret.status == 200
    with_client(test)

    assert (folders["pictures"] / "rex.jpg").exists()
    assert (folders["secret"] / "ghost.jpg").exists()
    assert not (folders["pictures"] / "ghost.jpg").exists()


def test_an_upload_over_the_limit_is_refused_and_nothing_is_imported(folders, monkeypatch):
    monkeypatch.setattr(settings, "WEB_MAX_UPLOAD_MB", 0)

    async def test(client):
        form = upload_form("rex.png", image_bytes("PNG"))
        response = await client.post("/api/upload/normal", data=form, headers=CSRF)
        assert response.status == 413
    with_client(test)

    assert not folders["pictures"].exists() or list(folders["pictures"].iterdir()) == []


def test_an_unknown_kind_is_not_found(folders):
    async def test(client):
        response = await client.post("/api/upload/other", data=upload_form("a.png", b"x"), headers=CSRF)
        assert response.status == 404
        assert (await client.get("/api/pictures/other")).status == 404
    with_client(test)


def test_state_changing_requests_need_the_custom_header(folders):
    (folders["pictures"]).mkdir()
    (folders["pictures"] / "rex.jpg").write_bytes(image_bytes("JPEG"))

    async def test(client):
        upload = await client.post("/api/upload/normal", data=upload_form("rex2.png", image_bytes("PNG")))
        delete = await client.delete("/api/pictures/normal/rex.jpg")
        assert (upload.status, delete.status) == (403, 403)
    with_client(test)

    assert (folders["pictures"] / "rex.jpg").exists()


def test_the_pictures_are_listed_newest_first_without_hidden_files_or_folders(folders):
    import os

    folders["secret"].mkdir(parents=True)
    for name, mtime in [("old.jpg", 1000), ("new.jpg", 2000), (".hidden.jpg", 3000)]:
        path = folders["pictures"] / name
        path.write_bytes(image_bytes("JPEG"))
        os.utime(path, (mtime, mtime))

    async def test(client):
        listing = await (await client.get("/api/pictures/normal")).json()
        assert [p["name"] for p in listing["pictures"]] == ["new.jpg", "old.jpg"]
        assert (await (await client.get("/api/pictures/secret")).json())["pictures"] == []
    with_client(test)


def test_a_picture_and_its_thumbnail_are_served(folders):
    folders["pictures"].mkdir()
    (folders["pictures"] / "rex.jpg").write_bytes(image_bytes("JPEG", size=(800, 400)))

    async def test(client):
        full = await client.get("/pictures/normal/rex.jpg")
        assert full.status == 200
        assert len(await full.read()) == (folders["pictures"] / "rex.jpg").stat().st_size

        thumbnail = await client.get("/thumbnails/normal/rex.jpg")
        assert thumbnail.status == 200
        assert (await client.get("/thumbnails/normal/missing.jpg")).status == 404
    with_client(test)

    [cached] = folders["thumbnails"].iterdir()
    with Image.open(cached) as img:
        assert max(img.size) == 360


def test_names_cannot_reach_files_outside_the_picture_folder(folders):
    folders["pictures"].mkdir()
    (folders["pictures"].parent / "secret.txt").write_text("private")

    async def test(client):
        for path in ("/pictures/normal/..%2Fsecret.txt", "/pictures/normal/%2E%2E%2Fsecret.txt"):
            assert (await client.get(path)).status == 404, path
        assert (await client.delete("/api/pictures/normal/..%2Fsecret.txt", headers=CSRF)).status == 404
    with_client(test)

    assert (folders["pictures"].parent / "secret.txt").exists()


def test_a_picture_can_be_deleted(folders):
    folders["pictures"].mkdir()
    (folders["pictures"] / "rex.jpg").write_bytes(image_bytes("JPEG"))

    async def test(client):
        assert (await client.delete("/api/pictures/normal/rex.jpg", headers=CSRF)).status == 200
        assert (await client.delete("/api/pictures/normal/rex.jpg", headers=CSRF)).status == 404
    with_client(test)

    assert not (folders["pictures"] / "rex.jpg").exists()


def test_a_port_already_in_use_does_not_stop_the_bot(folders, monkeypatch):
    async def scenario():
        first = await server.start_web_server()
        assert first is not None
        port = first.addresses[0][1]
        monkeypatch.setattr(settings, "WEB_PORT", port)
        second = await server.start_web_server()
        await first.cleanup()
        return second

    monkeypatch.setattr(settings, "WEB_HOST", "127.0.0.1")
    monkeypatch.setattr(settings, "WEB_PORT", 0)
    assert run(scenario()) is None
