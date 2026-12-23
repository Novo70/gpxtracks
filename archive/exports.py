"""NAS operations stay below one mount. Never accept host paths from the browser."""
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import logging
import os
from pathlib import Path
import re
from shutil import copyfileobj, rmtree
import sqlite3
import stat
from tempfile import TemporaryDirectory, mkdtemp
import threading
from uuid import uuid4
from zipfile import ZipFile, ZIP_DEFLATED
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

import xml.etree.ElementTree as ET
from .gpx_xml import serialize
from . import waypoints, backup, core, events, settings, restore

router = APIRouter(prefix='/api/backup')
ROOT = '/backup'
lock = threading.Lock()
MODES = ('edited','current','original')
DB_NAME = re.compile(r'gpxTracks_[0-9]{8}_[0-9]{6}_[a-f0-9]{8}\.sqlite')
DIR = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY


def init():
    with core.db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS nas_file(
          folder TEXT, name TEXT, owner TEXT, digest TEXT, size INTEGER,
          modified INTEGER, created TEXT, version INTEGER, PRIMARY KEY(folder,name));
        CREATE TABLE IF NOT EXISTS export_queue(id TEXT PRIMARY KEY, revision INTEGER);
        CREATE TABLE IF NOT EXISTS backup_period(folder TEXT PRIMARY KEY, period TEXT);
        ''')


def folder(p,kind,year=''):
    return '/'.join(filter(None,[p['backup_path'],p['backup_'+kind],year]))


@contextmanager
def directory(path,create=False):
    # Anchor every operation to a directory descriptor, including nested folders.
    fd = os.open(ROOT,DIR)
    try:
        for part in path.split('/')[2:]:
            if not part or part in ('.','..'):
                raise ValueError('Ungültiger Ordner.')
            if create:
                try:
                    os.mkdir(part,0o750,dir_fd=fd)
                except FileExistsError:
                    pass
            child = os.open(part,DIR,dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def exists(fd,name):
    try:
        return os.stat(name,dir_fd=fd,follow_symlinks=False)
    except FileNotFoundError:
        return None


def readable(fd,name):
    handle = os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
    if not stat.S_ISREG(os.fstat(handle).st_mode):
        os.close(handle)
        raise ValueError('Keine reguläre Datei.')
    return os.fdopen(handle,'rb')


def checksum(stream):
    digest = sha256()
    for block in iter(lambda:stream.read(1024*1024),b''):
        digest.update(block)
    return digest.hexdigest()


def owned(fd,row):
    info = exists(fd,row['name'])
    if (not info or not stat.S_ISREG(info.st_mode) or info.st_nlink!=1
            or info.st_size!=row['size'] or info.st_mtime_ns!=row['modified']):
        return False
    with readable(fd,row['name']) as f:
        return checksum(f)==row['digest']


@contextmanager
def temporary(fd):
    name = '.gpx-'+uuid4().hex+'.tmp'
    handle = os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o640,dir_fd=fd)
    try:
        with os.fdopen(handle,'wb') as f:
            yield name,f
    finally:
        try:
            os.unlink(name,dir_fd=fd)
        except FileNotFoundError:
            pass


def publish(fd,path,name,owner,version,source,digest,previous=None):
    with temporary(fd) as (tmp,f):
        copyfileobj(source,f,1024*1024)
        f.flush()
        os.fsync(f.fileno())
        if previous:
            if not owned(fd,previous):
                raise ValueError('Zieldatei wurde außerhalb von gpxTracks geändert.')
            os.replace(tmp,name,src_dir_fd=fd,dst_dir_fd=fd)
        else:
            # Atomic publication without replacing a concurrently created file.
            os.link(tmp,name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
    info = exists(fd,name)
    with core.db() as c:
        c.execute('INSERT OR REPLACE INTO nas_file VALUES(?,?,?,?,?,?,?,?)',
                  (path,name,owner,digest,info.st_size,info.st_mtime_ns,
                   datetime.now(timezone.utc).isoformat(),version))


def database(p,period=None):
    path = folder(p,'db')
    name = datetime.now(ZoneInfo('Europe/Berlin')).strftime('gpxTracks_%Y%m%d_%H%M%S_')+uuid4().hex[:8]+'.sqlite'
    with directory(path,True) as fd, TemporaryDirectory() as tmp:
        target = Path(tmp)/'archive.sqlite'
        backup.snapshot(target)
        with target.open('rb') as f:
            digest = checksum(f)
            f.seek(0)
            publish(fd,path,name,'scheduled' if period else 'manual',0,f,digest)
        if period:
            with core.db() as c:
                c.execute('INSERT OR REPLACE INTO backup_period VALUES(?,?)',(path,period))
                rows = list(c.execute("""SELECT * FROM nas_file WHERE folder=? AND owner='scheduled'
                                         ORDER BY created DESC""",(path,)))
                kept = 0
                for row in rows:
                    if not DB_NAME.fullmatch(row['name']) or not owned(fd,row):
                        continue
                    kept += 1
                    if kept>int(p['backup_keep']):
                        os.unlink(row['name'],dir_fd=fd)
                        c.execute('DELETE FROM nas_file WHERE folder=? AND name=?',(path,row['name']))
    events.record('Sicherung','Automatische NAS-Sicherung erstellt.' if period else 'NAS-Sicherung erstellt.',filename=name)
    return {'name':name}


def list_db(p):
    path = folder(p,'db')
    try:
        with directory(path) as fd, core.db() as c:
            known = {row['name']:row['created'] for row in c.execute(
                "SELECT name,created FROM nas_file WHERE folder=? AND owner IN ('manual','scheduled')",(path,))}
            files = []
            for name in os.listdir(fd):
                if not name.lower().endswith('.sqlite') or name.startswith('.') or not name.isprintable():
                    continue
                info = exists(fd,name)
                if info and stat.S_ISREG(info.st_mode) and info.st_nlink==1:
                    created = known.get(name) or datetime.fromtimestamp(info.st_mtime,timezone.utc).isoformat()
                    files.append(dict(name=name,size=info.st_size,created=created,registered=name in known))
            return sorted(files,key=lambda f:f['created'],reverse=True)
    except FileNotFoundError:
        return []


def check_db(p,name,session):
    if not any(r['name']==name for r in list_db(p)):
        raise ValueError('Sicherung nicht gefunden.')
    with directory(folder(p,'db')) as fd, readable(fd,name) as src, session.stage() as target:
        restore.check_size(os.fstat(src.fileno()).st_size)
        with target.open('wb') as f:
            while chunk := src.read(1024**2):
                restore.check_size(f.tell()+len(chunk))
                f.write(chunk)
        result = session.preview()
    events.record('Sicherung','Wiederherstellungsprobe bestanden.',filename=name)
    return result


def selection(c,p,mode,key=None):
    if mode not in MODES:
        raise ValueError('Unbekannte Auswahl.')
    sql = """SELECT id,filename,start,edited IS NOT NULL AS changed,
             (SELECT max(revision) FROM track_edits WHERE track_edits.id=tracks.id) AS version
             FROM tracks WHERE (? IS NULL OR id=?) ORDER BY id"""
    for row in c.execute(sql,(key,key)):
        if mode=='edited' and not row['changed']:
            continue
        edited = mode!='original' and row['changed']
        year = ''
        if p['backup_year']=='1':
            date = row['start'] or ''
            year = date[:4] if re.match(r'[0-9]{4}-',date) else 'Ohne Datum'
        title = re.sub(r'[^\w .()-]','_',row['filename'][:-4]).strip(' .') or 'Track'
        title = title.encode()[:130].decode(errors='ignore')
        suffix = p['backup_suffix'] if edited else ''
        owner = row['id']+('-edit' if edited else '-original')
        yield row['id'],owner,row['version'] if edited else 0,year,title,suffix


def filename(title,suffix,n,key):
    return title+('' if not n else '_'+key[:10]+('' if n==1 else '_'+str(n)))+suffix+'.gpx'


def raw(c,key,version):
    column = 'edited' if version else 'original'
    return c.execute('SELECT '+column+' FROM tracks WHERE id=?',(key,)).fetchone()[0]


def save_gpx(p,mode,key=None):
    saved = skipped = unchanged = 0
    with core.db() as c:
        c.execute('BEGIN')
        for track,owner,version,year,title,suffix in selection(c,p,mode,key):
            path = folder(p,'gpx',year)
            with directory(path,True) as fd:
                data = raw(c,track,version)
                digest = sha256(data).hexdigest()
                previous = None
                for n in range(10000):
                    name = filename(title,suffix,n,track)
                    if not exists(fd,name):
                        break
                    row = c.execute('SELECT * FROM nas_file WHERE folder=? AND name=? AND owner=?',
                                    (path,name,owner)).fetchone()
                    if row and owned(fd,row):
                        previous = row
                        break
                else:
                    raise ValueError('Zu viele gleichnamige Dateien.')
                if previous and previous['digest']==digest:
                    unchanged += 1
                elif previous and p['backup_replace']!='1' and key is None:
                    skipped += 1
                else:
                    publish(fd,path,name,owner,version,BytesIO(data),digest,previous)
                    saved += 1
    events.record('Sicherung',f'GPX-Export auf NAS · {saved} geschrieben, {unchanged} unverändert, {skipped} übersprungen.',track_id=key)
    return dict(saved=saved,unchanged=unchanged,skipped=skipped)


POINT_SUFFIX = {'waypoints':'_mit_Wegpunkten','visits':'_mit_Wegpunkten_und_Besuchsnotizen'}


def with_points(c,key,data,*,notes=False):
    points = waypoints.points(c,key)
    if not points:
        return data
    root = ET.fromstring(data)
    prefix = root.tag[:-3]
    # Insert after metadata and existing waypoints, before routes, tracks or extensions.
    index = next((i for i,node in enumerate(root)
                  if node.tag in (prefix+'rte',prefix+'trk',prefix+'extensions')),len(root))
    # Older archives can contain control characters that XML 1.0 cannot represent.
    def text(value):
        return waypoints.INVALID_XML.sub('�',value)

    categories = dict(c.execute('SELECT id,name FROM waypoint_categories'))
    for i,point in enumerate(points):
        node = ET.Element(prefix+'wpt',lat=f"{point['latitude']:.9f}",lon=f"{point['longitude']:.9f}")
        if point['elevation'] is not None:
            ET.SubElement(node,prefix+'ele').text = str(point['elevation'])
        ET.SubElement(node,prefix+'name').text = text(point['name'])
        if notes and point['note']:
            ET.SubElement(node,prefix+'cmt').text = text(point['note'])
        if point['description']:
            ET.SubElement(node,prefix+'desc').text = text(point['description'])
        ET.SubElement(node,prefix+'type').text = text(categories[point['category_id']])
        root.insert(index+i,node)
    return serialize(root)


@router.get('/zip')
def download_zip(mode:str='edited'):
    return make_zip(mode)


def make_zip(mode,ids=None):
    tmp = Path(mkdtemp(prefix='gpx-export-'))
    try:
        target = tmp/'Tracks.zip'
        names = set()
        p = settings.read()
        with core.db() as c, ZipFile(target,'w',ZIP_DEFLATED) as z:
            c.execute('BEGIN')
            include_points = mode in POINT_SUFFIX
            for track,_,version,year,title,suffix in selection(c,p,'current' if include_points else mode):
                if ids is not None and track not in ids:
                    continue
                if include_points:
                    suffix = POINT_SUFFIX[mode]
                for n in range(len(names)+1):
                    name = '/'.join(filter(None,[year,filename(title,suffix,n,track)]))
                    if name.casefold() not in names:
                        break
                names.add(name.casefold())
                data = raw(c,track,version)
                z.writestr(name,with_points(c,track,data,notes=mode=='visits') if include_points else data)
            if ids is not None and len(names)!=len(ids):
                raise HTTPException(409,'Auswahl geändert. Bitte Trackliste neu laden.')
        events.record('Sicherung',f'ZIP-Export erstellt · {len(names)} Tracks.')
        scope = 'Alle' if ids is None else 'Auswahl'
        label = {'edited':'Nur_Bearbeitete','original':scope+'_Originale','current':scope+'_Aktuell'}
        label.update({key:scope+suffix for key,suffix in POINT_SUFFIX.items()})
        return FileResponse(target,filename='gpxTracks_'+label[mode]+'.zip',media_type='application/zip',
                            headers={'Cache-Control':'no-store'},background=BackgroundTask(rmtree,tmp))
    except BaseException as exc:
        rmtree(tmp,ignore_errors=True)
        events.record('Sicherung','ZIP-Export fehlgeschlagen.','Fehler')
        if isinstance(exc,ValueError):
            raise HTTPException(422,str(exc)) from exc
        raise


@router.get('/status')
def status():
    p = settings.read()
    files,available = [],False
    try:
        with directory('/backup'):
            available = True
        files = list_db(p)
    except OSError:
        available = False
    with core.db() as c:
        total = c.execute('SELECT count(*) FROM tracks').fetchone()[0]
        pending = c.execute('SELECT count(*) FROM export_queue').fetchone()[0]
        done = set()
        for row in c.execute("SELECT * FROM nas_file WHERE version>0"):
            if not row['name'].endswith(p['backup_suffix']+'.gpx'):
                continue
            if row['folder'] not in (folder(p,'gpx'),folder(p,'gpx','Ohne Datum')) and not re.fullmatch(
                    re.escape(folder(p,'gpx'))+r'/[0-9]{4}',row['folder']):
                continue
            try:
                with directory(row['folder']) as fd:
                    info = exists(fd,row['name'])
                    if (info and stat.S_ISREG(info.st_mode) and info.st_size==row['size']
                            and info.st_mtime_ns==row['modified']):
                        done.add((row['folder'],row['owner'],row['version']))
            except OSError:
                continue
        edited = changed = 0
        for _,owner,version,year,_,_ in selection(c,p,'edited'):
            edited += 1
            changed += (folder(p,'gpx',year),owner,version) not in done
    return dict(available=available,files=files,total=total,previous=restore.previous().is_file(),
                internal=os.getenv('GPX_BACKUP_EXTERNAL')=='',max_mib=restore.limit()//1024**2,
                edited=edited,changed=changed,pending=pending)


def probe(p):
    for kind in ('db','gpx'):
        with directory(folder(p,kind),True) as fd, temporary(fd) as (tmp,f):
            f.write(b'gpxTracks')
            f.flush()
            os.fsync(f.fileno())
            link = tmp+'.test'
            os.link(tmp,link,src_dir_fd=fd,dst_dir_fd=fd)
            os.unlink(link,dir_fd=fd)
    return dict(ok=True)


@router.post('/nas/{action}')
def nas(action:str,request:Request,body:dict):
    if request.headers.get('x-gpx-action')!='1':
        raise HTTPException(403,'Ungültige Herkunft')
    if not lock.acquire(False):
        raise HTTPException(409,'Eine NAS-Aktion läuft bereits. Bitte kurz warten.')
    try:
        if action=='probe':
            return probe(settings.backup_options(body))
        p = settings.backup_options(settings.read())
        if action=='database':
            return database(p)
        if action=='gpx':
            return save_gpx(p,body.get('mode'))
        if action=='check' and isinstance(body.get('name'),str):
            return check_db(p,body['name'],request.app.state.restore)
        raise ValueError('Aktion prüfen.')
    except HTTPException:
        raise
    except (ValueError,OSError,sqlite3.Error) as exc:
        events.record('Sicherung','NAS-Aktion fehlgeschlagen. Zielverzeichnis und Speicherplatz prüfen.','Fehler')
        raise HTTPException(422,str(exc) if isinstance(exc,ValueError) else
                            'NAS-Aktion fehlgeschlagen. Freigabe /backup, Schreibrechte und Speicherplatz prüfen.') from exc
    finally:
        lock.release()


def period(p,now):
    interval = p['backup_schedule']
    if interval=='off' or now.strftime('%H:%M')<p['backup_time']:
        return None
    if interval=='weekly' and now.weekday()!=0 or interval=='monthly' and now.day!=1:
        return None
    return now.date().isoformat()


def tick(now):
    p = settings.backup_options(settings.read())
    due = period(p,now)
    with core.db() as c:
        if due and c.execute('SELECT 1 FROM backup_period WHERE folder=? AND period=?',
                             (folder(p,'db'),due)).fetchone():
            due = None
        queue = list(c.execute('SELECT id,revision FROM export_queue LIMIT 20'))
    # A full or inaccessible database folder must not block GPX work.
    failure = None
    if due:
        try:
            database(p,due)
        except (OSError,sqlite3.Error,HTTPException,ValueError) as exc:
            failure = exc
    if p['backup_auto_gpx']=='1':
        for key,revision in queue:
            try:
                save_gpx(p,'edited',key)
            except (OSError,sqlite3.Error,ValueError) as exc:
                failure = exc
                continue
            with core.db() as c:
                c.execute('DELETE FROM export_queue WHERE id=? AND revision=?',(key,revision))
    if failure:
        raise failure


def run(stop):
    while not stop.wait(5):
        if not lock.acquire(False):
            continue
        failed = False
        try:
            tick(datetime.now(ZoneInfo('Europe/Berlin')))
        except Exception:
            failed = True
            logging.exception('Automatische Sicherung oder GPX-Export fehlgeschlagen')
            events.record('Sicherung','Automatische NAS-Aktion fehlgeschlagen. Neuer Versuch in fünf Minuten.','Fehler')
        finally:
            lock.release()
        if failed:
            stop.wait(295)
