import json
from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from .. import settings
from .common import payload

router = APIRouter()


@router.get('/api/settings')
def get_settings():
    return settings.public()


@router.put('/api/settings')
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
