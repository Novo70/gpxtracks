import json
import threading
import logging
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from .share import router as share_router
from . import kml, proximity, waypoints, metadata, restore, __version__, exports, track_editor, height_checks, core, places, backup, settings, overview, locations, elevation, events, route, manual, overpass, regions, local_osm, catalog


def migrate(stop):
    try:
        count = core.backfill(stop, lambda key: events.record(
            'System', 'Trackdaten konnten nicht ergänzt werden.', 'Fehler', track_id=key))
        if count and not stop.is_set():
            events.record('System', f'GPX-Zusatzinformationen bzw. fehlende Trackdaten für {count} Tracks ergänzt.')
    except Exception:
        logging.exception('Nachberechnung fehlgeschlagen')
        events.record('System', 'Nachberechnung abgebrochen. Containerprotokoll prüfen.', 'Fehler')


@asynccontextmanager
async def lifespan(app):
    core.init()
    places.init()
    settings.init()
    overview.init()
    locations.init()
    events.init()
    route.init()
    manual.init()
    local_osm.init()
    height_checks.init()
    exports.init()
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
    app.state.stop = threading.Event()
    app.state.height_wake = threading.Event()
    regions.job.clear()
    regions.wake.clear()
    app.state.workers = []
    for fn in (height_checks.run, regions.run, local_osm.run, exports.run, migrate,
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
app.include_router(share_router)
app.include_router(backup.router)
app.include_router(exports.router)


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


async def payload(req, limit):
    if req.headers.get('x-gpx-action') != '1':
        raise HTTPException(403,'Ungültige Herkunft')
    data=bytearray()
    async for chunk in req.stream():
        if len(data)+len(chunk)>limit:
            raise HTTPException(413,'Datei zu groß')
        data.extend(chunk)
    return bytes(data)


@app.get('/api/osm')
def osm_status(compact:bool=False):
    return regions.status(compact)


@app.post('/api/osm/catalog')
async def refresh_catalog(request:Request):
    await payload(request,0)
    return await run_in_threadpool(catalog.refresh)


@app.post('/api/osm/{key}/{action}')
async def osm_action(key:str,action:str,request:Request):
    await payload(request,0)
    if action=='size':
        return await run_in_threadpool(catalog.size,key)
    if action not in ('update','remove'):
        raise HTTPException(404)
    return await run_in_threadpool(regions.request,key,action=='remove')


@app.post('/api/osm/reindex')
async def osm_reindex(request:Request):
    await payload(request,0)
    with core.db() as c:
        c.execute('DELETE FROM osm_track')
    return {'ok':True}


@app.get('/api/settings')
def get_settings():
    return settings.public()


@app.put('/api/settings')
async def put_settings(request: Request):
    try:
        try:
            values = json.loads(await payload(request, 131072))
        except ValueError:
            raise HTTPException(422, 'Ungültige Einstellungen.')
        result = await run_in_threadpool(settings.save, values)
        request.app.state.height_wake.set()
        return result
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.get('/api/locations')
def location_status():
    return locations.status()


@app.post('/api/locations/retry')
async def retry_locations(request: Request):
    await payload(request, 0)
    return await run_in_threadpool(locations.retry)


@app.get('/api/gains')
def track_gains():
    with core.db() as c:
        return height_checks.gains(c, settings.read())


@app.get('/api/height-checks')
def height_snapshot():
    with core.db() as c:
        return height_checks.snapshot(c)


@app.post('/api/tracks/{key}/height-review')
async def review_heights(key:str,request:Request):
    try:
        reviewed = json.loads(await payload(request,64))
    except ValueError:
        reviewed = None
    if not isinstance(reviewed,bool):
        raise HTTPException(422,'Ungültiger Prüfstatus.')
    return await run_in_threadpool(height_checks.review,key,reviewed)


@app.get('/api/tracks/{key}/elevation')
def elevation_profile(key: str):
    with core.db() as c:
        row = c.execute('SELECT coalesce(edited,original) FROM tracks WHERE id=?', (key,)).fetchone()
    if not row:
        raise HTTPException(404)
    params = settings.read()
    return elevation.profile(row[0],int(params['elevation_window']),int(params['elevation_threshold']),
                             params['elevation_enabled']=='1',timeline=True)


@app.get('/api/overview')
def previews():
    return overview.all_tracks()


@app.post('/api/import')
async def upload(request:Request, name:str, reimport:bool=False):
    filename = core.basename(name)[:255]
    try:
        raw = await payload(request,32*1024*1024)
        status, track_id = await run_in_threadpool(core.ingest,name,raw,reimport)
        if status=='importiert':
            request.app.state.height_wake.set()
    except (ValueError, HTTPException) as exc:
        message = exc.detail if isinstance(exc,HTTPException) else 'GPX-Datei oder Trackpunkte ungültig.'
        await run_in_threadpool(events.record,'Import',message,'Fehler',filename)
        if isinstance(exc,HTTPException):
            raise
        raise HTTPException(422,str(exc))
    await run_in_threadpool(events.record,'Import',status,'Info',filename)
    return {'status':status,'id':track_id}


@app.get('/api/locations/tracks')
def location_snapshot():
    with core.db() as c:
        return locations.snapshot(c)


@app.post('/api/tracks/{key}/refresh/{kind}')
async def refresh_track(key:str,kind:str,request:Request):
    await payload(request,0)
    return await run_in_threadpool(manual.enqueue,key,kind)


@app.get('/api/tracks/{key}/route')
def route_details(key:str):
    params = settings.read()
    with core.db() as c:
        if not c.execute('SELECT 1 FROM tracks WHERE id=?',(key,)).fetchone():
            raise HTTPException(404)
        return dict(local_osm.merge(c,key,params,route.details(c,key,params)),blocked=locations.blocked(params),
                    refresh=manual.progress(c,key,params))


@app.get('/api/route/status')
def route_status():
    params = settings.read()
    spacing,provider,radius = route.config(params)
    with core.db() as c:
        total = c.execute('SELECT count(*) FROM tracks').fetchone()[0]
        indexed,done,failed,retrying,partial = c.execute('''SELECT count(*),sum(complete=?),sum(complete=?),
            sum(complete=?),sum(complete=? AND areas_done>0)
            FROM route_index WHERE spacing=? AND provider=? AND radius=?''',
            (route.COMPLETE,route.FAILED,route.RETRY_PENDING,route.PENDING,spacing,provider,radius)).fetchone()
        waiting,next_retry,stopped = c.execute('''SELECT sum(retry_at>0),min(CASE WHEN retry_at>0 THEN retry_at END),
            sum(retry_at<0) FROM poi_area WHERE provider=? AND data IS NULL''',(provider,)).fetchone()
        return dict(total=total,indexed=indexed,done=done or 0,failed=failed or 0,retrying=retrying or 0,
                    partial=partial or 0,waiting=waiting or 0,stopped=stopped or 0,next_retry=next_retry,**route.budget(c,provider,params))


@app.post('/api/pause/{kind}')
async def reset_pause(kind:str, request:Request):
    await payload(request,0)
    if kind not in ('places','pois','budget'):
        raise HTTPException(404)
    with core.db() as c:
        c.execute('BEGIN IMMEDIATE')
        params = settings.read()
        provider = settings.area_source(params['overpass'])
        if kind=='places':
            for endpoint in {params['reverse'],params['geocoder']} - {''}:
                places.reset(c,endpoint)
                c.execute('DELETE FROM reverse_health WHERE provider=?',(endpoint,))
            message = 'Lokale Fehlerpause der Ortsdienste zurückgesetzt.'
        elif not provider:
            raise HTTPException(422,'Overpass ist nicht eingerichtet.')
        elif kind=='budget':
            if route.budget(c,provider,params)['used']<int(params['poi_daily']):
                raise HTTPException(409,'Tageslimit noch nicht erreicht.')
            overpass.release(c,provider)
            message = 'Lokales Overpass-Tageskontingent manuell freigegeben.'
        else:
            overpass.reset(c,provider)
            c.execute('UPDATE poi_area SET retry_at=0 WHERE provider=? AND retry_at>0',(provider,))
            message = 'Lokale POI-Fehlerpause und Wiederholungsfristen zurückgesetzt.'
    events.record('Ortszuordnung' if kind=='places' else 'Strecke',message)
    return {'ok':True}


@app.post('/api/route/retry')
async def route_retry(request:Request):
    await payload(request,0)
    provider = settings.area_source(settings.read()['overpass'])
    with core.db() as c:
        c.execute('UPDATE poi_area SET failures=0,retry_at=0,timeouts=0 WHERE provider=? AND retry_at<0',(provider,))
        c.execute('UPDATE route_index SET complete=0 WHERE provider=? AND complete<0',(provider,))
    return {'ok':True}


@app.get('/api/tracks')
def tracks(q:str='',lat:float|None=None,lon:float|None=None,radius:float=15):
    geo=lat is not None or lon is not None
    if geo:
        try:
            point=core.coord(lat,lon)
            if not 0<radius<=1000: raise ValueError()
        except (ValueError,TypeError):
            raise HTTPException(422,'Koordinaten oder Radius ungültig')
    with core.db() as c:
        result=[]
        info = locations.snapshot(c)
        checks = height_checks.snapshot(c)
        params = settings.read()
        activities = {a['id']:a for a in metadata.catalogue(c)['items']}
        threshold = int(params['loop_m'])
        text = q.casefold()
        extra = route.search(c,params,text) if q else set()
        if q:
            extra.update(key for key,note in c.execute("SELECT track_id,note FROM track_waypoints WHERE note<>''")
                         if text in note.casefold())
        sql = ('SELECT edited IS NOT NULL AS edited,time_note,description,gpx_extra,gap_m,id,filename,title,start,finish,km,meta,revision,location_edits'
               + (',segments' if geo else '') + ' FROM tracks ORDER BY start DESC,filename')
        for t in c.execute(sql):
            item=dict(t)
            item['height_check'] = checks.get(item['id'])
            item['loop'] = None if item['gap_m'] is None else item['km'] > 0 and item['gap_m'] <= threshold
            item['location_edits'] = json.loads(item['location_edits'])
            item['locations'] = info.get(item['id'], {})
            for end in locations.ENDS:
                item[end] = item['locations'].get(end, {}).get('label')
            meta=item['meta']=metadata.visible(json.loads(item['meta']))
            item['activity'] = activities.get(meta.get('Aktivität'),{}).get('name','')
            searchable = [v for k,v in meta.items() if k!='Aktivität']
            if item["id"] not in extra and q.casefold() not in ' '.join([item['title'],item['filename'],item['description'] or '',item['origin'] or '',item['destination'] or '',item['activity'],*searchable]).casefold(): continue
            if geo:
                distance = core.distance_km(json.loads(item.pop('segments')),point)
                if distance > radius:
                    continue
                item['distance_km'] = distance
            result.append(item)
        if geo:
            result.sort(key=lambda t: t['distance_km'])
        return result


@app.get('/api/tracks/{key}/geometry')
def geometry(key:str):
    with core.db() as c:
        row=c.execute('SELECT segments FROM tracks WHERE id=?',(key,)).fetchone()
        if not row: raise HTTPException(404)
        return Response(row[0],media_type='application/json')


@app.get('/api/tracks/{key}/editor')
def editor(key:str):
    return track_editor.editor(key)


@app.post('/api/tracks/{key}/editor')
async def change_track(key:str,request:Request,save:bool=False):
    try:
        body = json.loads(await payload(request,64*1024*1024))
        result = await run_in_threadpool(track_editor.apply,key,body,save)
        if save:
            request.app.state.height_wake.set()
        return result
    except (ValueError,TypeError,IndexError,KeyError,AttributeError,OverflowError):
        raise HTTPException(422,'Bitte Trackpunkte, Höhen und Zeiten prüfen.')


@app.get('/api/tracks/{key}/edited')
def edited(key:str):
    with core.db() as c:
        row=c.execute('SELECT edited FROM tracks WHERE id=?',(key,)).fetchone()
        if not row or not row[0]:
            raise HTTPException(404)
        return Response(row[0],media_type='application/gpx+xml',headers={'Content-Disposition':'attachment'})


@app.get('/api/tracks/{key}/kml')
def export_kml(key: str, include_waypoints: bool = False):
    with core.db() as c:
        c.execute('BEGIN')
        row = c.execute('SELECT title,meta,segments FROM tracks WHERE id=?', (key,)).fetchone()
        if not row:
            raise HTTPException(404)
        points = waypoints.points(c, key) if include_waypoints else []
    return Response(kml.render(row, points), media_type='application/vnd.google-earth.kml+xml',
                    headers={'Content-Disposition': 'attachment', 'Cache-Control': 'no-store'})


@app.get('/api/tracks/{key}/original')
def original(key:str):
    with core.db() as c:
        row=c.execute('SELECT original FROM tracks WHERE id=?',(key,)).fetchone()
        if not row: raise HTTPException(404)
        return Response(row[0],media_type='application/gpx+xml',headers={'Content-Disposition':'attachment'})


@app.get('/api/waypoints/{uid}/tracks')
def waypoint_tracks(uid:str):
    return proximity.candidates(uid)


@app.get('/api/tracks/{key}/waypoints/duplicates')
def waypoint_duplicates(key:str,lat:float,lon:float):
    return proximity.duplicates(key,lat,lon)


@app.get('/api/waypoints')
def waypoint_library():
    return waypoints.library(core.db)


@app.post('/api/waypoints')
async def manage_waypoint(request: Request):
    try:
        data = json.loads(await payload(request,4194304))
        if not isinstance(data,dict):
            raise ValueError()
        return await run_in_threadpool(waypoints.library,core.db,data)
    except (ValueError,TypeError,KeyError,RecursionError):
        raise HTTPException(422,'Bitte Wegpunkt und Trackauswahl prüfen.')


@app.get('/api/tracks/{key}/with-waypoints')
def waypoint_download(key:str, notes:bool=False):
    with core.db() as c:
        c.execute('BEGIN')
        row = c.execute('SELECT coalesce(edited,original) FROM tracks WHERE id=?',(key,)).fetchone()
        if not row:
            raise HTTPException(404,'Track nicht gefunden.')
        return Response(exports.with_points(c,key,row[0],notes=notes),media_type='application/gpx+xml',
                        headers={'Content-Disposition':'attachment','Cache-Control':'no-store'})


@app.post('/api/export')
async def export_selection(request: Request):
    try:
        body = json.loads(await payload(request,4194304))
        ids, mode = body['ids'], body['mode']
        if (not isinstance(ids,list) or not ids or not all(isinstance(k,str) for k in ids)
                or len(set(ids))!=len(ids) or mode not in ('original','current',*exports.POINT_SUFFIX)):
            raise ValueError()
    except (ValueError,TypeError,KeyError,RecursionError):
        raise HTTPException(422,'Ungültige Trackauswahl.')
    return await run_in_threadpool(exports.make_zip,mode,set(ids))


@app.get('/api/tracks/{key}/waypoints')
def personal_points(key: str):
    return waypoints.catalogue(core.db,key)


@app.post('/api/tracks/{key}/waypoints')
async def update_points(key: str, request: Request):
    try:
        data = json.loads(await payload(request,65536))
        if not isinstance(data,dict):
            raise ValueError()
        return await run_in_threadpool(waypoints.catalogue,core.db,key,data)
    except (ValueError,TypeError,KeyError,RecursionError):
        raise HTTPException(422,'Bitte Wegpunkt, Notiz und Besuchszeit prüfen.')


@app.put('/api/metadata')
async def bulk_edit(request:Request):
    try:
        body = json.loads(await payload(request, 4194304))
        result = await run_in_threadpool(metadata.bulk,core.db,body)
    except (KeyError,ValueError,TypeError):
        raise HTTPException(422,'Auswahl und eigene Angaben prüfen.')
    request.app.state.height_wake.set()
    await run_in_threadpool(events.record,'Track',f"Eigene Angaben für {result['count']} Tracks gespeichert.")
    return result


@app.delete('/api/tracks/{key}')
async def remove_track(key:str,request:Request,revision:int):
    await payload(request,0)
    filename = await run_in_threadpool(core.delete_track,key,revision)
    height_checks._gains.pop(key,None)
    request.app.state.height_wake.set()
    await run_in_threadpool(events.record,'Track','Track gelöscht.',filename=filename,track_id=key)
    return {'ok':True}


@app.put('/api/tracks/{key}')
async def edit(key:str,request:Request):
    try:
        body=json.loads(await payload(request,64000))
        meta=body['meta']
        edits = json.dumps(locations.validate(body['location_edits'])) if 'location_edits' in body else None
        with core.db() as c:
            c.execute('BEGIN IMMEDIATE')
            previous = c.execute('SELECT meta FROM tracks WHERE id=?',(key,)).fetchone()
            items = {a['id']:a for a in metadata.catalogue(c)['items']}
            meta = metadata.clean(meta,items,json.loads(previous[0]) if previous else {})
            if not c.execute('''UPDATE tracks SET meta=?,location_edits=coalesce(?,location_edits),
                                revision=revision+1 WHERE id=? AND revision=?''',
                             (json.dumps(meta),edits,key,int(body['revision']))).rowcount:
                raise HTTPException(409,'Track geändert. Bitte Liste neu laden.')
    except (KeyError,ValueError,TypeError):
        raise HTTPException(422,'Ungültige Metadaten')
    request.app.state.height_wake.set()
    return {'ok':True}


@app.post('/api/places')
def find_places(request:Request, q:str, online:bool=False):
    if request.headers.get('x-gpx-action') != '1':
        raise HTTPException(403,'Ungültige Herkunft')
    return places.lookup(q,'online' if online else None)


@app.post('/api/places/local')
async def local_places(request:Request):
    # Avoid recording search fragments in access logs or the activity journal.
    raw = await payload(request,1024)
    try:
        query = raw.decode('utf-8')
    except UnicodeDecodeError:
        raise HTTPException(422,'Ungültiger Ortsname.')
    return await run_in_threadpool(places.lookup,query,'local')


@app.api_route('/favicon.ico', methods=['GET', 'HEAD'], include_in_schema=False)
def favicon():
    return RedirectResponse('/gpx/favicon.svg')


if Path('static').is_dir():
    app.mount('/',StaticFiles(directory='static',html=True))
