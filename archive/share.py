"""Receive Android shares without writing to the archive or keeping a pending queue."""
from base64 import b64encode
from html import escape
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser
from python_multipart.exceptions import MultipartParseError

from .core import basename

router = APIRouter()
INDEX = Path('static/gpx/index.html')
LIMIT = 32 * 1024 * 1024
HEADERS = {'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer'}


def error(message, status=400):
    return HTMLResponse(
        '<!doctype html><html lang="de"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>gpxTracks</title><h1>Import nicht möglich</h1>'
        f'<p>{escape(message)}</p><a href="/gpx/#import">Zum Import</a></html>',
        status_code=status, headers=HEADERS)


@router.get('/gpx/teilen', include_in_schema=False)
def reopen():
    return RedirectResponse('/gpx/#import', status_code=303)


@router.post('/gpx/teilen', include_in_schema=False)
async def receive(request: Request):
    if request.headers.get('sec-fetch-site') == 'cross-site':
        return error('Anfrage von einer fremden Website abgelehnt.', 403)
    if request.headers.get('content-type', '').split(';')[0].strip().lower() != 'multipart/form-data':
        return error('Bitte GPX-Dateien über Teilen auswählen.', 415)

    received = 0

    async def bounded():
        nonlocal received
        async for chunk in request.stream():
            received += len(chunk)
            if received > LIMIT + 65536:
                raise MultiPartException('Anfrage zu groß')
            yield chunk

    try:
        form = await MultiPartParser(request.headers, bounded(), max_files=10, max_fields=0).parse()
    except (MultiPartException, MultipartParseError, ValueError):
        if received > LIMIT + 65536:
            return error('Bitte höchstens 32 MiB auf einmal teilen.', 413)
        return error('Bitte bis zu zehn GPX-Dateien teilen.')

    # Only inert, escaped filenames and base64 enter the page. The usual API
    # requires a separate, explicit user action before importing any bytes.
    try:
        parts = form.multi_items()
        if not parts or any(key != 'files' or not isinstance(f, UploadFile)
                            or not basename(f.filename or '').lower().endswith('.gpx')
                            or not f.size for key, f in parts):
            return error('Bitte nur nicht leere GPX-Dateien teilen.')
        if sum(f.size for _, f in parts) > LIMIT:
            return error('Bitte höchstens 32 MiB auf einmal teilen.', 413)
        page = INDEX.read_bytes()
        marker = b'</body>'
        if marker not in page:
            return error('Oberfläche nicht verfügbar.', 503)
        items = []
        for _, f in parts:
            name = escape(basename(f.filename)).encode()
            items.append(b'<div hidden data-gpx-share="' + name + b'">' +
                         b64encode(await f.read()) + b'</div>')
        return HTMLResponse(page.replace(marker, b''.join(items) + marker, 1), headers=HEADERS)
    finally:
        await form.close()
