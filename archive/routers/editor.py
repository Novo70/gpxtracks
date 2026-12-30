import json
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool
from .. import track_editor, core
from .common import payload

router = APIRouter()


@router.get('/api/tracks/{key}/editor')
def editor(key:str):
    return track_editor.editor(key)


@router.post('/api/tracks/{key}/editor')
async def change_track(key:str,request:Request,save:bool=False):
    try:
        body = json.loads(await payload(request,64*1024*1024))
        result = await run_in_threadpool(track_editor.apply,key,body,save)
        if save:
            request.app.state.height_wake.set()
        return result
    except (ValueError,TypeError,IndexError,KeyError,AttributeError,OverflowError):
        raise HTTPException(422,'Bitte Trackpunkte, Höhen und Zeiten prüfen.')


@router.get('/api/tracks/{key}/edited')
def edited(key:str):
    with core.db() as c:
        row=c.execute('SELECT edited FROM tracks WHERE id=?',(key,)).fetchone()
        if not row or not row[0]:
            raise HTTPException(404)
        return Response(row[0],media_type='application/gpx+xml',headers={'Content-Disposition':'attachment'})
