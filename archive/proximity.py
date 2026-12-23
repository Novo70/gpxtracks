"""Distances in metres to the current geometry, never spanning segment gaps."""
from collections import OrderedDict
import hashlib
import json
from threading import Lock

from fastapi import HTTPException

from . import core

DEFAULTS = {'waypoint_radius':'100', 'waypoint_duplicate':'20'}
_bounds = OrderedDict()
_lock = Lock()


def limits(c):
    values = DEFAULTS | dict(c.execute("SELECT name,wert FROM parameter WHERE name IN ('waypoint_radius','waypoint_duplicate')"))
    return int(values['waypoint_radius']), int(values['waypoint_duplicate'])


class Geometry:
    def __init__(self, raw):
        self.raw = raw
        self.parts = None
        # Key on actual geometry: edits and restores can reuse a track ID and revision.
        digest = hashlib.sha256(raw.encode()).digest()
        with _lock:
            self.bounds = _bounds.get(digest)
            if self.bounds is not None:
                _bounds.move_to_end(digest)
        if self.bounds is None:
            self.parts = json.loads(raw)
            # Every point of a segment is within its travelled length from its start.
            # Separate spherical bounds also work across the date line and at the poles.
            self.bounds = [(part[0], sum(core.arc(a,b) for a,b in zip(part,part[1:])))
                           for part in self.parts]
            with _lock:
                _bounds[digest] = self.bounds
                if len(_bounds)>4096:
                    _bounds.popitem(last=False)

    def distance(self, point, radius):
        candidates = [i for i,(start,length) in enumerate(self.bounds)
                      if core.arc(start,point)<=length+radius/(1000*core.R)+1e-12]
        if not candidates:
            return None
        if self.parts is None:
            self.parts = json.loads(self.raw)
        meters = 1000*core.distance_km([self.parts[i] for i in candidates],point)
        return meters if meters<=radius+1e-7 else None


def require_near(c,key,point):
    row = c.execute('SELECT segments FROM tracks WHERE id=?',(key,)).fetchone()
    if not row or Geometry(row[0]).distance(point,limits(c)[0]) is None:
        raise HTTPException(409,'Track liegt außerhalb des Suchradius oder wurde entfernt. Bitte neu laden.')


def candidates(uid):
    with core.db() as c:
        c.execute('BEGIN')
        point = c.execute('SELECT latitude,longitude FROM waypoints WHERE id=?',(uid,)).fetchone()
        if not point:
            raise HTTPException(404,'Wegpunkt nicht gefunden.')
        linked = {r[0] for r in c.execute('SELECT track_id FROM track_waypoints WHERE waypoint_id=?',(uid,))}
        radius,_ = limits(c)
        distances = {}
        for key,raw in c.execute('SELECT id,segments FROM tracks'):
            geometry = Geometry(raw)
            meters = (1000*core.distance_km(json.loads(raw),point) if key in linked
                      else geometry.distance(point,radius))
            if meters is not None:
                distances[key] = meters
        return dict(radius=radius,distances=distances)


def suggestions(c,key,position=None):
    row = c.execute('SELECT segments FROM tracks WHERE id=?',(key,)).fetchone()
    if not row:
        raise HTTPException(404,'Track nicht gefunden.')
    radius,duplicate = limits(c)
    geometry = None
    result = []
    for p in c.execute('''SELECT w.*, EXISTS(SELECT 1 FROM track_waypoints l WHERE
            l.track_id=? AND l.waypoint_id=w.id) AS linked FROM waypoints w WHERE w.active=1''',(key,)):
        point = p['latitude'],p['longitude']
        if position is not None:
            distance = core.R*1000*core.arc(position,point)
            if not duplicate or distance>duplicate:
                continue
        elif p['linked']:
            continue
        geometry = geometry or Geometry(row[0])
        meters = geometry.distance(point,radius)
        if position is None and meters is None:
            continue
        titles = [json.loads(meta).get('Trackname') or title for title,meta in c.execute(
            '''SELECT t.title,t.meta FROM tracks t JOIN track_waypoints l ON t.id=l.track_id
               WHERE l.waypoint_id=? ORDER BY t.start DESC''',(p['id'],))]
        result.append(dict(p,meters=meters,distance=distance if position is not None else meters,titles=titles))
    return sorted(result,key=lambda p:p['distance'])


def duplicates(key,lat,lon):
    try:
        position = core.coord(lat,lon)
    except ValueError:
        raise HTTPException(422,'Ungültige Position.')
    with core.db() as c:
        c.execute('BEGIN')
        return suggestions(c,key,position)
