"""Match settlements and administrative areas to track positions."""
import json
import math

import shapely
from shapely import from_wkb
from shapely.geometry import Point

from . import core, route

DEFAULT_PLACE_METERS = 750
EXIT_MARGIN_M = 100
GROUP_KM = 0.5


def visits(parts,place,radius,direct):
    """Split at excursions outside the place, never across GPX segment gaps."""
    scale = math.pi*core.R*1000/180
    east = scale*math.cos(math.radians(place['lat']))
    def xy(lat,lon):
        return ((lon-place['lon'])*east,(lat-place['lat'])*scale)
    area = route.outline(place['rings'],xy) if place['rings'] else Point(0,0)
    # Once the track crosses a settlement, suppress merely passing it nearby.
    limit = 1e-6 if direct else radius+1e-6
    offset = 0
    for part,segment in enumerate(parts):
        coords = [xy(*p) for p in segment]
        distances = shapely.distance(shapely.points(coords),area)
        edges = shapely.linestrings(list(zip(coords,coords[1:]))) if len(coords)>1 else []
        gaps = shapely.distance(edges,area) if len(edges) else distances
        best = None
        for i,gap in enumerate(gaps):
            if best and distances[i]>limit+EXIT_MARGIN_M:
                yield best
                best = None
            length = core.R*core.arc(segment[i],segment[i+1]) if len(edges) else 0
            if gap<=limit and (best is None or gap<best['meters']):
                km = offset
                if length and distances[i]>gap:
                    nearest = shapely.shortest_line(edges[i],area)
                    km += length*edges[i].project(Point(nearest.coords[0]),normalized=True)
                best = dict(osm=place['osm'],name=place['name'],kind=place['kind'],
                            part=part,km=km,meters=float(gap))
            offset += length
        if best:
            if direct and distances[-1]<=limit and part==len(parts)-1 and best['km']>0:
                best['km'] = offset
            yield best


def city_for(db,place):
    """Return the unique enclosing municipality, preserving the original spelling."""
    lat,lon = place['lat'],place['lon']
    rows = db.execute("""
        SELECT osm,name,shape FROM bounds JOIN feature USING(id)
        WHERE code='municipality' AND west<=? AND east>=? AND south<=? AND north>=?
    """,(lon,lon,lat,lat))
    matches = [(key,name) for key,name,shape in rows if from_wkb(shape).covers(Point(lon,lat))]
    return matches[0] if len(matches)==1 else None


def profile_places(db,parts,candidates,hits,radius):
    visits_by_place = []
    for hit in hits:
        place = candidates[hit['osm']]
        city = city_for(db,place) if place['kind'] in ('town','city','suburb','quarter') else None
        direct = hit['meters']<=1e-6
        encounters = list(visits(parts,place,radius,direct))
        # Keep the original route.match projection for the nearest pass.
        if not direct and encounters:
            nearest = min(encounters,key=lambda v:abs(v['km']-hit['km']))
            nearest.update(km=hit['km'],meters=hit['meters'])
        for visit in encounters:
            visits_by_place.append(dict(visit,city=city))
    cities = [v for v in visits_by_place if v['kind'] in ('town','city') and v['city']
              and v['city'][1].casefold()==v['name'].casefold()]
    groups = {}
    for visit in visits_by_place:
        parent = visit
        if visit['kind'] in ('suburb','quarter') and visit['city']:
            nearby = [v for v in cities if v['city']==visit['city'] and v['part']==visit['part']
                      and abs(v['km']-visit['km'])<=GROUP_KM]
            if nearby:
                parent = min(nearby,key=lambda v:abs(v['km']-visit['km']))
        groups.setdefault((parent['part'],parent['osm'],parent['km']),[parent,[]])[1].append(visit)
    result = []
    for parent,members in groups.values():
        closest = min(members,key=lambda v:(v['meters'],abs(v['km']-parent['km'])))
        result.append(dict(name=parent['name'],km=round(closest['km'],3),
                           meters=round(closest['meters'],1),members=[v['osm'] for v in members]))
    return sorted(result,key=lambda v:v['km'])


def place_hits(db,parts,meters):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='locality'").fetchone():
        raise ValueError('Ortsdaten fehlen. Bitte den regionalen OSM-Index mit build neu erstellen.')
    candidates = {}
    # route.bounds already includes the 1000 m POI margin and sampling tolerance.
    extra = max(0,meters-1000)/110000
    for cell in route.cells_for(parts):
        south,west,north,east = route.bounds(cell)
        pad = extra/max(.001,math.cos(math.radians(min(90,max(abs(south),abs(north))+extra))))
        for key,name,kind,lat,lon,basis,rings in db.execute("""
            SELECT osm,name,kind,lat,lon,basis,rings FROM locality_bounds JOIN locality USING(id)
            WHERE west<=? AND east>=? AND south<=? AND north>=?
        """,(east+pad,west-pad,north+extra,south-extra)):
            if key not in candidates:
                candidates[key] = dict(osm=key,name=name,kind=kind,lat=lat,lon=lon,basis=basis,
                                       rings=json.loads(rings) if rings else [])
    # Numerical noise at crossings should count as zero even for a 0 m radius.
    hits = route.match(parts,candidates.values(),meters+1e-6)
    return candidates,hits


def endpoint_name(db,point,meters):
    """Use the nearest settlement, even when its parent city centre is far away."""
    candidates,hits = place_hits(db,[[point]],meters)
    districts = ('suburb','quarter')
    if not hits:
        return None
    hit = min(hits,key=lambda h:(h['meters'],h['kind'] not in districts,h['osm']))
    name = hit['name']
    if hit['kind'] in districts:
        city = city_for(db,candidates[hit['osm']])
        if (city and city[1].casefold()!=name.casefold()
                and city==city_for(db,dict(lat=point[0],lon=point[1]))):
            return f'{city[1]} ({name})'
    return name


def place_results(db,parts,meters):
    candidates,hits = place_hits(db,parts,meters)
    places = [dict(osm=h['osm'],name=h['name'],kind=h['kind'],basis=h['basis'],
                 km=h['km'],meters=round(h['meters'],1)) for h in hits]
    return places,profile_places(db,parts,candidates,hits,meters)


def nearby_places(db,parts,meters):
    return place_results(db,parts,meters)[0]
