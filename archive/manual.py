"""Explicit refreshes use the existing workers, quotas and shared caches."""
import json
import time

from fastapi import HTTPException

from . import local_osm, core, locations, route, settings, events


def init():
    with core.db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS track_refresh (
            id TEXT, kind TEXT, target TEXT, intermediate INTEGER, status TEXT,
            PRIMARY KEY(id,kind,target));
        CREATE INDEX IF NOT EXISTS refresh_pending ON track_refresh(kind,status);
        """)


def enqueue(key,kind):
    if kind not in ('places','pois'):
        raise HTTPException(404)
    with core.db() as c:
        c.execute('BEGIN IMMEDIATE')
        params = settings.read()
        row = c.execute('SELECT segments FROM tracks WHERE id=?',(key,)).fetchone()
        if not row:
            raise HTTPException(404,'Track nicht gefunden.')
        if params['osm_mode']=='local':
            raise HTTPException(409,'Online-Ergänzung ist ausgeschaltet.')
        if not params['reverse' if kind=='places' else 'overpass']:
            raise HTTPException(422,'Bitte zuerst den Dienst in den Einstellungen aktivieren.')
        if kind=='places' and locations.blocked(params):
            raise HTTPException(422,'API-Schlüssel prüfen.')
        if c.execute("SELECT 1 FROM track_refresh WHERE id=? AND kind=? AND status='open'",
                     (key,kind)).fetchone():
            raise HTTPException(409,'Suche läuft bereits.')
        segments = json.loads(row[0])
        if kind=='places':
            ends = [f'{lat:.3f},{lon:.3f}' for lat,lon in (segments[0][0],segments[-1][-1])]
            c.execute('INSERT OR IGNORE INTO track_ends VALUES (?,?,?)',(key,*ends))
            targets = dict.fromkeys(ends,0)
            if params['route_places']=='1':
                for _,_,(lat,lon) in route.samples(segments,int(params['sample_m'])):
                    targets.setdefault(f'{lat:.3f},{lon:.3f}',1)
            allowed = local_osm.allow_point(params)
            targets = {point:flag for point,flag in targets.items() if allowed(point)}
            c.executemany('INSERT OR IGNORE INTO locality(provider,point,zoom) VALUES (?,?,?)',
                          ((params['reverse'],point,14 if flag else 10) for point,flag in targets.items()))
        else:
            targets = {}
            queue = local_osm.cells(segments,params)
            for cell in queue:
                row = c.execute('SELECT data FROM poi_area WHERE provider=? AND cell=?',
                                (settings.area_source(params['overpass']),cell)).fetchone()
                if row and row[0]=='split':
                    queue.extend(f'{cell}:{i}' for i in range(4))
                else:
                    targets[cell] = 0
        if not targets:
            raise HTTPException(409,'Der Track ist lokal abgedeckt.')
        c.execute('DELETE FROM track_refresh WHERE id=? AND kind=?',(key,kind))
        c.executemany("INSERT INTO track_refresh VALUES (?,?,?,?,'open')",
                      ((key,kind,target,flag) for target,flag in targets.items()))
    events.record('Strecke',('Ortssuche' if kind=='places' else 'POI-Suche')+
                  f' manuell gestartet ({len(targets)} Abfragen).',track_id=key)
    return {'total':len(targets)}


def progress(c,key,params):
    result = {}
    for kind,provider in [('places',params['reverse']),('pois',params['overpass'])]:
        total, pending, errors = c.execute("""SELECT count(*),sum(status='open'),sum(status='error')
            FROM track_refresh WHERE id=? AND kind=?""",(key,kind)).fetchone()
        if total:
            limit = c.execute('SELECT until FROM places_limit WHERE provider=?',(provider,)).fetchone()
            result[kind] = dict(total=total,pending=pending,errors=errors,
                                wait=max(0,int(limit[0]-time.time())) if pending and limit else 0)
    if result.get('pois',{}).get('pending'):
        result['pois']['wait'] = route.budget(c,settings.area_source(params['overpass']),params)['wait']
    return result
