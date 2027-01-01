"""Editable track snapshots. Original point references are local to a GPX segment."""
from collections import Counter
import json
import zlib
import xml.etree.ElementTree as ET
from datetime import datetime

from fastapi import HTTPException

from .gpx_xml import serialize
from .extractors import REGISTRY, geometry_values
from . import core, elevation, height_checks, settings, overview, track_split


def groups(root):
    for track in root.findall('{*}trk'):
        for group in track.findall('{*}trkseg'):
            nodes = group.findall('{*}trkpt')
            if nodes:
                yield track, group, nodes


def read_points(root):
    result = []
    for part, (_, _, nodes) in enumerate(groups(root)):
        segment = []
        for i, node in enumerate(nodes):
            lat, lon = core.coord(node.get('lat'), node.get('lon'))
            try:
                h = float(node.findtext('{*}ele', ''))
            except ValueError:
                h = None
            segment.append(dict(part=part, ref=i, lat=lat, lon=lon,
                                time=(node.findtext('{*}time') or '').strip() or None,
                                ele=h if h is not None and abs(h)<=100000 else None))
        result.append(segment)
    return result


def validated(data, original):
    result = []
    previous = -1
    for segment in data:
        part = segment[0]['part']
        if type(part) is not int or not previous < part < len(original):
            raise ValueError()
        previous = part
        points = []
        last = -1
        for p in segment:
            if p['part'] != part:
                raise ValueError()
            ref, h = p['ref'], p['ele']
            if h is not None and (type(h) not in (int,float) or not abs(h)<=100000):
                raise ValueError()
            lat, lon = core.coord(p['lat'],p['lon'])
            if ref is None:
                stamp = p.get('time')
                if stamp is not None:
                    if (not isinstance(stamp,str) or len(stamp)>40 or 'T' not in stamp or
                            datetime.fromisoformat(stamp.replace('Z','+00:00')).tzinfo is None):
                        raise ValueError()
                point = dict(part=part,ref=None,lat=lat,lon=lon,time=stamp)
                if stamp and p.get('estimated') is True:
                    point['estimated'] = True
            else:
                if type(ref) is not int or not last < ref < len(original[part]):
                    raise ValueError()
                point = dict(original[part][ref],lat=lat,lon=lon)
                last = ref
            if h is not None and p.get('terrain') is True:
                point['terrain'] = True
            points.append(dict(point,ele=h))
        result.append(points)
    if sum(map(len,result)) < 2:
        raise HTTPException(422,'Mindestens zwei Trackpunkte müssen erhalten bleiben.')
    return result


def render(root, original, segments):
    by_part = {s[0]['part']:s for s in segments}
    for part,(track,group,nodes) in enumerate(list(groups(root))):
        if part not in by_part:
            track.remove(group)
            continue
        ns = group.tag[:-len('trkseg')]
        children = []
        for p in by_part[part]:
            ref = p['ref']
            if ref is None:
                node = ET.Element(ns+'trkpt', lat=str(p['lat']), lon=str(p['lon']))
                if p['time']:
                    ET.SubElement(node,ns+'time').text = p['time']
            else:
                node = nodes[ref]
                for key in ('lat','lon'):
                    if p[key]!=original[part][ref][key]:
                        node.set(key,str(p[key]))
            if ref is None or original[part][ref]['ele'] != p['ele']:
                ele = node.find('{*}ele')
                if ele is not None:
                    node.remove(ele)
                if p['ele'] is not None:
                    ele = ET.Element(ns+'ele')
                    ele.text = str(p['ele'])
                    node.insert(0,ele)
            if p.get('terrain'):
                src = node.find('{*}src')
                if src is None:
                    src = ET.Element(ns+'src')
                    preceding = ('ele','time','magvar','geoidheight','name','cmt','desc')
                    pos = next((i for i,n in enumerate(node) if n.tag.removeprefix(ns) not in preceding),len(node))
                    node.insert(pos,src)
                credit = ('gpxTracks / Mapzen Terrain Tiles (AWS), adjusted elevation / '
                          'https://github.com/tilezen/joerd/blob/master/docs/attribution.md')
                if credit not in (src.text or ''):
                    src.text = (src.text+' / ' if src.text else '')+credit
            children.append(node)
        group[:] = children + [n for n in group if n.tag != nodes[0].tag]
    for parent in [root,*root.findall('{*}metadata')]:
        for bounds in parent.findall('{*}bounds'):
            parent.remove(bounds)
    return serialize(root)


def load(key, depth=1):
    with core.db() as c:
        c.execute('BEGIN')
        row = c.execute('SELECT original,revision,location_edits,title,meta FROM tracks WHERE id=?',(key,)).fetchone()
        if not row:
            raise HTTPException(404,'Track nicht gefunden.')
        history = [dict(r) for r in c.execute('''SELECT stamp,summary FROM track_edits
                   WHERE id=? ORDER BY revision DESC''',(key,))]
        versions = [json.loads(zlib.decompress(r[0])) for r in c.execute('''SELECT points
                    FROM track_edits WHERE id=? ORDER BY revision DESC LIMIT ?''',(key,depth))]
    root = ET.fromstring(row['original'])
    original = read_points(root)
    return row, root, original, history, versions


def editor(key):
    row, _, original, history, versions = load(key)
    return dict(revision=row['revision'],title=json.loads(row['meta']).get('Trackname') or row['title'],
                original=original,segments=versions[0] if versions else original,history=history)


def geometry(segments):
    return [[[p['lat'],p['lon']] for p in s] for s in segments]


def stats(segments, raw, params, original):
    lines = geometry(segments)
    km = core.R*sum(core.arc(a,b) for s in lines for a,b in zip(s,s[1:]))
    gap = core.gap(lines)
    first, last = segments[0][0]['time'], segments[-1][-1]['time']
    # Match the importer for unchanged endpoints, even with missing samples.
    if segments[0][0]['ref'] is not None or segments[-1][-1]['ref'] is not None:
        times = [p['time'] for s in segments for p in s if p['time']]
        if times:
            if segments[0][0]['part']==0 and segments[0][0]['ref']==0:
                first = times[0]
            if (segments[-1][-1]['part']==len(original)-1 and
                    segments[-1][-1]['ref']==len(original[-1])-1):
                last = times[-1]
    profile = elevation.profile(raw,int(params['elevation_window']),int(params['elevation_threshold']),
                                params['elevation_enabled']=='1') or {}
    return dict(count=sum(map(len,segments)),km=km,gap=gap,loop=km>0 and gap<=int(params['loop_m']),
                start=first,finish=last,up=profile.get('up'),down=profile.get('down'))


def changes(before, after):
    def index(parts):
        points, counts = {}, Counter()
        for segment in parts:
            for p in segment:
                key = (p['part'],p['ref'])
                if p['ref'] is None:
                    key += (p['lat'],p['lon'])
                    counts[key] += 1
                    key += (counts[key],)
                points[key] = (p['ele'],(p['time'],p.get('estimated')), (p['lat'],p['lon']))
        return points
    a,b = index(before),index(after)
    singular = {'Punkte verschoben':'Punkt verschoben','Höhen geändert':'Höhe geändert','Zeiten geändert':'Zeit geändert'}
    return ' · '.join(f'{n} {singular.get(label,label) if n==1 else label}' for n,label in [
        (len(a.keys()-b.keys()),'entfernt'),(len(b.keys()-a.keys()),'ergänzt'),
        (sum(a[k][2]!=b[k][2] for k in a.keys() & b.keys()),'Punkte verschoben'),
        (sum(a[k][0]!=b[k][0] for k in a.keys() & b.keys()),'Höhen geändert'),
        (sum(a[k][1]!=b[k][1] for k in a.keys() & b.keys()),'Zeiten geändert')] if n)


def time_note(segments):
    methods = {p.get('estimated',False) for s in segments for p in s if p['ref'] is None and p['time']}
    if not methods:
        return None
    if len(methods)>1:
        return 'Zeitangaben teilweise ergänzt und geschätzt'
    return 'Zeitangaben teilweise geschätzt' if True in methods else 'Zeitangaben manuell ergänzt'


def apply(key, body, save):
    row, root, original, history, versions = load(key,2)
    if body['revision'] != row['revision']:
        raise HTTPException(409,'Track inzwischen geändert. Bitte Editor neu öffnen.')
    before = versions[0] if versions else original
    action = body['action']
    if action=='split':
        after, second = track_split.divide(before, body['segment'], body['point'])
        second_root = ET.fromstring(row['original'])
        if save:
            track_split.name_tracks(second_root, body['second']['name'])
        second_raw = render(second_root, original, second)
        if len(second_raw)>32*1024*1024:
            raise HTTPException(413,'Zweiter Track ist zu groß.')
    elif action=='save':
        after = validated(body['segments'],original)
        if before==after:
            raise HTTPException(422,'Keine Änderung am Track.')
    elif action in ('undo','reset') and history:
        after = versions[1] if action=='undo' and len(versions)>1 else original
    else:
        raise ValueError()
    raw = row['original'] if after==original else render(root,original,after)
    if len(raw)>32*1024*1024:
        raise HTTPException(413,'Bearbeitete GPX ist zu groß.')
    params = settings.read()
    new = stats(after,raw,params,original)
    lines, old = geometry(after),geometry(before)
    summary = changes(before,after)
    if action=='split':
        if not save:
            return dict(first=new, second=stats(second,second_raw,params,original),
                        activity=json.loads(row['meta']).get('Aktivität',''))
        summary = track_split.SPLIT_PREFIX + summary
        values = core.prepare_import('Teil-2.gpx', second_raw)
        values['time_note'] = time_note(second)
        links = track_split.assignments(key, lines, geometry(second))
    if not save:
        prior = row['original'] if before==original else render(ET.fromstring(row['original']),original,before)
        edits = json.loads(row['location_edits'])
        warn = any(edits.get(end) and old[i][i]!=lines[i][i] for i,end in [(0,'origin'),(-1,'destination')])
        removed = history if action=='reset' else history[:1] if action=='undo' else []
        split_warning = any(h['summary'].startswith(track_split.SPLIT_PREFIX) for h in removed)
        return dict(before=stats(before,prior,params,original),after=new,summary=summary,warn=warn,
                    split_warning=split_warning)

    derived = geometry_values(lines)
    assignments = ','.join(f'{name}=?' for name in derived)
    checks = height_checks.analyze(raw)
    if action in ('save','split'):
        snapshot = zlib.compress(json.dumps(after,separators=(',',':')).encode())
    with core.db() as c:
        c.execute('BEGIN IMMEDIATE')
        if not c.execute(f'''UPDATE tracks SET time_note=?,edited=?,segments=?,km=?,{assignments},start=?,finish=?,
                          revision=revision+1 WHERE id=? AND revision=?''',
                         (time_note(after),None if after==original else raw,json.dumps(lines),new['km'],*derived.values(),
                          new['start'],new['finish'],key,row['revision'])).rowcount:
            raise HTTPException(409,'Track inzwischen geändert. Bitte Editor neu öffnen.')
        c.executemany('DELETE FROM extraction_errors WHERE track_id=? AND extractor=?',
                      [(key,step.name) for step in REGISTRY if step.source == 'segments'])
        if action=='reset':
            c.execute('DELETE FROM track_edits WHERE id=?',(key,))
        elif action=='undo':
            c.execute('DELETE FROM track_edits WHERE id=? AND revision=(SELECT max(revision) FROM track_edits WHERE id=?)',(key,key))
        else:
            c.execute('INSERT INTO track_edits(id,revision,summary,points) VALUES (?,?,?,?)',
                      (key,row['revision']+1,summary,snapshot))
        c.execute('''INSERT OR REPLACE INTO height_check(track_id,version,spikes,warnings,missing,empty,quality)
                     VALUES(?,?,?,?,?,?,?)''',(key,height_checks.VERSION,*checks))
        if c.execute("SELECT 1 FROM parameter WHERE name='backup_auto_gpx' AND wert='1'").fetchone():
            if after==original:
                c.execute('DELETE FROM export_queue WHERE id=?',(key,))
            else:
                c.execute('INSERT OR REPLACE INTO export_queue VALUES(?,?)',(key,row['revision']+1))
        if old!=lines:
            for table in ('route_index','route_sample','track_refresh','osm_track'):
                c.execute(f'DELETE FROM {table} WHERE id=?',(key,))
            ends = [f'{lat:.3f},{lon:.3f}' for lat,lon in (lines[0][0],lines[-1][-1])]
            c.execute('INSERT OR REPLACE INTO track_ends VALUES(?,?,?)',(key,*ends))
            c.execute('INSERT OR REPLACE INTO track_preview VALUES(?,?)',(key,json.dumps(overview.simplify(lines))))
        if action=='split':
            second_id = track_split.store(c, key, row, body, values, links)
            return dict(ok=True, geometry_changed=True, second_id=second_id)
    return dict(ok=True,geometry_changed=old!=lines)
