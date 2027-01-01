import json
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool
from .. import kml, waypoints, metadata, exports, height_checks, core, settings, overview, locations, events, route
from .common import payload
from ..geometry import restrict

router = APIRouter()


@router.get('/api/overview')
def previews():
    return overview.all_tracks()


@router.post('/api/import')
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


@router.get('/api/tracks')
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
        limits = metadata.speed_limits(activities.values())
        threshold = int(params['loop_m'])
        text = q.casefold()
        extra = route.search(c,params,text) if q else set()
        if q:
            extra.update(key for key,note in c.execute("SELECT track_id,note FROM track_waypoints WHERE note<>''")
                         if text in note.casefold())
        sql = ('SELECT edited IS NOT NULL AS edited,time_note,gap_m,id,filename,title,start,finish,km,meta,revision,location_edits'
               + (',description' if text else '') + (',segments' if geo else '')
               + ' FROM tracks' + (restrict(c,point,radius) if geo else '') + ' ORDER BY start DESC,filename')
        for t in c.execute(sql):
            item=dict(t)
            item['height_check'] = checks.get(item['id'])
            item['loop'] = None if item['gap_m'] is None else item['km'] > 0 and item['gap_m'] <= threshold
            item['location_edits'] = json.loads(item['location_edits'])
            item['locations'] = info.get(item['id'], {})
            for end in locations.ENDS:
                item[end] = item['locations'].get(end, {}).get('label')
            meta=item['meta']=metadata.visible(json.loads(item['meta']))
            item['max_speed'] = limits.get(meta.get('Aktivität'))
            item['activity'] = activities.get(meta.get('Aktivität'),{}).get('name','')
            description = item.pop('description', '')
            if text and item['id'] not in extra:
                searchable = [v for k,v in meta.items() if k!='Aktivität']
                fields = [item['title'],item['filename'],description or '',item['origin'] or '',
                          item['destination'] or '',item['activity'],*searchable]
                if text not in ' '.join(fields).casefold():
                    continue
            if geo:
                distance = core.distance_km(json.loads(item.pop('segments')),point)
                if distance > radius:
                    continue
                item['distance_km'] = distance
            result.append(item)
        if geo:
            result.sort(key=lambda t: t['distance_km'])
        return result


@router.get('/api/tracks/{key}/geometry')
def geometry(key:str):
    with core.db() as c:
        row=c.execute('SELECT segments FROM tracks WHERE id=?',(key,)).fetchone()
        if not row: raise HTTPException(404)
        return Response(row[0],media_type='application/json')


@router.get('/api/tracks/{key}/kml')
def export_kml(key: str, include_waypoints: bool = False):
    with core.db() as c:
        c.execute('BEGIN')
        row = c.execute('SELECT title,meta,segments FROM tracks WHERE id=?', (key,)).fetchone()
        if not row:
            raise HTTPException(404)
        points = waypoints.points(c, key) if include_waypoints else []
    return Response(kml.render(row, points), media_type='application/vnd.google-earth.kml+xml',
                    headers={'Content-Disposition': 'attachment', 'Cache-Control': 'no-store'})


@router.get('/api/tracks/{key}/original')
def original(key:str):
    with core.db() as c:
        row=c.execute('SELECT original FROM tracks WHERE id=?',(key,)).fetchone()
        if not row: raise HTTPException(404)
        return Response(row[0],media_type='application/gpx+xml',headers={'Content-Disposition':'attachment'})


@router.post('/api/export')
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


@router.put('/api/metadata')
async def bulk_edit(request:Request):
    try:
        body = json.loads(await payload(request, 4194304))
        result = await run_in_threadpool(metadata.bulk,core.db,body)
    except (KeyError,ValueError,TypeError):
        raise HTTPException(422,'Auswahl und eigene Angaben prüfen.')
    request.app.state.height_wake.set()
    await run_in_threadpool(events.record,'Track',f"Eigene Angaben für {result['count']} Tracks gespeichert.")
    return result


@router.delete('/api/tracks/{key}')
async def remove_track(key:str,request:Request,revision:int):
    await payload(request,0)
    filename = await run_in_threadpool(core.delete_track,key,revision)
    height_checks._gains.pop(key,None)
    request.app.state.height_wake.set()
    await run_in_threadpool(events.record,'Track','Track gelöscht.',filename=filename,track_id=key)
    return {'ok':True}


@router.put('/api/tracks/{key}')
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


@router.get('/api/tracks/{key}/details')
def details(key: str):
    with core.db() as c:
        row = c.execute('SELECT description,gpx_extra FROM tracks WHERE id=?', (key,)).fetchone()
    if row is None:
        raise HTTPException(404, 'Track nicht gefunden.')
    return dict(row)
