from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from .. import core, regions, catalog
from .common import payload

router = APIRouter()


@router.get('/api/osm')
def osm_status(compact:bool=False):
    return regions.status(compact)


@router.post('/api/osm/catalog')
async def refresh_catalog(request:Request):
    await payload(request,0)
    return await run_in_threadpool(catalog.refresh)


@router.post('/api/osm/{key}/{action}')
async def osm_action(key:str,action:str,request:Request):
    await payload(request,0)
    if action=='size':
        return await run_in_threadpool(catalog.size,key)
    if action not in ('update','remove'):
        raise HTTPException(404)
    return await run_in_threadpool(regions.request,key,action=='remove')


@router.post('/api/osm/reindex')
async def osm_reindex(request:Request):
    await payload(request,0)
    with core.db() as c:
        c.execute('DELETE FROM osm_track')
    return {'ok':True}
