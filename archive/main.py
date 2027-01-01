import json
import threading
import logging
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from .share import router as share_router
from . import restore, __version__, exports, height_checks, core, backup, settings, locations, events, route, regions, local_osm
from .routers.common import payload
from .compression import JsonGzip
from .routers import regions as regions_api
from .routers import settings as settings_api
from .routers import places as places_api
from .routers import elevation as elevation_api
from .routers import tracks as tracks_api
from .routers import editor as editor_api
from .routers import waypoints as waypoints_api


def run_backfill(stop):
    try:
        count = core.backfill(stop, lambda key: events.record(
            'System', 'Einzelne Trackdaten konnten nicht ergänzt werden.', 'Fehler', track_id=key))
        if count and not stop.is_set():
            events.record('System', f'Fehlende Trackdaten für {count} Tracks ergänzt.')
    except Exception:
        logging.exception('Nachberechnung fehlgeschlagen')
        events.record('System', 'Nachberechnung abgebrochen. Containerprotokoll prüfen.', 'Fehler')


@asynccontextmanager
async def lifespan(app):
    core.init()
    settings.init()
    local_osm.synchronize()
    events.record('System', 'Anwendung gestartet.')
    app.state.restore = restore.Session()
    app.state.active = 0
    app.state.restoring = False
    start_workers(app)
    try:
        yield
    finally:
        await run_in_threadpool(stop_workers, app, 8)
        app.state.restore.close()


def start_workers(app):
    height_checks.init()
    app.state.stop = threading.Event()
    app.state.height_wake = threading.Event()
    regions.job.clear()
    regions.wake.clear()
    app.state.workers = []
    for fn in (height_checks.run, regions.run, local_osm.run, exports.run, run_backfill,
               locations.run, route.run):
        args = (app.state.stop, app.state.height_wake) if fn == height_checks.run else (app.state.stop,)
        worker = threading.Thread(target=fn, args=args, daemon=True)
        worker.start()
        app.state.workers.append(worker)


def stop_workers(app, timeout=None):
    app.state.stop.set()
    app.state.height_wake.set()
    regions.wake.set()
    for worker in app.state.workers:
        worker.join(timeout)


app = FastAPI(title='gpxTracks',version=__version__,lifespan=lifespan)
app.add_middleware(JsonGzip)
app.include_router(share_router)
app.include_router(backup.router)
app.include_router(exports.router)
app.include_router(regions_api.router)
app.include_router(settings_api.router)
app.include_router(places_api.router)
app.include_router(elevation_api.router)
app.include_router(tracks_api.router)
app.include_router(editor_api.router)
app.include_router(waypoints_api.router)


@app.get('/api/events')
def history(level:str='', area:str='', before:int|None=None):
    return events.read(level,area,before)


@app.post('/api/backup/restore')
async def restore_archive(request: Request):
    try:
        body = json.loads(await payload(request, 1024))
    except ValueError as exc:
        raise HTTPException(400, 'Bestätigung fehlt.') from exc
    if not isinstance(body, dict) or body.get('confirm') != 'ERSETZEN':
        raise HTTPException(400, 'Bestätigung fehlt.')
    if app.state.active != 1:
        raise HTTPException(409, 'Archiv wird verwendet. Bitte erneut versuchen.')
    app.state.restoring = True
    try:
        return await run_in_threadpool(restore_exclusive, body.get('token'))
    finally:
        app.state.restoring = False


def restore_exclusive(token):
    with regions.mutex:
        if regions.job.get('active'):
            raise HTTPException(409, 'Bitte den Regionsimport abwarten.')
    with app.state.restore.confirm(token) as source:
        # Never let a worker finish an old job in the restored database.
        stop_workers(app)
        try:
            restore.replace(source)
            events.record('Sicherung', 'Archiv wiederhergestellt. Vorheriger Stand gesichert.')
        finally:
            start_workers(app)
    return {'ok': True}


@app.middleware('http')
async def log_actions(request: Request, call_next):
    actions = {
        '/api/settings': ('Einstellungen','Einstellungen gespeichert'),
        '/api/places': ('Ortssuche','Ortssuche ausgeführt'),
        '/api/locations/retry': ('Ortszuordnung','Wiederholung angefordert'),
        '/api/backup': ('Sicherung','Sicherung erstellt'),
        '/api/backup/check': ('Sicherung','Sicherungsprüfung bestanden'),
    }
    path = request.url.path
    track_id = None
    action = actions.get(path)
    if path == '/api/settings' and request.method != 'PUT':
        action = None
    if request.method == 'PUT' and path.startswith('/api/tracks/'):
        action = ('Track','Eigene Angaben gespeichert')
        track_id = path.split('/')[-1]
    try:
        response = await call_next(request)
    except Exception:
        await run_in_threadpool(events.record,'System','Interner Fehler. Containerprotokoll prüfen.','Fehler')
        raise
    if action:
        area, message = action
        failed = response.status_code >= 400
        if failed:
            message = f'Aktion fehlgeschlagen (HTTP {response.status_code}).'
        await run_in_threadpool(events.record, area, message, 'Fehler' if failed else 'Info',
                                None, track_id if not failed else None)
    return response


@app.middleware('http')
async def guard_archive(request: Request, call_next):
    # Admission and counters run on the single ASGI event loop.
    state = request.app.state
    if getattr(state, 'restoring', False):
        response = JSONResponse({'detail':'Archiv wird verwendet. Bitte erneut versuchen.'}, status_code=409)
    else:
        state.active = getattr(state, 'active', 0) + 1
        try:
            response = await call_next(request)
        finally:
            state.active -= 1
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Content-Security-Policy'] = "frame-ancestors 'none'"
    return response


@app.api_route('/favicon.ico', methods=['GET', 'HEAD'], include_in_schema=False)
def favicon():
    return RedirectResponse('/gpx/favicon.svg')


if Path('static').is_dir():
    app.mount('/',StaticFiles(directory='static',html=True))
