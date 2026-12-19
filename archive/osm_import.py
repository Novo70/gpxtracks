"""Build a regional SQLite index from an OSM extract."""
from contextlib import closing
import hashlib
import json
import logging
import os
from pathlib import Path
import resource
import sqlite3
import tempfile
import time
from urllib.request import urlopen

import osmium as osm
from shapely import STRtree
from shapely.errors import GEOSException
from shapely.geometry import Point

from . import categories, route
from .osm_query import APPLICATION_ID, readonly

PLACES = ('city','town','village','hamlet','suburb','quarter')
URL = 'https://download.geofabrik.de/europe/germany/hessen/hessen-latest.osm.pbf'
SCHEMA = """
CREATE TABLE feature(id INTEGER PRIMARY KEY, osm TEXT UNIQUE, name TEXT, code TEXT,
                     lat REAL, lon REAL, shape BLOB, info TEXT);
CREATE VIRTUAL TABLE bounds USING rtree(id,west,east,south,north);
CREATE TABLE locality(id INTEGER PRIMARY KEY, osm TEXT UNIQUE, name TEXT, kind TEXT,
                      lat REAL, lon REAL, basis TEXT, rings TEXT);
CREATE VIRTUAL TABLE locality_bounds USING rtree(id,west,east,south,north);
CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);
"""
KEYS = ('historic','natural','tourism','building','man_made','memorial','memorial:type',
        'denotation','protect_class','protection_title')


def report(**values):
    print(json.dumps(values,ensure_ascii=False),flush=True)


def fetch(folder):
    start = time.perf_counter()
    path = folder/'hessen.osm.pbf'
    with urlopen(URL,timeout=120) as response:
        source = response.url
        digest = hashlib.md5(usedforsecurity=False)
        with path.open('wb') as out:
            while chunk := response.read(1024*1024):
                digest.update(chunk)
                out.write(chunk)
    with urlopen(source+'.md5',timeout=60) as response:
        expected = response.read(256).decode().split()[0]
    if digest.hexdigest()!=expected:
        raise ValueError('Prüfsumme der PBF-Datei stimmt nicht.')
    report(download_s=round(time.perf_counter()-start,2),source=source,md5=expected)
    return path


def regional_outline(key,rings):
    try:
        return route.outline(rings,lambda lat,lon:(lon,lat))
    except GEOSException as exc:
        logging.warning('OSM-Geometrie %s übersprungen: %s',key,exc)
        return None


def feature(db,kind,key,tags,coords=None,rings=None):
    name = tags.get('name:de') or tags.get('name')
    code = categories.classify(tags)
    if kind=='relation' and tags.get('boundary')=='administrative' and tags.get('admin_level')=='8':
        code = 'municipality'
    if not name or not code:
        return
    if rings:
        shape = regional_outline(f'{kind}/{key}',rings)
        if shape is None or shape.is_empty or not shape.is_valid:
            return
        if code=='municipality' and shape.geom_type not in ('Polygon','MultiPolygon'):
            return
        west,south,east,north = shape.bounds
        lat,lon = rings[0][1][0]
        geometry = shape.wkb if code=='municipality' else json.dumps(rings,separators=(',',':'))
    else:
        lat,lon = coords
        west=east=lon
        south=north=lat
        geometry=None
    info = {k:v for k,v in tags.items() if k in ('alt_name','name','wikidata','wikipedia') or k.startswith('name:')}
    row = db.execute('INSERT INTO feature(osm,name,code,lat,lon,shape,info) VALUES(?,?,?,?,?,?,?)',
                     (f'{kind}/{key}',name,code,lat,lon,geometry,json.dumps(info,ensure_ascii=False)))
    db.execute('INSERT INTO bounds VALUES(?,?,?,?,?)',(row.lastrowid,west,east,south,north))


def place_area(tags):
    # A district boundary can include many kilometres of fields and forest.
    return (tags.get('boundary')!='administrative' and
            (tags.get('landuse')=='residential' or
             (tags.get('place') in PLACES and (tags.get('name:de') or tags.get('name')))))


def store_places(db,points,areas):
    """Prefer named settlement outlines, then unambiguous residential polygons."""
    tree = STRtree([Point(lon,lat) for _,_,_,lat,lon in points])
    outlines = {}
    standalone = []
    for key,tags,rings in areas:
        area = regional_outline(key,rings)
        if area is None or area.is_empty or not area.is_valid or area.geom_type not in ('Polygon','MultiPolygon'):
            continue
        indices = tree.query(area,predicate='covers')
        name = tags.get('name:de') or tags.get('name')
        kind = tags.get('place')
        if kind in PLACES and name:
            matches = [i for i in indices if points[i][1].casefold()==name.casefold()]
            if not matches:
                center = area.representative_point()
                standalone.append(((key,name,kind,center.y,center.x),('place',area,rings)))
                continue
            basis = 'place'
        elif len(indices)==1:
            matches = indices
            basis = 'residential'
        else:
            continue
        for i in matches:
            old = outlines.get(i)
            if old is None or (basis=='place',area.area) > (old[0]=='place',old[1].area):
                outlines[i] = (basis,area,rings)

    def save(point,outline):
        key,name,kind,lat,lon = point
        basis,area,rings = outline
        west,south,east,north = area.bounds
        row = db.execute('INSERT INTO locality(osm,name,kind,lat,lon,basis,rings) VALUES(?,?,?,?,?,?,?)',
                         (key,name,kind,lat,lon,basis,json.dumps(rings,separators=(',',':')) if rings else None))
        db.execute('INSERT INTO locality_bounds VALUES(?,?,?,?,?)',(row.lastrowid,west,east,south,north))

    for i,point in enumerate(points):
        save(point,outlines.get(i,('node',Point(point[4],point[3]),None)))
    for point,outline in standalone:
        save(point,outline)


def populate(db,path):
    pool = osm.io.ThreadPool(2,8)
    def objects(kind):
        return osm.FileProcessor(path,kind,thread_pool=pool)

    # Work backwards from relations to ways and only keep referenced node locations.
    relations = {}
    wanted = set()
    for rel in objects(osm.osm.RELATION).with_filter(osm.filter.KeyFilter(*KEYS,'boundary','place','landuse')):
        tags = dict(rel.tags)
        if not (place_area(tags) or categories.classify(tags) or
                (tags.get('boundary')=='administrative' and tags.get('admin_level')=='8')):
            continue
        members = [(m.role,m.ref) for m in rel.members if m.type=='w' and m.role in ('','outer','inner')]
        if members:
            relations[rel.id] = (tags,members)
            wanted.update(ref for _,ref in members)
    report(relations=len(relations),members=len(wanted))
    ways = {}
    named = {}
    for way in objects(osm.osm.WAY).with_filter(osm.filter.KeyFilter('name')).with_filter(osm.filter.KeyFilter(*KEYS)):
        tags = dict(way.tags)
        if categories.classify(tags):
            named[way.id] = tags
            wanted.add(way.id)
    area_ways = {}
    place_filters = [('place',kind) for kind in PLACES]
    for way in objects(osm.osm.WAY).with_filter(osm.filter.TagFilter(*place_filters,('landuse','residential'))):
        tags = dict(way.tags)
        if way.is_closed() and place_area(tags):
            area_ways[way.id] = tags
            wanted.add(way.id)
    nodes = set()
    # IdFilter allocates a dense bitmap up to the largest global OSM ID.
    for way in objects(osm.osm.WAY):
        if way.id not in wanted:
            continue
        refs = [node.ref for node in way.nodes]
        if len(refs)>1:
            ways[way.id] = refs
            nodes.update(refs)
    report(ways=len(ways),nodes=len(nodes))
    locations = {}
    for node in objects(osm.osm.NODE):
        if node.id not in nodes:
            continue
        locations[node.id] = (node.location.lat,node.location.lon)
    for node in objects(osm.osm.NODE).with_filter(osm.filter.KeyFilter('name')).with_filter(osm.filter.KeyFilter(*KEYS)):
        feature(db,'node',node.id,dict(node.tags),(node.location.lat,node.location.lon))
    points = []
    for node in objects(osm.osm.NODE).with_filter(osm.filter.TagFilter(*place_filters)):
        name = node.tags.get('name:de') or node.tags.get('name')
        if name:
            points.append((f'node/{node.id}',name,node.tags['place'],node.location.lat,node.location.lon))
    skipped = 0
    def line(ref):
        return [locations[n] for n in ways[ref]]

    def areas():
        nonlocal skipped
        for key in dict.fromkeys([*named,*area_ways]):
            try:
                rings = [('outer',line(key))]
            except KeyError:
                skipped+=1
                continue
            if key in named:
                feature(db,'way',key,named[key],rings=rings)
            if key in area_ways:
                yield f'way/{key}',area_ways[key],rings
        for key,(tags,members) in relations.items():
            try:
                rings = [(role,line(ref)) for role,ref in members]
            except KeyError:
                skipped+=1
                continue
            feature(db,'relation',key,tags,rings=rings)
            if place_area(tags):
                yield f'relation/{key}',tags,rings

    store_places(db,points,areas())
    report(incomplete=skipped)


def build(dbpath,pbf=None):
    if dbpath.name=='archive.sqlite' or dbpath.is_symlink():
        raise ValueError('Separaten Datenbankpfad verwenden.')
    if dbpath.exists():
        with closing(readonly(dbpath)) as old:
            if old.execute('PRAGMA application_id').fetchone()[0]!=APPLICATION_ID:
                raise ValueError('Ziel ist keine gpxTracks-Regionsdatenbank.')
    start = time.perf_counter()
    dbpath.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dbpath.parent) as tmp:
        folder = Path(tmp)
        pbf = pbf or fetch(folder)
        target = folder/'osm.sqlite'
        begin = time.perf_counter()
        with closing(sqlite3.connect(target)) as db,db:
            db.executescript(SCHEMA)
            db.execute(f'PRAGMA application_id={APPLICATION_ID}')
            populate(db,pbf)
            counts = dict(db.execute('SELECT code,count(*) FROM feature GROUP BY code'))
            places = db.execute('SELECT count(*) FROM locality').fetchone()[0]
            if places:
                counts['localities'] = places
            if not counts:
                raise ValueError('Keine Geodaten gefunden.')
            db.execute("INSERT INTO metadata VALUES('source',?)",(pbf.name,))
            db.execute("INSERT INTO metadata VALUES('copyright','© OpenStreetMap contributors · ODbL')")
        os.replace(target,dbpath)
        report(counts=counts,input_bytes=pbf.stat().st_size,db_bytes=dbpath.stat().st_size,
               import_s=round(time.perf_counter()-begin,2),total_s=round(time.perf_counter()-start,2),
               peak_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1))
