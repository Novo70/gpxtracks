"""Local track results and the geographical boundary for optional online lookups."""
from contextlib import closing, ExitStack
from functools import lru_cache
import json
import logging
import math
import shapely

from . import core, categories, events, settings, regions, catalog


def version():
    return tuple(sorted((str(regions.path(k)),s.st_mtime_ns,s.st_size) for k,s in regions.installed().items()))


@lru_cache(maxsize=2)
def outlines(files):
    from .osm_query import readonly, APPLICATION_ID
    from pathlib import Path
    result = {}
    for filename,_,_ in files:
        with closing(readonly(Path(filename))) as db:
            if db.execute('PRAGMA application_id').fetchone()[0]!=APPLICATION_ID:
                raise ValueError('Keine OSM-Regionsdatei')
            row = db.execute("SELECT value FROM metadata WHERE key='outline'").fetchone()
            if row:
                area = shapely.from_wkb(row[0])
            elif Path(filename).stem=='hessen':
                # Pilot files predate the download polygon.
                area = shapely.union_all([shapely.from_wkb(r[0]) for r in db.execute(
                    "SELECT shape FROM feature WHERE code='municipality'")])
            else:
                raise ValueError('Gebietsgrenze fehlt')
            shapely.prepare(area)
            result[Path(filename)] = area
    return result


def covered(areas,lat,lon):
    return any(shapely.intersects_xy(area,lon,lat) for area in areas.values())


def allow_point(params):
    mode = params['osm_mode']
    if mode!='hybrid':
        return lambda point: mode=='online'
    areas = outlines(version())
    return lambda point: not covered(areas,*map(float,point.split(',')))


def cells(parts,params):
    from . import route
    if params['osm_mode']=='online':
        return route.cells_for(parts)
    if params['osm_mode']=='local':
        return []
    areas = outlines(version())
    return sorted({f'{math.floor(lat*10)},{math.floor(lon*10)}'
                   for _,_,(lat,lon) in route.samples(parts,100) if not covered(areas,lat,lon)})


def init():
    with core.db() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS osm_track(
            id TEXT PRIMARY KEY, result TEXT, error INTEGER NOT NULL DEFAULT 0)''')
        c.execute('CREATE TABLE IF NOT EXISTS osm_version (signature TEXT PRIMARY KEY)')
    synchronize()


def signature(files=None):
    return json.dumps({'files':version() if files is None else files,'analysis':2})


def synchronize():
    with core.db() as c:
        files = version()
        current = signature(files)
        # Upgrade cached endpoints without resetting hybrid online jobs for unchanged files.
        if c.execute('UPDATE osm_version SET signature=? WHERE signature=?',
                     (current,json.dumps(files))).rowcount:
            c.execute('DELETE FROM osm_track')
        changed = not c.execute('SELECT 1 FROM osm_version WHERE signature=?',(current,)).fetchone()
    if changed:
        regions.invalidate()


class Sources:
    """Expose read queries over multiple overlapping spatial indexes."""
    def __init__(self,connections):
        self.connections = connections

    def execute(self,sql,args=()):
        if 'sqlite_master' in sql:
            return self.connections[0].execute(sql,args)
        seen = set()
        for_db = (db.execute(sql,args) for db in self.connections)
        def rows():
            for cursor in for_db:
                for row in cursor:
                    if row[0] not in seen:
                        seen.add(row[0])
                        yield row
        return rows()


def analyze(parts,radius,files):
    from . import osm_query, osm_places, route
    areas = outlines(files)
    coords = [(lon,lat) for _,_,(lat,lon) in route.samples(parts,100)]
    points = shapely.points(coords)
    mask = shapely.is_empty(points)
    selected = []
    for path,area in areas.items():
        inside = shapely.covers(area,points)
        if inside.any() or shapely.dwithin(area,points,max(radius,1000)/55000).any():
            selected.append(path)
            mask |= inside
    entries = catalog.entries()
    # Prefer the smallest administrative level when the parent is installed too.
    selected.sort(key=lambda p:(-len(entries[p.stem]['parents']),areas[p].area))
    result = dict(regions=[entries[p.stem]['name'] for p in selected],missing=int((~mask).sum()),
                  places=[],towns=[],pois=[],municipalities=[],ends={})
    if not mask.any():
        result['regions'] = []
        return result
    with ExitStack() as stack:
        db = Sources([stack.enter_context(closing(osm_query.readonly(p))) for p in selected])
        candidates,municipalities,_ = osm_query.lookup(db,parts)
        places,towns = osm_places.place_results(db,parts,radius)
        result.update(places=places,municipalities=municipalities,pois=route.match(parts,candidates,1000),
                      towns=[dict(t,label=t['name'],local=True) for t in towns])
        for end,point in [('origin',parts[0][0]),('destination',parts[-1][-1])]:
            owners = [p for p in selected if covered({p:areas[p]},*point)]
            if not owners:
                continue
            key = owners[0].stem
            name = osm_places.endpoint_name(db,point,radius)
            record = entries[key]
            if record['parents']:
                fields = dict(country=entries[record['parents'][-1]]['name'],region=record['name'])
            else:
                fields = dict(country=record['name'])
            if name:
                fields['town'] = name
            result['ends'][end] = fields
    return result


def index_next():
    params = settings.read()
    if params['osm_mode']=='online':
        return False
    files = version()
    with core.db() as c:
        row = c.execute('''SELECT id,segments FROM tracks WHERE id NOT IN
                           (SELECT id FROM osm_track) ORDER BY start DESC LIMIT 1''').fetchone()
    if not row:
        return False
    key,raw = row
    try:
        result = analyze(json.loads(raw),int(params['osm_m']),files)
    except Exception:
        logging.exception('Lokale Trackauswertung fehlgeschlagen')
        events.record('OSM','Lokale Auswertung fehlgeschlagen.','Fehler',track_id=key)
        result = None
    with core.db() as c:
        c.execute('BEGIN IMMEDIATE')
        if (files==version() and params==settings.read() and
                c.execute('SELECT 1 FROM tracks WHERE id=? AND segments=?',(key,raw)).fetchone()):
            c.execute('INSERT OR REPLACE INTO osm_track VALUES(?,?,?)',
                      (key,json.dumps(result,ensure_ascii=False),int(result is None)))
    return True


def run(stop):
    while not stop.is_set():
        try:
            if not index_next():
                stop.wait(3)
        except Exception:
            logging.exception('Lokale Auswertung pausiert')
            stop.wait(10)


def merge(c,key,params,data):
    if params['osm_mode']=='online':
        return data
    row = c.execute('SELECT result,error FROM osm_track WHERE id=?',(key,)).fetchone()
    if not row or row['error']:
        return dict(data,local_state='error' if row else 'pending',preparing=not row or data['preparing'])
    result = json.loads(row['result'])
    pois = {p['osm']:p for p in data['pois']}
    pois.update({p['osm']:p for p in categories.visible(result['pois'],categories.read(c))})
    towns = result['towns']
    for t in data['towns']:
        if not any(t['name']==v['name'] and abs(t['km']-v['km'])<=.5 for v in towns):
            towns.append(t)
    return dict(data,local_state='ready',regions=result['regions'],missing=result['missing'],
                municipalities=result['municipalities'],places=result['places'],
                towns=sorted(towns,key=lambda v:v['km']),pois=sorted(pois.values(),key=lambda v:v['km']))


def search(c,text):
    options = categories.read(c)
    for key,raw in c.execute('SELECT id,result FROM osm_track WHERE error=0'):
        data = json.loads(raw)
        names = [p['name'] for p in data['places']+data['municipalities']]
        names.extend(p['name']+' '+p['category'] for p in categories.visible(data['pois'],options))
        if any(text in name.casefold() for name in names):
            yield key
