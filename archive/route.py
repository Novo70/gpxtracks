"""Shared samples and OSM area cache, indexed independently of the visible track."""
import json
import logging
import math
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit

from shapely.geometry import LineString, Point
from shapely.ops import nearest_points, polygonize, unary_union
from shapely.errors import GEOSException

from . import __version__, local_osm, core, events, places, settings, categories, locations, overpass
from .overpass import budget

CATEGORIES = {
    'viewpoint':'Aussichtspunkt', 'museum':'Museum', 'attraction':'Attraktion',
    'artwork':'Kunstwerk', 'gallery':'Galerie', 'zoo':'Zoo', 'theme_park':'Freizeitpark',
    'castle':'Burg / Schloss', 'ruins':'Ruine', 'monument':'Denkmal',
    'memorial':'Gedenkstätte', 'archaeological_site':'Archäologische Stätte',
    'tower':'Turm', 'waterfall':'Wasserfall', 'cave_entrance':'Höhle', 'peak':'Gipfel',
    'fort':'Festung', 'lighthouse':'Leuchtturm', 'church':'Kirche'
}


class Oversize(Exception):
    pass


class ServiceReplyError(ValueError):
    """Only fixed local messages can reach the event log."""
    def __init__(self,reason,retry_after=None):
        super().__init__(reason)
        self.retry_after = retry_after


class QueryTimeout(ValueError):
    pass


# Persisted route_index.complete values. A pending track may already have hits.
PENDING = 0          # At least one area can be requested.
COMPLETE = 1         # Every leaf area has data, possibly an empty result.
FAILED = -1          # Only manual recovery remains.
RETRY_PENDING = -2   # At least one missing area has a future retry.

RETRIES = (3600,21600,86400,86400,86400)


def init():
    with core.db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS poi_usage(
            provider TEXT PRIMARY KEY, day INTEGER NOT NULL, requests INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS poi_health(
            provider TEXT PRIMARY KEY, day INTEGER, success INTEGER, errors INTEGER,
            offset INTEGER, streak INTEGER, reason TEXT);
        CREATE TABLE IF NOT EXISTS route_sample(
            id TEXT, seq INTEGER, point TEXT, km REAL, segment INTEGER,
            PRIMARY KEY(id,seq));
        CREATE INDEX IF NOT EXISTS sample_point ON route_sample(point);
        CREATE TABLE IF NOT EXISTS route_index(
            id TEXT PRIMARY KEY, spacing INTEGER, provider TEXT, radius INTEGER,
            cells TEXT, hits TEXT, complete INTEGER);
        CREATE TABLE IF NOT EXISTS poi_area(
            provider TEXT, cell TEXT, data TEXT, failures INTEGER DEFAULT 0,
            PRIMARY KEY(provider,cell));
        """)
        if 'retry_at' not in {r['name'] for r in c.execute('PRAGMA table_info(poi_area)')}:
            c.execute('BEGIN IMMEDIATE')
            c.execute('ALTER TABLE poi_area ADD COLUMN retry_at REAL DEFAULT 0')
            c.execute('ALTER TABLE poi_area ADD COLUMN timeouts INTEGER DEFAULT 0')
            c.execute('UPDATE poi_area SET retry_at=?,failures=0 WHERE failures>=3 AND data IS NULL',(time.time(),))
            c.execute('UPDATE route_index SET complete=-2 WHERE complete=-1')
            # The previous worker recorded midnight + 1 as a local budget pause.
            c.execute('''UPDATE places_limit SET until=0,protected=0 WHERE EXISTS (
                SELECT 1 FROM poi_usage u WHERE u.provider=places_limit.provider AND u.requests>=100
                AND abs(places_limit.until-((u.day+1)*86400+1))<0.1)''')
        c.execute('''CREATE INDEX IF NOT EXISTS poi_schedule ON poi_area(provider,cell,
            CASE WHEN data='split' THEN 'split' WHEN data IS NOT NULL THEN 'ready' ELSE retry_at END)''')
        if 'areas_done' not in {r['name'] for r in c.execute('PRAGMA table_info(route_index)')}:
            with c:
                if not c.in_transaction:
                    c.execute('BEGIN IMMEDIATE')
                c.execute('ALTER TABLE route_index ADD COLUMN areas_done INTEGER DEFAULT 0')
                c.execute('ALTER TABLE route_index ADD COLUMN areas_total INTEGER')
        if 'zoom' not in {r['name'] for r in c.execute('PRAGMA table_info(route_sample)')}:
            c.execute('ALTER TABLE route_sample ADD COLUMN zoom INTEGER NOT NULL DEFAULT 14')
            c.execute('UPDATE route_index SET spacing=-1, radius=-1')
        overpass.init(c)


def samples(segments, spacing):
    km = 0
    for part, seg in enumerate(segments):
        yield part, km, seg[0]
        next_km = km + spacing/1000
        for a,b in zip(seg,seg[1:]):
            length = core.R * core.arc(a,b)
            while next_km < km + length:
                ratio = (next_km-km)/length
                lon = a[1] + ((b[1]-a[1]+180)%360-180)*ratio
                yield part, next_km, (a[0]+(b[0]-a[0])*ratio, (lon+180)%360-180)
                next_km += spacing/1000
            km += length
        if len(seg)>1:
            yield part, km, seg[-1]


def cells_for(segments):
    # Every point of a segment is at most 250 m from a sampled position.
    # Area downloads include a margin covering that gap plus the largest radius.
    return sorted({f'{math.floor(lat*10)},{math.floor(lon*10)}'
                   for _,_,(lat,lon) in samples(segments,500)})


def bounds(cell):
    if ':' in cell:
        parent, quadrant = cell.rsplit(':',1)
        south,west,north,east = bounds(parent)
        mid_y,mid_x = (south+north)/2,(west+east)/2
        return (mid_y if quadrant in '23' else south,mid_x if quadrant in '13' else west,
                mid_y if quadrant in '01' else north,mid_x if quadrant in '02' else east)
    y,x = (int(v)/10 for v in cell.split(','))
    pad = .013/max(.001,math.cos(math.radians(max(abs(y),abs(y+.1)))))
    return (max(-90,y-.013),max(-180,x-pad),min(90,y+.113),min(180,x+.1+pad))


def extract(data):
    if isinstance(data,dict) and 'timed out' in str(data.get('remark','')).lower():
        raise QueryTimeout()
    if not isinstance(data,dict) or 'remark' in data or not isinstance(data.get('elements'),list):
        raise ValueError()
    found = []
    for obj in data['elements']:
        tags = obj.get('tags',{})
        name = tags.get('name:de') or tags.get('name')
        code = categories.classify(tags)
        if not name or not code or obj.get('type') not in ('node','way','relation'):
            continue
        rings = []
        for member in obj.get('members',[obj]):
            coords = [core.coord(p['lat'],p['lon']) for p in (member.get('geometry') or []) if p]
            if len(coords)>1:
                rings.append((member.get('role','outer'),coords))
        pos = obj.get('center',obj)
        if rings:
            lat,lon = rings[0][1][0]
        elif 'lat' in pos and 'lon' in pos:
            lat,lon = core.coord(pos['lat'],pos['lon'])
        else:
            continue
        found.append(dict(osm=f"{obj['type']}/{int(obj['id'])}",name=name[:250],
                          code=code,category=categories.DEFAULTS[code][0],lat=lat,lon=lon,rings=rings))
    return found


def decode_reply(raw,retry_after=None):
    # Some Overpass workers return an HTML error with HTTP 200, even for JSON queries.
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError,UnicodeDecodeError):
        prefix = raw[:8192].lower()
        if b'open64:' in prefix and b'unix_socket' in prefix:
            reason = 'Overpass-Datenbank nicht erreichbar (HTTP 200)'
        elif b'<html' in prefix or b'<!doctype html' in prefix:
            reason = 'HTML statt JSON (HTTP 200)'
        else:
            reason = 'Ungültiges JSON (HTTP 200)'
        raise ServiceReplyError(reason,retry_after) from None
    if isinstance(data,dict):
        remark = str(data.get('remark','')).lower()
        if 'open64:' in remark and 'unix_socket' in remark:
            raise ServiceReplyError('Overpass-Datenbank nicht erreichbar (HTTP 200)',retry_after)
    return extract(data)


def download(provider, cell, metrics):
    settings.check_url(provider)
    url = urlsplit(provider)
    bbox = ','.join(f'{v:.6f}' for v in bounds(cell))
    filters = {'tourism':'viewpoint|museum|attraction|artwork|gallery|zoo|theme_park',
               'historic':'castle|ruins|monument|memorial|archaeological_site|fort|building|manor|house|palace|farm|mill',
               'natural':'waterfall|cave_entrance|peak|monument', 'man_made':'tower|lighthouse',
               'building':'castle|church','denotation':'natural_monument','protect_class':'3',
               'protection_title':'Naturdenkmal','memorial':'stolperstein','memorial:type':'stolperstein'}
    # Use exact matches for single tags and request only nodes/ways/relations with names.
    query = ''.join(f'nwr["{k}"~"^({v})$"]["name"];' if '|' in v else
                    f'nwr["{k}"="{v}"]["name"];' for k,v in filters.items())
    query += 'nwr["building"]["historic"="yes"]["name"];'
    # Track order is computed locally; request spatial order instead of sorting by OSM ID.
    body = urlencode({'data':'[out:json][timeout:25][bbox:'+bbox+'];('+query+');out geom qt;'})
    conn = places.PublicHTTPS(url.hostname,timeout=metrics["timeout"])
    try:
        conn.request('POST',url.path,body,{'Content-Type':'application/x-www-form-urlencoded',
                                          'User-Agent':f'gpxTracks/{__version__} (self-hosted GPX archive)'})
        with conn.getresponse() as response:
            if response.status != 200:
                raise HTTPError(provider,response.status,'Overpass',response.headers,None)
            raw = response.read(8*1024*1024+1)
            metrics["bytes"] = len(raw)
            if len(raw)>8*1024*1024:
                raise Oversize()
            return decode_reply(raw,response.getheader('Retry-After'))
    finally:
        conn.close()


def outline(rings,xy):
    shells,holes = [],[]
    for role,coords in rings:
        target = holes if role=='inner' else shells
        target.append(LineString([xy(*p) for p in coords]))
    areas = list(polygonize(shells))
    if not areas:
        return unary_union(shells)
    area = unary_union(areas)
    return area.difference(unary_union(list(polygonize(holes)))) if holes else area


def match(segments, candidates, radius):
    # Use short local projections so long routes and GPX gaps stay independent.
    hits = {}
    candidates = list(candidates)
    boxes = {}
    for poi in candidates:
        if poi.get('rings'):
            ys,xs = zip(*(p for _,coords in poi['rings'] for p in coords))
            boxes[poi['osm']] = min(ys),min(xs),max(ys),max(xs)
    km = 0
    for seg in segments:
        for i in range(0,max(1,len(seg)-1),256):
            chunk = seg[i:i+257]
            lat,lon = chunk[0]
            scale = math.pi*core.R*1000/180
            east = scale*math.cos(math.radians(lat))
            def xy(a,b):
                return (((b-lon+180)%360-180)*east,(a-lat)*scale)
            points = [xy(*p) for p in chunk]
            line = LineString(points) if len(set(points))>1 else Point(points[0])
            x0,y0,x1,y1 = line.bounds
            for poi in candidates:
                x,y = xy(poi['lat'],poi['lon'])
                rings = poi.get('rings')
                if not rings and not (x0-radius<=x<=x1+radius and y0-radius<=y<=y1+radius):
                    continue
                point = Point(x,y)
                if rings:
                    south,west,north,right = boxes[poi['osm']]
                    left,bottom = xy(south,west)
                    right,top = xy(north,right)
                    if top<y0-radius or bottom>y1+radius or (
                            left<=right and (right<x0-radius or left>x1+radius)):
                        continue
                    try:
                        shape = outline(rings,xy)
                        if not shape.is_empty:
                            point = nearest_points(line,shape)[1]
                    except GEOSException:
                        pass
                distance = line.distance(point)
                old = hits.get(poi['osm'])
                if distance > radius or (old and old['meters']<=distance):
                    continue
                offset = line.project(point) if line.length else 0
                hit = {k:v for k,v in poi.items() if k!='rings'}
                if 'code' not in hit and 'category' in hit:
                    legacy = next((k for k,v in CATEGORIES.items() if v==hit['category']),None)
                    hit['code'] = categories.ALIASES.get(legacy,legacy)
                if rings and abs(east)>1e-8:
                    hit.update(lat=lat+point.y/scale,lon=(lon+point.x/east+180)%360-180)
                hits[poi['osm']] = dict(hit,km=round(km+offset/1000,3),meters=distance)
            km += sum(core.arc(a,b)*core.R for a,b in zip(chunk,chunk[1:]))
    return sorted(hits.values(),key=lambda p:p['km'])


def config(params):
    if params['osm_mode']=='local':
        return 0,'',1000
    return (int(params['sample_m']) if params['route_places']=='1' and params['reverse'] else 0,
            settings.area_source(params['overpass']), 1000)


def prepare(c, params, track=None):
    spacing,provider,radius = config(params)
    row = c.execute('''SELECT t.id,t.segments FROM tracks t LEFT JOIN route_index r ON t.id=r.id
        WHERE (? IS NULL OR t.id=?) AND (r.id IS NULL OR r.spacing!=? OR r.provider!=? OR r.radius!=?)
        ORDER BY t.start DESC LIMIT 1''',(track,track,spacing,provider,radius)).fetchone()
    if not row:
        # A change of reverse provider can reuse the same local sample geometry.
        if spacing:
            c.execute('''INSERT OR IGNORE INTO locality(provider,point,zoom)
                         SELECT ?,point,zoom FROM route_sample''',(params['reverse'],))
            c.commit()
        return False
    key, raw = row
    segments = json.loads(raw)
    existing = c.execute('SELECT * FROM route_index WHERE id=?',(key,)).fetchone()
    keep_pois = existing and existing['provider']==provider and existing['radius']==radius
    cells = json.loads(existing['cells']) if keep_pois else (local_osm.cells(segments,params) if provider else [])
    points = []
    ends = {f'{lat:.3f},{lon:.3f}' for lat,lon in (segments[0][0],segments[-1][-1])}
    if spacing:
        allowed = local_osm.allow_point(params)
        for part,km,(lat,lon) in samples(segments,spacing):
            code = f'{lat:.3f},{lon:.3f}'
            if not allowed(code):
                continue
            if not points or points[-1][2]!=code or points[-1][-1]!=part:
                points.append((key,len(points),code,km,part))
    with c:
        if not c.in_transaction:
            c.execute('BEGIN IMMEDIATE')
        if not c.execute('SELECT 1 FROM tracks WHERE id=? AND segments=?',(key,raw)).fetchone():
            return True
        c.execute('DELETE FROM route_sample WHERE id=?',(key,))
        c.executemany('INSERT INTO route_sample VALUES (?,?,?,?,?,?)',
                      ((*p,10 if p[2] in ends else 14) for p in points))
        c.executemany('INSERT OR IGNORE INTO locality(provider,point,zoom) VALUES (?,?,?)',
                      ((params['reverse'],p[2],10 if p[2] in ends else 14) for p in points))
        if keep_pois:
            c.execute('UPDATE route_index SET spacing=? WHERE id=?',(spacing,key))
            return True
        c.executemany('INSERT OR IGNORE INTO poi_area(provider,cell) VALUES (?,?)',
                      ((provider,cell) for cell in cells))
        c.execute('INSERT OR REPLACE INTO route_index VALUES (?,?,?,?,?,?,?,?,?)',
                  (key,spacing,provider,radius,json.dumps(cells),'[]',PENDING if cells else COMPLETE,0,len(cells)))
    return True


def split_area(c,provider,cell):
    children = [f'{cell}:{i}' for i in range(4)]
    c.executemany('INSERT OR IGNORE INTO poi_area(provider,cell) VALUES (?,?)',
                  ((provider,child) for child in children))
    c.execute("UPDATE poi_area SET data='split',failures=0,retry_at=0 WHERE provider=? AND cell=?",(provider,cell))
    c.executemany("""INSERT OR IGNORE INTO track_refresh
        SELECT id,'pois',?,0,'open' FROM track_refresh
        WHERE kind='pois' AND target=? AND status='open'""",((child,cell) for child in children))
    c.execute("DELETE FROM track_refresh WHERE kind='pois' AND target=? AND status='open'",(cell,))


def failure(c,provider,key,cell,exc,force,url,elapsed,metrics):
    report = measurement(elapsed,metrics)
    code = exc.code if isinstance(exc,HTTPError) else None
    header = exc.headers.get('Retry-After') if code and exc.headers else None
    service_error = isinstance(exc,ServiceReplyError)
    if service_error:
        header = exc.retry_after
    protected = places.wait_seconds(header) if header or code in (429,503) else 0
    timeout = isinstance(exc,(TimeoutError,QueryTimeout)) or code==504
    large = isinstance(exc,Oversize)
    outage = not protected and (service_error or code in (500,502,504) or
                                (not code and isinstance(exc,(OSError,places.ProtocolError))))
    reason = (str(exc) if service_error else 'Antwort über 8 MiB' if large else 'Overpass-Abfragezeit überschritten'
              if isinstance(exc,QueryTimeout) else locations.reason_for(exc))
    row = c.execute('SELECT * FROM poi_area WHERE provider=? AND cell=?',(provider,cell)).fetchone()
    timeouts = row['timeouts']+1 if timeout else 0
    streak = c.execute('SELECT streak FROM poi_health WHERE provider=?',(url,)).fetchone()[0]
    streak = 0 if large else min(7,streak+1)
    delay = max(protected,10 if large else 60*2**(streak-1))
    action = ''
    level = 'Warnung'
    with c:
        places.set_limit(c,url,delay,protected)
        overpass.record(c,url,elapsed,outage)
        c.execute('UPDATE poi_health SET errors=errors+1,streak=?,reason=? WHERE provider=?',
                  (streak,reason,url))
        if settings.area_source(settings.read()['overpass'])!=provider:
            return
        if code==502 or service_error:
            # Leave both automatic and manual targets open; only the endpoint failed.
            action = 'Dienststörung. Kein Fehlversuch für das Gebiet.'
        elif (large or timeouts>=2) and cell.count(':')<3 and row['data'] is None:
            split_area(c,provider,cell)
            action = 'Gebiet geviertelt.'
        else:
            if force:
                c.execute("UPDATE track_refresh SET status='error' WHERE id=? AND kind='pois' AND target=?",
                          (key,cell))
            if row['data'] is None:
                count = row['failures']+1
                if large:
                    retry = -1
                    action = 'Teilgebiet zu groß. Manuelle Prüfung erforderlich.'
                elif code in (429,503) or header:
                    retry = time.time()+delay
                    count = row['failures']
                    action = 'Dienst pausiert; erneuter Versuch vorgemerkt.'
                elif count<=len(RETRIES):
                    retry = time.time()+RETRIES[count-1]
                    action = f'Automatischer Versuch in {RETRIES[count-1]//3600} h.'
                else:
                    retry = -1
                    action = 'Automatische Versuche ausgeschöpft.'
                if retry<0:
                    level = 'Fehler'
                c.execute('UPDATE poi_area SET failures=?,retry_at=?,timeouts=? WHERE provider=? AND cell=?',
                          (count,retry,timeouts,provider,cell))
            else:
                action = 'Gespeicherte Daten beibehalten.'
    events.record('Strecke',f'{overpass.label(url)}: {reason}. Serverpause: {delay:.0f} s. {action} {report}',level,track_id=key)


def plan_areas(cells,areas,now):
    """Count only leaves. Scheduled refreshes keep using the last good data."""
    ready,missing = [],[]
    waiting = stopped = 0
    queue = json.loads(cells)
    for cell in queue:
        status = areas[cell]
        if status=='split':
            queue.extend(f'{cell}:{i}' for i in range(4))
        elif status=='ready':
            ready.append(cell)
        elif status<0:
            stopped += 1
        elif status>now:
            waiting += 1
        else:
            missing.append(cell)
    total = len(ready)+len(missing)+waiting+stopped
    state = PENDING if missing else RETRY_PENDING if waiting else FAILED if stopped else COMPLETE
    return ready,missing,total,state


def evaluate_track(c,provider,key,ready,total,state,radius):
    """Publish counts and hits together so search and details see the same snapshot."""
    candidates = {}
    for cell in ready:
        data = c.execute('SELECT data FROM poi_area WHERE provider=? AND cell=?',(provider,cell)).fetchone()[0]
        for poi in json.loads(data):
            candidates[poi['osm']] = poi
    raw = c.execute('SELECT segments FROM tracks WHERE id=?',(key,)).fetchone()
    if raw:
        hits = match(json.loads(raw[0]),candidates.values(),radius) if candidates else []
        c.execute('''UPDATE route_index SET hits=?,complete=?,areas_done=?,areas_total=?
                     WHERE id=? AND provider=?''',(json.dumps(hits),state,len(ready),total,key,provider))


def plan_jobs(c,params):
    """Prioritize manual requests, then local results, then automatic downloads."""
    _,provider,radius = config(params)
    now = time.time()
    areas = dict(c.execute("""SELECT cell,CASE WHEN data='split' THEN 'split'
        WHEN data IS NOT NULL THEN 'ready' ELSE retry_at END FROM poi_area INDEXED BY poi_schedule WHERE provider=?""",(provider,)))
    manual = c.execute("""SELECT id,target FROM track_refresh WHERE kind='pois'
                          AND status='open' ORDER BY rowid LIMIT 1""").fetchone()
    if manual and not c.execute('SELECT 1 FROM route_index WHERE id=? AND provider=? AND radius=?',
                                (manual[0],provider,radius)).fetchone():
        prepare(c,params,manual[0])
        return .05,None
    choice = (manual[0],manual[1],True) if manual else None
    rows = c.execute("""SELECT id,cells,complete,areas_done,areas_total FROM route_index
                        WHERE provider=? AND radius=? AND (complete!=? OR areas_total IS NULL)
                        ORDER BY rowid""",(provider,radius,COMPLETE)).fetchall()
    delay = 5
    for key,cells,previous,done,count in rows:
        ready,missing,total,state = plan_areas(cells,areas,now)
        # Recompute geometry only after a new result or invalidation, never on every poll.
        if count is None or done!=len(ready):
            evaluate_track(c,provider,key,ready,total,state,radius)
            delay = .05
        elif previous!=state or count!=total:
            c.execute('UPDATE route_index SET complete=?,areas_total=? WHERE id=?',(state,total,key))
        if missing and not choice and params['poi_auto']=='1':
            choice = (key,missing[0],False)
        if delay<1:
            if choice and not choice[2]:
                choice = None
            break
    return delay,choice


def measurement(elapsed,metrics):
    size = metrics.get('bytes')
    label = ('Größe unbekannt' if size is None else 'über 8 MiB' if size>8*1024*1024
             else f'{size} Byte')
    return f'Overpass: {elapsed:.2f} s · {label}.'


def fetch_area(c,provider,key,cell,force):
    """Reserve before sending. Never log response text, coordinates or URLs."""
    current = settings.read()
    if current['osm_mode']=='local':
        return 5
    if current['osm_mode']=='hybrid':
        row = c.execute('SELECT segments FROM tracks WHERE id=?',(key,)).fetchone()
        if not row or cell.split(':')[0] not in local_osm.cells(json.loads(row[0]),current):
            return 5
    if settings.area_source(current['overpass'])!=provider or (not force and current['poi_auto']!='1'):
        return 1
    url = overpass.reserve(c,provider,current)
    if not url:
        return 1
    start,metrics = time.perf_counter(),{'timeout':int(current['poi_timeout'])}
    try:
        objects = download(url,cell,metrics)
    except (Oversize,OSError,places.ProtocolError,ValueError,TypeError,KeyError) as exc:
        failure(c,provider,key,cell,exc,force,url,time.perf_counter()-start,metrics)
        return .1
    elapsed = time.perf_counter()-start
    with c:
        overpass.record(c,url,elapsed)
        c.execute("UPDATE poi_health SET success=success+1,streak=0,reason='' WHERE provider=?",(url,))
        c.execute('UPDATE poi_area SET data=?,failures=0,retry_at=0,timeouts=0 WHERE provider=? AND cell=?',
                  (json.dumps(objects),provider,cell))
        if force and provider==settings.area_source(settings.read()['overpass']):
            c.execute("UPDATE track_refresh SET status='done' WHERE id=? AND kind='pois' AND target=? AND status='open'",
                      (key,cell))
            # A refresh can replace geometry without changing the number of ready areas.
            c.execute('UPDATE route_index SET areas_total=NULL WHERE provider=? AND instr(cells,?)>0',
                      (provider,json.dumps(cell.split(':')[0])))
    if current['poi_log_all']=='1' or elapsed>10 or metrics.get('bytes',0)>2*1024*1024:
        events.record('Strecke',overpass.label(url)+': '+measurement(elapsed,metrics),track_id=key)
    return .1


def process(c,params):
    provider = settings.area_source(params['overpass'])
    with c:
        delay,choice = plan_jobs(c,params)
    if not choice or budget(c,provider,params)['wait']:
        return delay
    delay = fetch_area(c,provider,*choice)
    with c:
        plan_jobs(c,params)
    return delay


def run(stop):
    last = None
    while not stop.is_set():
        try:
            params = settings.read()
            spacing,provider,radius = config(params)
            delay = 5
            if spacing or provider:
                with core.db() as c:
                    current = (spacing,provider,radius,params['reverse'],params['osm_mode'],
                               local_osm.version() if params['osm_mode']=='hybrid' else None,
                               c.execute('SELECT count(*) FROM tracks').fetchone()[0])
                    if current!=last and prepare(c,params):
                        delay = .03
                    else:
                        last = current
                        if provider:
                            delay = process(c,params)
            else:
                last = None
        except Exception:
            logging.exception('Streckenauswertung pausiert')
            events.record('Strecke','Auswertung pausiert. Containerprotokoll prüfen.','Fehler')
            delay = 60
        stop.wait(delay)


def details(c,key,params):
    spacing,provider,radius = config(params)
    row = c.execute('SELECT * FROM route_index WHERE id=?',(key,)).fetchone()
    ready = row and row['spacing']==spacing
    poi_ready = row and row['provider']==provider and row['radius']==radius
    towns = []
    pending = errors = 0
    if spacing and ready:
        rows = c.execute('''SELECT s.km,s.segment,l.town,l.region,l.country,l.label,l.failures
            FROM route_sample s LEFT JOIN locality l ON l.point=s.point AND l.zoom=s.zoom AND l.provider=?
            WHERE s.id=? ORDER BY s.seq''',(params['reverse'],key))
        for km,part,town,region,country,label,failures in rows:
            if label == '':
                continue
            if label is None:
                if (failures or 0)>=3:
                    errors += 1
                else:
                    pending += 1
                continue
            if not town and (region or country):
                continue
            if not towns or (towns[-1]['label'],towns[-1]['part'])!=(label,part):
                towns.append(dict(label=label,name=town or label,km=km,part=part))
    return dict(wait=budget(c,provider,params)['wait'],
                towns=towns,pois=list(categories.visible(json.loads(row['hits']),categories.read(c))) if provider and poi_ready else [],
                pending=pending,errors=errors,preparing=bool(spacing and not ready),
                areas_done=row['areas_done'] if poi_ready else 0,
                areas_total=row['areas_total'] if poi_ready else None,
                state=(row['complete'] if poi_ready else PENDING) if provider else None)


def search(c,params,text):
    spacing,provider,radius = config(params)
    ids = set(local_osm.search(c,text)) if params['osm_mode']!='online' else set()
    if spacing:
        for key,label in c.execute('''SELECT s.id,l.label FROM route_sample s
                JOIN route_index r ON r.id=s.id JOIN locality l ON l.point=s.point AND l.zoom=s.zoom
                WHERE l.provider=? AND r.spacing=? AND l.label IS NOT NULL''',(params['reverse'],spacing)):
            if text in label.casefold():
                ids.add(key)
    if provider:
        options = categories.read(c)
        for key,hits in c.execute('SELECT id,hits FROM route_index WHERE provider=? AND radius=?',
                                  (provider,radius)):
            if any(text in (p['name']+' '+p['category']+' '+CATEGORIES.get(p['code'],'')).casefold()
                   for p in categories.visible(json.loads(hits),options)):
                ids.add(key)
    return ids
