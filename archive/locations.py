"""One background consumer; pending endpoints survive application restarts."""
import json
import logging
import socket
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit

from . import local_osm, core, places, settings, providers, events


FIELDS = ('town', 'region', 'country')
ENDS = ('origin', 'destination')


def init():
    with core.db() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS track_ends (
            id TEXT PRIMARY KEY, origin TEXT NOT NULL, destination TEXT NOT NULL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS locality (
            provider TEXT, point TEXT, label TEXT, failures INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(provider,point))''')

        c.execute('''CREATE TABLE IF NOT EXISTS reverse_health (
            provider TEXT PRIMARY KEY, streak INTEGER NOT NULL)''')
        columns = {row['name'] for row in c.execute('PRAGMA table_info(locality)')}
        c.execute('BEGIN IMMEDIATE')
        for name in FIELDS:
            if name not in columns:
                c.execute(f'ALTER TABLE locality ADD COLUMN {name} TEXT')
        if 'town' not in columns:
            for row in c.execute('SELECT rowid,label FROM locality WHERE label IS NOT NULL').fetchall():
                parts = row['label'].split(', ')
                if len(parts) == 3:
                    c.execute('UPDATE locality SET town=?,region=?,country=? WHERE rowid=?',
                              (*parts, row['rowid']))
        if 'zoom' not in columns:
            c.execute('''CREATE TABLE locality_new(
                provider TEXT, point TEXT, label TEXT, failures INTEGER NOT NULL DEFAULT 0,
                town TEXT, region TEXT, country TEXT, zoom INTEGER NOT NULL DEFAULT 10,
                PRIMARY KEY(provider,point,zoom))''')
            c.execute('''INSERT INTO locality_new SELECT provider,point,label,failures,town,region,country,
                CASE WHEN point IN (SELECT origin FROM track_ends UNION SELECT destination FROM track_ends)
                THEN 10 ELSE 14 END FROM locality''')
            c.execute('DROP TABLE locality')
            c.execute('ALTER TABLE locality_new RENAME TO locality')
        if 'location_edits' not in {r['name'] for r in c.execute('PRAGMA table_info(tracks)')}:
            c.execute("""ALTER TABLE tracks ADD COLUMN location_edits TEXT NOT NULL DEFAULT '{}'""")


def validate(edits):
    if not isinstance(edits, dict) or set(edits) - set(ENDS):
        raise ValueError()
    clean = {}
    for end, values in edits.items():
        if not isinstance(values, dict) or set(values) - set(FIELDS):
            raise ValueError()
        if any(not isinstance(v, str) or len(v) > 150 for v in values.values()):
            raise ValueError()
        clean[end] = {k: v.strip() for k,v in values.items() if v.strip()}
    return clean


def display(parts):
    return ', '.join(dict.fromkeys(value for value in parts if value))


def snapshot(c):
    params = settings.read()
    provider = params['reverse']
    unavailable = bool(provider) and blocked(params)
    limit = c.execute('SELECT until FROM places_limit WHERE provider=?', (provider,)).fetchone()
    paused = limit and limit[0] > time.time() + 5
    cache = {r['point']: r for r in c.execute('SELECT * FROM locality WHERE zoom=10 AND provider=?', (provider,))}
    local = params['osm_mode']!='online'
    ends_by_track = {k:json.loads(raw)['ends'] if not error else None for k,raw,error in
                     c.execute('SELECT id,result,error FROM osm_track')} if local else {}
    result = {}
    for track in c.execute('''SELECT t.id,t.location_edits,e.origin,e.destination
                              FROM tracks t LEFT JOIN track_ends e ON e.id=t.id'''):
        edits = json.loads(track['location_edits'])
        ends = result[track['id']] = {}
        for end in ENDS:
            row = cache.get(track[end])
            auto = {k: row[k] for k in FIELDS if row and row[k]}
            legacy = row['label'] if row and not auto else None
            if auto or legacy:
                state = 'Bestandsangabe' if legacy else 'Zugeordnet'
            elif row and row['label']=='':
                state = 'Kein Ort gefunden'
            elif not provider:
                state = 'Automatik aus'
            elif unavailable:
                state = 'API-Schlüssel prüfen'
            elif row and row['failures'] >= 3:
                state = 'Fehlgeschlagen'
            elif paused:
                state = 'Dienst pausiert'
            else:
                state = 'In Bearbeitung'
            if local:
                info = ends_by_track.get(track['id'])
                if info and end in info:
                    auto,legacy,state = info[end],None,'Lokal'
                elif info is None or params['osm_mode']=='local':
                    auto,legacy = {},None
                    state = ('Außerhalb der Regionen' if info is not None else
                             'Lokaler Fehler' if track['id'] in ends_by_track else 'In Bearbeitung')
            effective = auto | edits.get(end, {})
            label = display(effective.get(k) for k in FIELDS)
            ends[end] = dict(auto=auto, legacy=legacy, state=state, label=label or legacy)
    return result


def fill_queue(provider):
    with core.db() as c:
        missing = list(c.execute('SELECT id FROM tracks EXCEPT SELECT id FROM track_ends'))
        for (key,) in missing:
            row = c.execute('SELECT segments FROM tracks WHERE id=?', (key,)).fetchone()
            if row is None:
                continue
            segments = json.loads(row[0])
            endpoints = [f'{lat:.3f},{lon:.3f}' for lat, lon in (segments[0][0], segments[-1][-1])]
            with c:
                c.execute('BEGIN IMMEDIATE')
                if c.execute('SELECT 1 FROM tracks WHERE id=? AND segments=?',(key,row[0])).fetchone():
                    c.execute('INSERT OR IGNORE INTO track_ends VALUES (?,?,?)', (key, *endpoints))
        c.execute('''INSERT OR IGNORE INTO locality(provider,point)
                     SELECT ?,origin FROM track_ends UNION SELECT ?,destination FROM track_ends''',
                  (provider, provider))


class InvalidReply(ValueError):
    """Only raised with fixed messages, never with remote response text."""


def reason_for(exc):
    if isinstance(exc,HTTPError):
        return f'HTTP {exc.code}'
    if isinstance(exc,InvalidReply):
        return str(exc)
    if isinstance(exc,places.ResponseTooLarge):
        return 'Antwort größer als 256 KiB'
    if isinstance(exc,(json.JSONDecodeError,UnicodeDecodeError)):
        return 'Antwort ist kein gültiges JSON'
    if isinstance(exc,socket.gaierror):
        return 'DNS-Auflösung fehlgeschlagen'
    if isinstance(exc,ssl.SSLCertVerificationError):
        return 'TLS-Zertifikat nicht vertrauenswürdig oder ungültig'
    if isinstance(exc,ssl.SSLError):
        return 'TLS-Verbindung fehlgeschlagen'
    if isinstance(exc,TimeoutError):
        return 'Zeitüberschreitung beim Verbindungsaufbau oder Empfang'
    if isinstance(exc,ConnectionRefusedError):
        return 'Verbindung abgelehnt'
    if isinstance(exc,places.ProtocolError):
        return 'HTTP-Antwort unvollständig oder ungültig'
    if isinstance(exc,OSError):
        return f'Netzwerkfehler (errno {exc.errno})' if exc.errno else 'Kein öffentlicher Endpunkt erreichbar'
    return 'Anfrage oder Antwortformat ungültig'


def components(data, intermediate=False):
    if isinstance(data,dict) and 'error' in data:
        if str(data['error']).strip().lower().rstrip('.') == 'unable to geocode':
            return [None]*3
        raise InvalidReply('Ortsdienst meldet Fehler im JSON')
    if not isinstance(data,dict):
        raise InvalidReply('JSON enthält kein Adressobjekt')
    address = data.get('address') if isinstance(data, dict) else None
    if not isinstance(address, dict):
        raise InvalidReply('Adressfeld im JSON fehlt oder ist ungültig')
    parts = []
    names = ('village','hamlet','town','city','municipality') if intermediate else (
        'city','town','village','municipality','hamlet','county')
    for group in [names,
                  ('state','region','province'), ('country',)]:
        for field in group:
            value = address.get(field)
            if isinstance(value, str) and value.strip():
                parts.append(value.strip()[:150])
                break
        else:
            parts.append(None)
    if not any(parts) and not address:
        raise InvalidReply('Leeres Adressobjekt')
    return parts


def blocked(params):
    return params['provider'] == 'maps_co' and (not providers.get_key() or settings.rejected())


def step(enqueue=True, params=None):
    params = params or settings.read()
    provider = params['reverse']
    if not provider or params['osm_mode']=='local':
        return 5
    if enqueue:
        fill_queue(provider)
    if blocked(params):
        return 5
    with places.lock, core.db() as c:
        if settings.read()!=params:
            return 1
        allowed = local_osm.allow_point(params)
        c.create_function('osm_allowed',1,allowed)
        job = c.execute('''SELECT point,failures FROM locality
            WHERE zoom=10 AND provider=? AND label IS NULL AND failures<3 AND osm_allowed(point)
            AND point IN (SELECT origin FROM track_ends UNION SELECT destination FROM track_ends)
            ORDER BY failures,rowid LIMIT 1''',(provider,)).fetchone()
        intermediate = not job
        if intermediate and params['route_places']=='1':
            job = c.execute('''SELECT l.point,l.failures FROM locality l
                WHERE l.zoom=14 AND l.provider=? AND osm_allowed(l.point) AND l.label IS NULL AND l.failures<3
                AND EXISTS (SELECT 1 FROM route_sample s JOIN route_index r ON r.id=s.id
                            WHERE s.zoom=14 AND s.point=l.point AND r.spacing=?)
                ORDER BY l.failures,l.rowid LIMIT 1''',(provider,int(params['sample_m']))).fetchone()
        manual = c.execute("""SELECT rowid,target,intermediate FROM track_refresh
                              WHERE kind='places' AND status='open' ORDER BY rowid LIMIT 1""").fetchone()
        if manual:
            if settings.read()!=params:
                return 1
            job = (manual['target'],0)
            intermediate = manual['intermediate']
        if not job:
            return 5
        point, failures = job
        if not allowed(point) or settings.read()!=params:
            return 1
        zoom = 14 if intermediate else 10
        shared = params['geocoder']
        same_host = urlsplit(shared).hostname == urlsplit(provider).hostname
        endpoints = {provider, shared} if same_host else {provider}
        until = max((row[0] for key in endpoints for row in c.execute(
            'SELECT until FROM places_limit WHERE provider=?', (key,))), default=0)
        if until > time.time():
            return min(5, until - time.time() + 0.1)
        pause = float(params['interval'])
        for key in endpoints:
            places.cooldown(key, pause)
        lat, lon = point.split(',')
        try:
            result = components(places.request_json(provider, dict(lat=lat, lon=lon, format='jsonv2',
                           zoom=zoom, addressdetails=1, **{'accept-language':'de'})), intermediate)
        except (OSError, places.ProtocolError, ValueError, TypeError) as exc:
            if isinstance(exc, HTTPError) and exc.code in (401,403) and params['provider']=='maps_co':
                events.record('Ortszuordnung','Zugriff abgelehnt. API-Schlüssel prüfen.', 'Fehler')
                return 5
            limited = isinstance(exc, HTTPError) and exc.code in (429, 503)
            previous = c.execute('SELECT streak FROM reverse_health WHERE provider=?',(provider,)).fetchone()
            streak = min(5,previous[0]+1 if previous else 1)
            delay = 60 * 2**(streak-1)
            required = 0
            if isinstance(exc,HTTPError) and (limited or exc.headers.get('Retry-After')):
                required = places.wait_seconds(exc.headers.get('Retry-After'))
                delay = max(delay,required)
            for key in endpoints:
                places.cooldown(key, max(delay, pause), max(required,pause))
            reason = reason_for(exc)
            kind = 'Zwischenort' if intermediate else 'Start/Ziel'
            final = not limited and failures >= 2
            detail = f'Pause: {max(delay,pause):.0f} s.'
            if final:
                detail += ' Position nach drei Fehlern zurückgestellt.'
            events.record('Ortszuordnung', f'{kind}: {reason}. {detail}', 'Fehler' if final else 'Warnung')
            c.execute('INSERT OR REPLACE INTO reverse_health VALUES (?,?)',(provider,streak))
            if manual and not limited:
                c.execute("UPDATE track_refresh SET status='error' WHERE rowid=? AND kind='places' AND target=?",
                          (manual['rowid'],point))
            elif not limited:
                c.execute('UPDATE locality SET failures=failures+1 WHERE provider=? AND point=? AND zoom=?',
                          (provider, point, zoom))
            return 5
        if manual:
            c.execute("UPDATE track_refresh SET status='done' WHERE rowid=? AND kind='places' AND target=?",
                      (manual['rowid'],point))
        c.execute('DELETE FROM reverse_health WHERE provider=?',(provider,))
        c.execute('UPDATE locality SET label=?,town=?,region=?,country=?,failures=0 WHERE provider=? AND point=? AND zoom=?',
                  (display(result), *result, provider, point, zoom))
        return min(5, pause)


def run(stop):
    previous = None
    while not stop.wait(1):
        try:
            params = settings.read()
            provider = params['reverse']
            with core.db() as c:
                count = c.execute('SELECT count(*) FROM tracks').fetchone()[0]
            current = (provider, count, params['osm_mode'])
            delay = step(current != previous, params)
            previous = current
        except Exception:
            logging.exception('Ortszuordnung pausiert')
            events.record('Ortszuordnung','Hintergrundverarbeitung für 30 Sekunden pausiert.','Fehler')
            delay = 30
        if stop.wait(max(0, delay - 1)):
            return


def status():
    params = settings.read()
    provider = params['reverse']
    with core.db() as c:
        c.create_function('osm_allowed',1,local_osm.allow_point(params))
        counts = c.execute('''SELECT count(*), count(nullif(label,'')), coalesce(sum(failures>=3),0), coalesce(sum(label=''),0)
                            FROM locality WHERE provider=? AND osm_allowed(point) AND (point,zoom) IN (
                            SELECT origin,10 FROM track_ends UNION SELECT destination,10 FROM track_ends
                            UNION SELECT point,zoom FROM route_sample WHERE ?='1')''',
                           (provider,params['route_places'])).fetchone()
        limit = c.execute('SELECT until FROM places_limit WHERE provider=?', (provider,)).fetchone()
    return dict(blocked=blocked(settings.read()), total=counts[0], done=counts[1], failed=counts[2], missing=counts[3],
                wait=max(0, int(limit[0]-time.time())) if limit else 0)


def retry():
    provider = settings.read()['reverse']
    with core.db() as c:
        c.execute('UPDATE locality SET failures=0 WHERE provider=? AND failures>=3', (provider,))
    return status()
