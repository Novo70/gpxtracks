"""One publisher per data volume. Readers keep the old SQLite inode until close."""
import errno
import fcntl
import hashlib
import json
import logging
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import closing, contextmanager
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import HTTPException
import shapely

from . import core, events, settings, catalog

mutex = threading.Lock()
job = {}
wake = threading.Event()


def root():
    return Path(os.getenv('GPX_DATA','data'))/'osm'


def path(key):
    catalog.item(key)
    return root()/(key+'.sqlite')


def installed():
    entries = catalog.entries()
    return {f.stem:f.stat() for f in root().glob('*.sqlite') if f.stem in entries}


def status(compact=False):
    with mutex:
        state = job.copy()
        files = installed()
    with core.db() as c:
        total = c.execute('SELECT count(*) FROM tracks').fetchone()[0]
        ready,errors = c.execute('SELECT count(*),coalesce(sum(error),0) FROM osm_track').fetchone()
    entries,stamp = catalog.snapshot()
    return dict(job=state,ready=ready,total=total,errors=errors,catalog_updated=stamp/1e9,
                regions=[dict(id=k,name=v['name'],state=v['parents']==['germany'],
                              parents=v['parents'],overlaps=v['overlaps'],
                              bytes=files[k].st_size if k in files else 0,
                              updated=files[k].st_mtime if k in files else None)
                         for k,v in entries.items() if not compact or k in files])


@contextmanager
def exclusive():
    root().mkdir(exist_ok=True)
    with (root()/'.lock').open('a') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise HTTPException(409,'Ein anderer Import läuft bereits.')
        yield


def request(key,remove=False):
    target = path(key)
    with mutex:
        if job.get('active'):
            raise HTTPException(409,'Es läuft bereits ein Regionsimport.')
        if remove:
            if not target.is_file():
                raise HTTPException(404,'Die Region ist nicht installiert.')
            with exclusive():
                target.unlink(missing_ok=True)
                invalidate()
            events.record('OSM',catalog.item(key)['name']+' entfernt.')
            job.clear()
        else:
            job.clear()
            job.update(active=True,key=key,phase='Vorgemerkt',queued=True)
            wake.set()
    return {'ok':True}


def invalidate():
    from . import local_osm
    with core.db() as c:
        invalidate_cache(c, local_osm.signature())


def invalidate_cache(c, signature):
    c.execute('DELETE FROM osm_version')
    c.execute('INSERT INTO osm_version VALUES (?)',(signature,))
    c.execute('DELETE FROM osm_track')
    if c.execute("SELECT wert FROM parameter WHERE name='osm_mode'").fetchone()[0]=='hybrid':
        for table in ('route_index','route_sample','track_refresh'):
            c.execute('DELETE FROM '+table)


def progress(phase,received=0,total=0):
    with mutex:
        job.update(phase=phase,received=received,total=total)


class TransferError(ValueError):
    """Retryable download error with a message suitable for the application log."""


def describe(exc):
    if isinstance(exc,HTTPError):
        return f'HTTP {exc.code}'
    if isinstance(exc,URLError):
        return describe(exc.reason)
    if isinstance(exc,TimeoutError):
        return 'Zeitüberschreitung beim Verbindungsaufbau oder Empfang'
    if isinstance(exc,(ConnectionError,IncompleteRead)):
        return 'Verbindung unterbrochen'
    if isinstance(exc,OSError) and exc.errno==errno.ENOSPC:
        return 'Zu wenig freier Speicherplatz'
    if isinstance(exc,PermissionError):
        return 'Keine Schreib- oder Leseberechtigung'
    if isinstance(exc,TransferError) or type(exc) is ValueError:
        return str(exc)
    if isinstance(exc,OSError) and exc.errno:
        return f'Betriebssystemfehler {exc.errno}'
    return f'{type(exc).__name__} · Containerprotokoll prüfen'


def retry(key,stage,stop,operation):
    for attempt in range(1,4):
        if stop.is_set():
            raise InterruptedError()
        progress(stage if attempt==1 else f'{stage} · Versuch {attempt}/3')
        try:
            return operation()
        except (URLError,TimeoutError,ConnectionError,IncompleteRead,TransferError) as exc:
            reason = f'{stage} · {describe(exc)}'
            if attempt==3 or (isinstance(exc,HTTPError) and exc.code not in (408,429,500,502,503,504)):
                raise ValueError(reason) from exc
            pause = 5*attempt
            if isinstance(exc,HTTPError):
                delay = exc.headers.get('Retry-After','')
                if delay:
                    if not re.fullmatch(r'[0-9]{1,3}',delay) or int(delay)>120:
                        raise ValueError(reason+' · später erneut versuchen') from exc
                    pause = max(pause,int(delay))
            progress(f'{reason} · erneuter Versuch in {pause} s')
            events.record('OSM',f'{catalog.item(key)['name']} · {reason} · Versuch {attempt}/3','Warnung')
            if stop.wait(pause):
                raise InterruptedError() from exc


def metadata(url,limit):
    with urlopen(url,timeout=60) as response:
        body = response.read(limit+1)
        if len(body)>limit:
            raise ValueError('Antwort von Geofabrik zu groß')
        length = response.headers.get('Content-Length')
        if not body or (length and len(body)!=int(length)):
            raise TransferError('Unvollständige Antwort')
        return body


def download(key,folder,stop):
    prefix = catalog.prefix(key)

    def boundary():
        try:
            area = shapely.from_geojson(metadata(prefix+'.geojson',16000000))
        except shapely.errors.GEOSException as exc:
            raise TransferError('Ungültige Gebietsgrenze') from exc
        if area.geom_type not in ('Polygon','MultiPolygon') or area.is_empty:
            raise TransferError('Ungültige Gebietsgrenze')
        return area if area.is_valid else shapely.make_valid(area)

    outline = retry(key,'Gebietsgrenze laden',stop,boundary)
    pbf = folder/(key+'.osm.pbf')
    source = prefix+'-latest.osm.pbf'
    total = 0
    etag = None

    def checksum():
        fields = metadata(source+'.md5',4096).split()
        if not fields or not re.fullmatch(rb'[0-9a-fA-F]{32}',fields[0]):
            raise TransferError('Ungültige MD5-Datei')
        return fields[0].decode().lower()

    def transfer():
        nonlocal source,total,etag
        offset = pbf.stat().st_size if pbf.exists() else 0
        headers = {'Accept-Encoding':'identity'}
        if offset and total>offset and etag:
            headers.update({'Range':f'bytes={offset}-','If-Range':etag})
        else:
            offset = 0
        with urlopen(Request(source,headers=headers),timeout=120) as response:
            # Pin the dated URL after the first redirect, including for MD5 and retries.
            source = response.url
            length = int(response.headers.get('Content-Length',0))
            if response.status==206:
                expected = f'bytes {offset}-{total-1}/{total}'
                if (not offset or response.headers.get('Content-Range')!=expected
                        or (length and length!=total-offset) or response.headers.get('ETag',etag)!=etag):
                    pbf.unlink(missing_ok=True)
                    raise TransferError('Unpassender Teilbereich, kompletter Neudownload erforderlich')
            elif response.status==200:
                offset = 0
                total = length
                etag = response.headers.get('ETag')
                if etag and etag.startswith('W/'):
                    etag = None
            else:
                raise TransferError(f'HTTP {response.status}')
            with pbf.open('ab' if offset else 'wb') as out:
                if total and shutil.disk_usage(folder).free < total*1.3-offset:
                    raise ValueError('Zu wenig freier Speicherplatz')
                progress('Download',offset,total)
                while chunk := response.read(1024*1024):
                    if stop.is_set():
                        raise InterruptedError()
                    out.write(chunk)
                    progress('Download',out.tell(),total)
                received = out.tell()
        if not received or (total and received!=total):
            raise TransferError(f'Unvollständig: {received} von {total or "?"} Byte empfangen')

    for check in range(2):
        retry(key,'PBF-Download',stop,transfer)
        expected = retry(key,'Prüfsumme laden',stop,checksum)
        progress('Prüfsumme vergleichen')
        digest = hashlib.md5(usedforsecurity=False)
        with pbf.open('rb') as data:
            while chunk := data.read(1024*1024):
                if stop.is_set():
                    raise InterruptedError()
                digest.update(chunk)
        if digest.hexdigest()==expected:
            return pbf,outline
        message = f'MD5 abweichend ({pbf.stat().st_size} Byte, erwartet {expected}, erhalten {digest.hexdigest()})'
        if check:
            raise ValueError(message+' · Import abgebrochen')
        events.record('OSM',catalog.item(key)['name']+' · '+message+' · einmaliger Neudownload','Warnung')
        pbf.unlink()


def publish(key,stop):
    with exclusive():
        for old in root().glob('.build-*'):
            if old.is_dir() and not old.is_symlink():
                shutil.rmtree(old)
        with tempfile.TemporaryDirectory(prefix='.build-',dir=root()) as tmp:
            folder = Path(tmp)
            pbf,outline = download(key,folder,stop)
            target = folder/'new.sqlite'
            progress('1/5 · Relationen lesen')
            cmd = [sys.executable,'-m','archive.osm_cli','--db',str(target),'build','--pbf',str(pbf)]
            with subprocess.Popen(cmd,stdout=subprocess.PIPE,text=True) as process:
                try:
                    for line in process.stdout:
                        if stop.is_set():
                            raise InterruptedError()
                        msg = json.loads(line)
                        if 'relations' in msg:
                            progress('2/5 · Wege zuordnen')
                        if 'ways' in msg:
                            progress('3/5 · Knoten und Flächen auswerten')
                        if 'incomplete' in msg:
                            progress('4/5 · Index abschließen')
                    if process.wait():
                        raise ValueError('Importprozess fehlgeschlagen, Containerprotokoll prüfen')
                finally:
                    if process.poll() is None:
                        process.kill()
            progress('5/5 · Datenbank prüfen')
            with closing(sqlite3.connect(target)) as db,db:
                if db.execute('PRAGMA integrity_check').fetchone()!=('ok',) or not db.execute(
                        'SELECT 1 FROM locality LIMIT 1').fetchone():
                    raise ValueError('Regionsdatenbank unvollständig')
                db.execute("INSERT INTO metadata VALUES('outline',?)",(outline.wkb,))
            if stop.is_set():
                raise InterruptedError()
            os.replace(target,path(key))
            invalidate()


def run(stop):
    retries = {}
    while not stop.is_set():
        wake.wait(5)
        wake.clear()
        if stop.is_set():
            return
        key = None
        try:
            days = int(settings.read()['osm_days'])
            with mutex:
                if job.pop('queued',False):
                    key = job['key']
                elif days:
                    now = time.time()
                    key = next((k for k,s in sorted(installed().items(),key=lambda i:i[1].st_mtime)
                                if s.st_mtime+days*86400<=now and retries.get(k,0)<now),None)
                    if key:
                        job.clear()
                        job.update(active=True,key=key)
            if not key:
                continue
            events.record('OSM',catalog.item(key)['name']+' · Import gestartet.')
            publish(key,stop)
            progress('Aktualisiert')
            events.record('OSM',catalog.item(key)['name']+' · Import abgeschlossen.')
        except Exception as exc:
            logging.exception('OSM-Import fehlgeschlagen')
            if key:
                retries[key] = time.time()+86400
                message = describe(exc)
                progress('Fehler · '+message)
                events.record('OSM',catalog.item(key)['name']+' · '+message,'Fehler')
        finally:
            if key:
                with mutex:
                    job['active'] = False
