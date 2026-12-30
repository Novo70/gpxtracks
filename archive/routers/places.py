from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from .. import core, places, settings, locations, events, route, manual, overpass, local_osm
from .common import payload

router = APIRouter()


@router.get('/api/locations')
def location_status():
    return locations.status()


@router.post('/api/locations/retry')
async def retry_locations(request: Request):
    await payload(request, 0)
    return await run_in_threadpool(locations.retry)


@router.get('/api/locations/tracks')
def location_snapshot():
    with core.db() as c:
        return locations.snapshot(c)


@router.post('/api/tracks/{key}/refresh/{kind}')
async def refresh_track(key:str,kind:str,request:Request):
    await payload(request,0)
    return await run_in_threadpool(manual.enqueue,key,kind)


@router.get('/api/tracks/{key}/route')
def route_details(key:str):
    params = settings.read()
    with core.db() as c:
        if not c.execute('SELECT 1 FROM tracks WHERE id=?',(key,)).fetchone():
            raise HTTPException(404)
        return dict(local_osm.merge(c,key,params,route.details(c,key,params)),blocked=locations.blocked(params),
                    refresh=manual.progress(c,key,params))


@router.get('/api/route/status')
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


@router.post('/api/pause/{kind}')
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


@router.post('/api/route/retry')
async def route_retry(request:Request):
    await payload(request,0)
    provider = settings.area_source(settings.read()['overpass'])
    with core.db() as c:
        c.execute('UPDATE poi_area SET failures=0,retry_at=0,timeouts=0 WHERE provider=? AND retry_at<0',(provider,))
        c.execute('UPDATE route_index SET complete=0 WHERE provider=? AND complete<0',(provider,))
    return {'ok':True}


@router.post('/api/places')
def find_places(request:Request, q:str, online:bool=False):
    if request.headers.get('x-gpx-action') != '1':
        raise HTTPException(403,'Ungültige Herkunft')
    return places.lookup(q,'online' if online else None)


@router.post('/api/places/local')
async def local_places(request:Request):
    # Avoid recording search fragments in access logs or the activity journal.
    raw = await payload(request,1024)
    try:
        query = raw.decode('utf-8')
    except UnicodeDecodeError:
        raise HTTPException(422,'Ungültiger Ortsname.')
    return await run_in_threadpool(places.lookup,query,'local')
