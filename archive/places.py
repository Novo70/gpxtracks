"""User-triggered forward geocoding. The single application process serializes misses."""
import json
import ipaddress
import socket
from http.client import HTTPSConnection, HTTPException as ProtocolError
import threading
import time
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from . import __version__, settings, providers

from fastapi import HTTPException
from .core import coord, db

lock = threading.Lock()


def init():
    with db() as c:
        c.execute('CREATE TABLE IF NOT EXISTS places_cache (provider TEXT, q TEXT, data TEXT, expires REAL, PRIMARY KEY(provider,q))')
        c.execute('CREATE TABLE IF NOT EXISTS places_limit (provider TEXT PRIMARY KEY, until REAL NOT NULL)')
        if 'protected' not in {r['name'] for r in c.execute('PRAGMA table_info(places_limit)')}:
            c.execute('BEGIN IMMEDIATE')
            c.execute('ALTER TABLE places_limit ADD COLUMN protected REAL NOT NULL DEFAULT 0')
            # Old deadlines may come from Retry-After.
            c.execute('UPDATE places_limit SET protected=until')


class PublicHTTPS(HTTPSConnection):
    """Connect to the checked address, retaining the hostname for TLS."""
    def connect(self):
        last_error = None
        for family, kind, proto, _, addr in socket.getaddrinfo(
                self.host, self.port, type=socket.SOCK_STREAM):
            ip = ipaddress.ip_address(addr[0])
            if not ip.is_global or ip.is_multicast:
                continue
            with socket.socket(family, kind, proto) as sock:
                sock.settimeout(self.timeout)
                try:
                    sock.connect(addr)
                except OSError as exc:
                    last_error = exc
                    continue
                self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
                return
        if last_error is not None:
            raise last_error
        raise OSError('Kein öffentlicher Endpunkt erreichbar')


class ResponseTooLarge(ValueError):
    pass


def request_json(provider, params):
    settings.check_url(provider)
    parts = urlsplit(provider)
    path = parts.path + '?' + urlencode(params)
    headers = {'User-Agent':f'gpxTracks/{__version__} (self-hosted GPX archive)'}
    headers.update(providers.headers(provider, settings.read()))
    conn = PublicHTTPS(parts.hostname, timeout=6)
    try:
        conn.request('GET', path, headers=headers)
        with conn.getresponse() as response:
            if response.status != 200:  # Never follow redirects to other hosts.
                if 'Authorization' in headers and response.status in (401, 403):
                    with db() as c:
                        c.execute("INSERT OR REPLACE INTO provider_error VALUES ('maps_co',?)", (response.status,))
                raise HTTPError(provider, response.status, 'Dienstfehler', response.headers, None)
            raw = response.read(256*1024+1)
            if len(raw)>256*1024:
                raise ResponseTooLarge()
            rows = json.loads(raw)
    finally:
        conn.close()
    return rows


def download(provider, q):
    rows = request_json(provider, {'q':q,'format':'jsonv2','limit':5,'accept-language':'de'})
    if not isinstance(rows,list):
        raise ValueError()
    return [dict(name=str(row['display_name']),lat=a,lon=b) for row in rows[:5]
            for a,b in [coord(row['lat'],row['lon'])]]


def set_limit(c, provider, seconds, protected=0):
    now = time.time()
    c.execute('''INSERT INTO places_limit(provider,until,protected) VALUES (?,?,?)
        ON CONFLICT(provider) DO UPDATE SET
        until=max(places_limit.protected,excluded.until),
        protected=max(places_limit.protected,excluded.protected)''',
        (provider,now+max(seconds,protected),now+protected))


def cooldown(provider, seconds, protected=None):
    with db() as c:
        set_limit(c,provider,seconds,seconds if protected is None else protected)


def reset(c, provider):
    c.execute('UPDATE places_limit SET until=protected WHERE provider=?',(provider,))


def wait_seconds(header):
    try:
        return max(60,int(header))
    except (TypeError,ValueError):
        try:
            return max(60,parsedate_to_datetime(header).timestamp()-time.time())
        except (ValueError,TypeError,OverflowError):
            return 60


def local_matches(query):
    """Read only locality names and coordinates from existing regional databases."""
    from contextlib import closing
    from . import catalog, regions, osm_query

    entries = catalog.entries()
    keys = sorted(regions.installed(),key=lambda k:(-len(entries[k]['parents']),k))
    needle = query.casefold()
    matches = {}
    limit = 12
    for key in keys:
        record = entries[key]
        parents = record['parents']
        area = [record['name']]
        if parents:
            area.append(entries[parents[-1]]['name'])
        with closing(osm_query.readonly(regions.path(key))) as connection:
            connection.create_function('fold',1,str.casefold,deterministic=True)
            rows = connection.execute("""
                SELECT osm,name,lat,lon,fold(name) AS folded FROM locality
                WHERE instr(fold(name),?)>0
                ORDER BY folded=? DESC, instr(folded,?)=1 DESC, length(name),folded,osm
                LIMIT ?
            """,(needle,needle,needle,limit))
            for osm,name,lat,lon,folded in rows:
                # The same OSM object can be present in several overlapping extracts.
                rank = (folded!=needle,not folded.startswith(needle),len(name),folded,osm)
                matches.setdefault(osm,(rank,dict(name=name,area=', '.join(area),lat=lat,lon=lon)))
    results = [hit for _,hit in sorted(matches.values())[:limit]]
    labels = [(hit['name'],hit['area']) for hit in results]
    for hit,label in zip(results,labels):
        if labels.count(label)>1:
            hit['area']+=f" · {hit['lat']:.4f}, {hit['lon']:.4f}"
    return results


def lookup(query,source=None):
    q=' '.join(query.split())
    if not 2 <= len(q) <= 150:
        raise HTTPException(422,'Bitte einen Ortsnamen mit 2 bis 150 Zeichen eingeben.')
    params=settings.read()
    mode=params['osm_mode']
    # The suggestions endpoint must never go online, even after a mode change in another tab.
    if source=='local' or (source is None and mode!='online'):
        return local_matches(q)
    if mode=='local':
        raise HTTPException(409,'Online-Ortssuche ist in der Betriebsart „Nur lokal“ deaktiviert.')
    provider=params['geocoder']
    if not provider:
        raise HTTPException(503,'Ortsdienst nicht eingerichtet. Koordinaten und Kartenauswahl funktionieren weiterhin.')
    endpoints = {provider}
    if urlsplit(params['reverse']).hostname == urlsplit(provider).hostname:
        endpoints.add(params['reverse'])
    key=q.casefold()
    with lock:
        with db() as c:
            hit=c.execute('SELECT data FROM places_cache WHERE provider=? AND q=? AND expires>?',(provider,key,time.time())).fetchone()
            if hit:
                return json.loads(hit[0])
            limit=max((r[0] for endpoint in endpoints for r in c.execute(
                'SELECT until FROM places_limit WHERE provider=?',(endpoint,))),default=0)
        if params['provider']=='maps_co' and (not providers.get_key() or settings.rejected()):
            raise HTTPException(503,'Geocode.maps.co: API-Schlüssel fehlt oder wurde abgelehnt. Bitte Einstellungen prüfen.')
        delay=limit-time.time()
        if delay>0:
            raise HTTPException(429,f'Ortsdienst pausiert. Bitte in {int(delay)+1} Sekunden erneut suchen.')
        for endpoint in endpoints:
            cooldown(endpoint,float(params['interval']))
        try:
            results=download(provider,q)
        except HTTPError as exc:
            if exc.code in (401,403) and params['provider']=='maps_co':
                raise HTTPException(503,'Geocode.maps.co: Zugriff abgelehnt. Bitte API-Schlüssel prüfen.') from exc
            if exc.code in (429,503):
                seconds=wait_seconds(exc.headers.get('Retry-After'))
                for endpoint in endpoints:
                    cooldown(endpoint,max(seconds, float(params["interval"])))
                raise HTTPException(503,f'Ortsdienst pausiert. Bitte in {int(seconds)} Sekunden erneut suchen.') from exc
            raise HTTPException(502,'Ortsdienst meldet einen Fehler.') from exc
        except (ProtocolError,OSError,URLError,ValueError,TypeError,KeyError) as exc:
            raise HTTPException(502,'Ortsdienst nicht erreichbar oder Antwort ungültig.') from exc
        with db() as c:
            c.execute('INSERT OR REPLACE INTO places_cache VALUES (?,?,?,?)',(provider,key,json.dumps(results),time.time()+86400*(180 if results else 1)))
        return results
