import json
from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from .. import track_quality, height_checks, core, settings, elevation
from .common import payload

router = APIRouter()


@router.get('/api/gains')
def track_gains():
    with core.db() as c:
        return height_checks.gains(c, settings.read())


@router.get('/api/height-checks')
def height_snapshot():
    with core.db() as c:
        return height_checks.snapshot(c)


@router.post('/api/tracks/{key}/height-review')
async def review_heights(key:str,request:Request):
    try:
        reviewed = json.loads(await payload(request,64))
    except ValueError:
        reviewed = None
    if not isinstance(reviewed,bool):
        raise HTTPException(422,'Ungültiger Prüfstatus.')
    return await run_in_threadpool(height_checks.review,key,reviewed)


@router.post('/api/tracks/{key}/quality-review')
async def review_quality(key: str, request: Request):
    try:
        data = json.loads(await payload(request, 256))
    except ValueError:
        data = None
    if (not isinstance(data, dict) or data.get('kind') not in track_quality.KINDS
            or type(data.get('revision')) is not int or type(data.get('reviewed')) is not bool):
        raise HTTPException(422, 'Ungültiger Prüfstatus.')
    return await run_in_threadpool(track_quality.review, key, data['kind'], data['revision'], data['reviewed'])


@router.get('/api/tracks/{key}/elevation')
def elevation_profile(key: str):
    with core.db() as c:
        row = c.execute('SELECT coalesce(edited,original) FROM tracks WHERE id=?', (key,)).fetchone()
    if not row:
        raise HTTPException(404)
    params = settings.read()
    return elevation.profile(row[0],int(params['elevation_window']),int(params['elevation_threshold']),
                             params['elevation_enabled']=='1',timeline=True)
