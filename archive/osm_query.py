"""Read-only access to regional OSM indexes and POIs."""
import json
import sqlite3

from shapely import from_wkb, prepare
from shapely.geometry import Point

from . import categories, route

APPLICATION_ID = 0x47505848


def readonly(path):
    return sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)


def lookup(db,parts):
    seen = set()
    towns = {}
    candidates = []
    # The same padded cells as Overpass; never join disconnected segments.
    for cell in route.cells_for(parts):
        south,west,north,east = route.bounds(cell)
        for key,name,code,lat,lon,shape,info in db.execute("""
            SELECT osm,name,code,lat,lon,shape,info FROM bounds JOIN feature USING(id)
            WHERE west<=? AND east>=? AND south<=? AND north>=?
        """,(east,west,north,south)):
            if key in seen:
                continue
            seen.add(key)
            if code=='municipality':
                area = from_wkb(shape)
                prepare(area)
                towns[key] = (name,area)
            else:
                candidates.append(dict(osm=key,name=name,code=code,lat=lat,lon=lon,
                                       category=categories.DEFAULTS[code][0],info=json.loads(info),
                                       rings=json.loads(shape) if shape else []))
    found = {}
    uncovered = 0
    for _,km,(lat,lon) in route.samples(parts,100):
        point = Point(lon,lat)
        covered = False
        for key,(name,area) in towns.items():
            if area.covers(point):
                found.setdefault(key,dict(osm=key,name=name,km=round(km,3)))
                covered = True
        uncovered += not covered
    return candidates,list(found.values()),uncovered


def visible(parts,candidates):
    options = {k:dict(enabled=k not in categories.OFF,meters=v[1]) for k,v in categories.DEFAULTS.items()}
    return list(categories.visible(route.match(parts,candidates,1000),options))
