"""Download a consistent snapshot and check a restore without opening the live archive for writes."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import mkdtemp
from shutil import rmtree

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from .core import coord, db
from . import restore, metadata

router = APIRouter(prefix='/api/backup')


def snapshot(path):
    with db() as source, closing(sqlite3.connect(path)) as target:
        source.backup(target)
        target.execute('PRAGMA journal_mode=DELETE')
        if target.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise HTTPException(500,'SQLite-Sicherung konnte nicht geprüft werden.')


@router.get('')
def download():
    directory = Path(mkdtemp(prefix='gpx-backup-'))
    path = directory / 'archive.sqlite'
    try:
        snapshot(path)
        stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%SZ')
        return FileResponse(path, filename=f'gpx-{stamp}.sqlite', media_type='application/octet-stream',
                            headers={'Cache-Control':'no-store'}, background=BackgroundTask(rmtree,directory))
    except BaseException:
        rmtree(directory,ignore_errors=True)
        raise


def inspect(path):
    with path.open('rb') as f:
        if f.read(16) != b'SQLite format 3\x00':
            raise ValueError()
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)) as c:
        c.execute('PRAGMA trusted_schema=OFF')
        c.execute('PRAGMA query_only=ON')
        if c.execute("SELECT type FROM sqlite_schema WHERE name='tracks' AND rootpage>0").fetchone() != ('table',):
            raise ValueError()
        if c.execute('PRAGMA integrity_check(1)').fetchall() != [('ok',)]:
            raise ValueError()
        activities = {}
        if c.execute("SELECT 1 FROM sqlite_schema WHERE name='parameter' AND type='table'").fetchone():
            options = metadata.catalogue(c)
            metadata.validate(options)
            activities = {a['id']:a['name'] for a in options['items']}
        total = 0
        with_meta = 0
        examples = []
        for key,title,filename,meta,segments,size in c.execute(
            'SELECT id,title,filename,meta,segments,length(original) FROM tracks'
        ):
            values = json.loads(meta)
            geometry = json.loads(segments)
            if not isinstance(values,dict) or not all(isinstance(v,str) for v in values.values()) or not isinstance(geometry,list) or not geometry or not size:
                raise ValueError()
            for segment in geometry:
                if not isinstance(segment,list) or not segment:
                    raise ValueError()
                for point in segment:
                    if not isinstance(point,list) or len(point)!=2:
                        raise ValueError()
                    coord(*point)
            digest = hashlib.sha256()
            # Read each original in bounded pieces even when the archive is large.
            for offset in range(1,size+1,1024*1024):
                chunk = c.execute('SELECT substr(original,?,?) FROM tracks WHERE id=?',(offset,1024*1024,key)).fetchone()[0]
                digest.update(chunk)
            if digest.hexdigest()!=key:
                raise ValueError()
            total+=1
            with_meta+=bool(any(values.values()))
            if len(examples)<5:
                if 'Aktivität' in values:
                    values['Aktivität'] = activities.get(values['Aktivität'],'Unbekannt')
                examples.append({'name':values.get('Trackname') or title,'filename':filename,'metadata':values})
        return {'tracks':total,'with_metadata':with_meta,'examples':examples}


@router.post('/check')
async def check(request: Request):
    if request.headers.get('x-gpx-action') != '1':
        raise HTTPException(403,'Ungültige Herkunft')
    length = request.headers.get('content-length','')
    if len(length)>20:
        raise HTTPException(413,'Sicherung zu groß.')
    if length.isdecimal():
        restore.check_size(int(length))
    session = request.app.state.restore
    with session.stage() as path:
        with path.open('wb') as target:
            size = 0
            async for chunk in request.stream():
                size += len(chunk)
                restore.check_size(size)
                await run_in_threadpool(target.write,chunk)
        return await run_in_threadpool(session.preview)


@router.get('/previous')
def previous():
    path = restore.previous()
    if not path.is_file():
        raise HTTPException(404,'Noch keine Rücksicherung durchgeführt.')
    return FileResponse(path, filename='vor-wiederherstellung.sqlite',
                        media_type='application/octet-stream', headers={'Cache-Control':'no-store'})
