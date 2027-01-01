"""Split a saved editor snapshot without changing the source GPX."""
import xml.etree.ElementTree as ET
import hashlib
import json

from fastapi import HTTPException

from . import core, metadata, waypoints


SPLIT_PREFIX = 'Track geteilt · '


def name_tracks(root, name):
    name = name.strip()
    if not 1 <= len(name) <= 500:
        raise HTTPException(422, 'Bitte einen Tracknamen mit bis zu 500 Zeichen angeben.')
    for track in root.findall('{*}trk'):
        node = track.find('{*}name')
        if node is None:
            node = ET.Element(track.tag[:-3] + 'name')
            track.insert(0, node)
        node.text = name


def divide(parts, segment, point):
    if (type(segment) is not int or type(point) is not int
            or not 0 <= segment < len(parts) or not 0 <= point < len(parts[segment])):
        raise HTTPException(422, 'Ungültiger Trennpunkt.')
    first = parts[:segment] + [parts[segment][:point+1]]
    second = [parts[segment][point:]] + parts[segment+1:]
    if min(sum(map(len, first)), sum(map(len, second))) < 2:
        raise HTTPException(422, 'Jeder Teil benötigt mindestens zwei Punkte.')
    return first, second


def details(data, items, previous):
    selected = metadata.clean({'Trackname': data['name'], 'Aktivität': data['activity']},
                              items, previous)
    if 'Trackname' not in selected:
        raise HTTPException(422, 'Bitte beide Tracks benennen.')
    return selected


def assignments(key, first, second):
    # Compute distances before acquiring the write lock.
    with core.db() as c:
        points = waypoints.points(c, key)
    moves = []
    for wp in points:
        pos = (wp['latitude'], wp['longitude'])
        if core.distance_km(second, pos) < core.distance_km(first, pos):
            moves.append(wp['id'])
    return points, moves


def store(c, key, row, body, values, links):
    """Called after saving the first part, inside the same write transaction."""
    previous = json.loads(row['meta'])
    items = {a['id']: a for a in metadata.catalogue(c)['items']}
    left = details(body['first'], items, previous)
    right = details(body['second'], items, {})
    previous.pop('Aktivität', None)
    previous.update(left)
    edits = json.loads(row['location_edits'])
    destination = {'destination': edits.pop('destination')} if 'destination' in edits else {}
    second_id = hashlib.sha256(values['original']).hexdigest()
    values['filename'] = core.basename(right['Trackname'])[:200] + '.gpx'
    values['location_edits'] = json.dumps(destination)
    status = core.insert_import(c, second_id, values, meta=right)
    if status != 'importiert':
        raise HTTPException(409, f'Zweiter Track {status}. Die Teilung wurde abgebrochen.')
    c.execute('UPDATE tracks SET meta=?,location_edits=? WHERE id=?',
              (json.dumps(previous), json.dumps(edits), key))
    points, moves = links
    if points != waypoints.points(c, key):
        raise HTTPException(409, 'Wegpunkte inzwischen geändert. Bitte erneut teilen.')
    c.executemany('UPDATE track_waypoints SET track_id=? WHERE track_id=? AND waypoint_id=?',
                  [(second_id, key, uid) for uid in moves])
    c.executemany('UPDATE waypoints SET version=version+1 WHERE id=?', [(uid,) for uid in moves])
    return second_id
