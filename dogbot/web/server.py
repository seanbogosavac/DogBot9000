"""Local web page to add pictures to the bot and browse the ones it already has."""
import asyncio
import hashlib
import logging
import os
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

from aiohttp import BodyPartReader, web
from PIL import Image, ImageOps

from dogbot import settings
from dogbot.images.importer import import_upload

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent / "static"
THUMBNAIL_SIZE = (360, 360)
CSRF_HEADER = "X-Requested-With"


def _folder(kind: str) -> Path:
    if kind == "normal":
        return settings.PICTURES_DIR
    if kind == "secret":
        return settings.SECRET_PICTURES_DIR
    raise web.HTTPNotFound(text="unknown picture folder")


def _picture_path(request: web.Request) -> Path:
    """The existing picture designated by the `kind` and `name` of the route."""
    name = request.match_info["name"]
    if name != Path(name).name or name.startswith("."):
        raise web.HTTPNotFound()
    path = _folder(request.match_info["kind"]) / name
    if not path.is_file():
        raise web.HTTPNotFound()
    return path


def _is_picture(path: Path) -> bool:
    return path.is_file() and not path.name.startswith(".")


@web.middleware
async def _require_custom_header(request: web.Request, handler):
    # A cross-site form can't set a custom header: this keeps other websites open in the browser
    # from uploading or deleting pictures.
    if request.method not in ("GET", "HEAD") and CSRF_HEADER not in request.headers:
        raise web.HTTPForbidden(text=f"missing {CSRF_HEADER} header")
    return await handler(request)


def _page(filename: str):
    async def handler(request: web.Request) -> web.StreamResponse:
        return web.FileResponse(STATIC_DIR / filename, headers={"Cache-Control": "no-cache"})
    return handler


async def health(request: web.Request) -> web.Response:
    return web.Response(text="ok")


async def upload(request: web.Request) -> web.Response:
    destination = _folder(request.match_info["kind"])
    limit = settings.WEB_MAX_UPLOAD_MB * 1024 * 1024
    results = []

    reader = await request.multipart()
    async for part in reader:
        if not isinstance(part, BodyPartReader) or part.name != "file" or not part.filename:
            continue
        fd, tmp_name = tempfile.mkstemp(prefix="dogbot-upload-")
        tmp_path = Path(tmp_name)
        try:
            received = 0
            with os.fdopen(fd, "wb") as out:
                while chunk := await part.read_chunk(1024 * 1024):
                    received += len(chunk)
                    if received > limit:
                        raise web.HTTPRequestEntityTooLarge(max_size=limit, actual_size=received)
                    out.write(chunk)
            results.extend(await asyncio.to_thread(import_upload, tmp_path, part.filename, destination))
        finally:
            tmp_path.unlink(missing_ok=True)

    return web.json_response({"results": [asdict(result) for result in results]})


async def list_pictures(request: web.Request) -> web.Response:
    folder = _folder(request.match_info["kind"])
    pictures: list[dict[str, Any]] = []
    if folder.is_dir():
        for path in folder.iterdir():
            if _is_picture(path):
                stat = path.stat()
                pictures.append({"name": path.name, "size": stat.st_size, "modified": stat.st_mtime})
    pictures.sort(key=lambda picture: picture["modified"], reverse=True)
    return web.json_response({"pictures": pictures})


async def get_picture(request: web.Request) -> web.StreamResponse:
    return web.FileResponse(_picture_path(request))


async def get_thumbnail(request: web.Request) -> web.StreamResponse:
    path = _picture_path(request)
    try:
        thumbnail = await asyncio.to_thread(_thumbnail, request.match_info["kind"], path)
    except Exception:
        logger.warning("No thumbnail for %s", path.name)
        raise web.HTTPNotFound() from None
    return web.FileResponse(thumbnail, headers={"Cache-Control": "max-age=86400"})


def _thumbnail(kind: str, path: Path) -> Path:
    stat = path.stat()
    key = hashlib.sha1(f"{kind}/{path.name}/{stat.st_mtime_ns}/{stat.st_size}".encode()).hexdigest()
    cached = settings.THUMBNAILS_DIR / f"{key}.jpg"
    if cached.exists():
        return cached

    settings.THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)
    partial = cached.with_name(f"{key}.{os.getpid()}.part")
    try:
        with Image.open(path) as img:
            thumb = ImageOps.exif_transpose(img).convert("RGB")
            thumb.thumbnail(THUMBNAIL_SIZE)
            thumb.save(partial, "JPEG", quality=80)
        os.replace(partial, cached)
    finally:
        partial.unlink(missing_ok=True)
    return cached


async def delete_picture(request: web.Request) -> web.Response:
    path = _picture_path(request)
    path.unlink()
    logger.info("Deleted picture %s/%s", request.match_info["kind"], path.name)
    return web.json_response({"deleted": path.name})


def create_app() -> web.Application:
    app = web.Application(middlewares=[_require_custom_header])
    app.add_routes([
        web.get("/health", health),
        web.get("/", _page("upload.html")),
        web.get("/gallery", _page("gallery.html")),
        web.get("/static/style.css", _page("style.css")),
        web.get("/static/common.js", _page("common.js")),
        web.post("/api/upload/{kind}", upload),
        web.get("/api/pictures/{kind}", list_pictures),
        web.delete("/api/pictures/{kind}/{name}", delete_picture),
        web.get("/pictures/{kind}/{name}", get_picture),
        web.get("/thumbnails/{kind}/{name}", get_thumbnail),
    ])
    return app


async def start_web_server() -> web.AppRunner | None:
    """Start the web page; a failure (e.g. port already in use) is logged and does not stop the bot."""
    runner = web.AppRunner(create_app(), access_log=None)
    try:
        await runner.setup()
        await web.TCPSite(runner, settings.WEB_HOST, settings.WEB_PORT).start()
    except Exception:
        logger.exception("Could not start the web page on %s:%s", settings.WEB_HOST, settings.WEB_PORT)
        await runner.cleanup()
        return None
    logger.info("Web page available on http://%s:%s", settings.WEB_HOST, settings.WEB_PORT)
    return runner
