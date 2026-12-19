"""Build and query regional OSM indexes."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import time
from xml.parsers import expat
import xml.etree.ElementTree as ET

from . import core, route
from .osm_import import build, report
from .osm_places import DEFAULT_PLACE_METERS, place_results
from .osm_query import lookup, readonly, visible


def segments(path):
    raw = path.read_bytes()
    parser = expat.ParserCreate()
    def reject(*args):
        raise ValueError('Keine DTD in GPX erlaubt.')
    parser.StartDoctypeDeclHandler = reject
    parser.Parse(raw,True)
    result = []
    for group in ET.fromstring(raw).findall('./{*}trk/{*}trkseg'):
        points = [core.coord(p.get('lat'),p.get('lon')) for p in group.findall('{*}trkpt')]
        if points:
            result.append(points)
    if not result:
        raise ValueError('Keine Trackpunkte gefunden.')
    return result


def place_meters(value):
    meters = int(value)
    if meters<0:
        raise argparse.ArgumentTypeError('Die Entfernung muss mindestens 0 m betragen.')
    return meters


def query(dbpath,track,compare=None,radius=DEFAULT_PLACE_METERS):
    start = time.perf_counter()
    parts = segments(track)
    with closing(readonly(dbpath)) as db:
        places,profile = place_results(db,parts,radius)
        candidates,towns,uncovered = lookup(db,parts)
    hits = visible(parts,candidates)
    report(query_ms=round((time.perf_counter()-start)*1000,1),candidates=len(candidates),
           place_meters=radius,places=places,profile_places=profile,municipalities=towns,uncovered_samples=uncovered,pois=len(hits),
           copyright='© OpenStreetMap contributors · ODbL')
    for hit in hits:
        report(**hit)
    if compare:
        other = visible(parts,route.extract(json.loads(compare.read_bytes())))
        local = {h['osm'] for h in hits}
        online = {h['osm'] for h in other}
        report(common=len(local & online),only_local=sorted(local-online),only_overpass=sorted(online-local))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',type=Path,default=Path('osm.sqlite'))
    commands = parser.add_subparsers(required=True,dest='action')
    commands.add_parser('build').add_argument('--pbf',type=Path)
    search = commands.add_parser('query')
    search.add_argument('track',type=Path)
    search.add_argument('--compare',type=Path)
    search.add_argument('--place-meters',type=place_meters,default=DEFAULT_PLACE_METERS,
                        help='Maximaler Abstand zur Ortslage in Metern (Standard: %(default)s)')
    args = parser.parse_args()
    if args.action=='build':
        build(args.db,args.pbf)
    else:
        try:
            query(args.db,args.track,args.compare,args.place_meters)
        except ValueError as exc:
            parser.error(str(exc))


if __name__=='__main__':
    main()
