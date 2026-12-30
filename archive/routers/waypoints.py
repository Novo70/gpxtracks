import json
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool
from .. import proximity, waypoints, exports, core
from .common import payload

router = APIRouter()


@router.get('/api/waypoints/{uid}/tracks')
def waypoint_tracks(uid:str):
    return proximity.candidates(uid)


@router.get('/api/tracks/{key}/waypoints/duplicates')
def waypoint_duplicates(key:str,lat:float,lon:float):
    return proximity.duplicates(key,lat,lon)


@router.get('/api/waypoints')
def waypoint_library():
    return waypoints.library(core.db)


@router.post('/api/waypoints')
async def manage_waypoint(request: Request):
    try:
        data = json.loads(await payload(request,4194304))
        if not isinstance(data,dict):
            raise ValueError()
        return await run_in_threadpool(waypoints.library,core.db,data)
    except (ValueError,TypeError,KeyError,RecursionError):
        raise HTTPException(422,'Bitte Wegpunkt und Trackauswahl prüfen.')


@router.get('/api/tracks/{key}/with-waypoints')
def waypoint_download(key:str, notes:bool=False):
    with core.db() as c:
        c.execute('BEGIN')
        row = c.execute('SELECT coalesce(edited,original) FROM tracks WHERE id=?',(key,)).fetchone()
        if not row:
            raise HTTPException(404,'Track nicht gefunden.')
        return Response(exports.with_points(c,key,row[0],notes=notes),media_type='application/gpx+xml',
                        headers={'Content-Disposition':'attachment','Cache-Control':'no-store'})


@router.get('/api/tracks/{key}/waypoints')
def personal_points(key: str):
    return waypoints.catalogue(core.db,key)


@router.post('/api/tracks/{key}/waypoints')
async def update_points(key: str, request: Request):
    try:
        data = json.loads(await payload(request,65536))
        if not isinstance(data,dict):
            raise ValueError()
        return await run_in_threadpool(waypoints.catalogue,core.db,key,data)
    except (ValueError,TypeError,KeyError,RecursionError):
        raise HTTPException(422,'Bitte Wegpunkt, Notiz und Besuchszeit prüfen.')
