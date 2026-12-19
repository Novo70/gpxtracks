"""Shared cache for equivalent public mirrors; separate health and timing per endpoint."""
import math
import time
from urllib.parse import urlsplit

from . import settings, places, events


def init(c):
    c.execute("""CREATE TABLE IF NOT EXISTS poi_server(
        provider TEXT PRIMARY KEY, day INTEGER, samples INTEGER, seconds REAL,
        outages INTEGER, started REAL)""")
    # Keep existing FOSSGIS cache keys. Import branches from a previously used mirror
    # only where no valid local data exists, including all children of split cells.
    if c.execute('SELECT 1 FROM poi_area WHERE provider=? LIMIT 1',(settings.BACKUP,)).fetchone():
        with c:
            c.execute("""INSERT INTO poi_area(provider,cell,data,failures,retry_at,timeouts)
                SELECT ?,cell,data,failures,retry_at,timeouts FROM poi_area WHERE provider=?
                ON CONFLICT(provider,cell) DO UPDATE SET data=excluded.data,failures=0,retry_at=0,timeouts=0
                WHERE poi_area.data IS NULL AND excluded.data IS NOT NULL""",(settings.MAIN,settings.BACKUP))
            c.execute('UPDATE route_index SET provider=?,areas_total=NULL WHERE provider IN (?,?)',
                      (settings.MAIN,settings.MAIN,settings.BACKUP))
            c.execute('DELETE FROM poi_area WHERE provider=?',(settings.BACKUP,))


def endpoints(source):
    return tuple(settings.SERVERS) if source==settings.MAIN else (source,)


def label(url):
    return settings.SERVERS.get(url,urlsplit(url).hostname or '')


def server(c,url,day):
    usage = c.execute('SELECT requests FROM poi_usage WHERE provider=? AND day=?',(url,day)).fetchone()
    health = c.execute('SELECT * FROM poi_health WHERE provider=?',(url,)).fetchone()
    stats = c.execute('SELECT * FROM poi_server WHERE provider=?',(url,)).fetchone()
    limit = c.execute('SELECT until,protected FROM places_limit WHERE provider=?',(url,)).fetchone()
    today = health and health['day']==day
    mean = stats['seconds']/stats['samples'] if stats and stats['day']==day and stats['samples'] else None
    return dict(url=url,name=label(url),requests=usage[0] if usage else 0,
                success=health['success'] if today else 0,errors=health['errors'] if today else 0,
                offset=health['offset'] if today else 0,reason=health['reason'] if health else '',
                outages=stats['outages'] if stats else 0,started=stats['started'] if stats else 0,
                average=mean,until=limit[0] if limit else 0,protected=limit[1] if limit else 0)


def budget(c,source,params=None):
    params = params or settings.read()
    now = time.time()
    day = int(now//86400)
    maximum = int(params['poi_daily'])
    servers = [server(c,url,day) for url in endpoints(source)]
    servers.sort(key=lambda s:s['url']!=params['overpass'])
    active = servers[0]
    # Only switch on technical outages, never in response to a quota or Retry-After.
    # Return to the primary automatically when its backoff expires.
    if (len(servers)==2 and params['poi_failover']=='1' and active['until']>now
            and active['outages']>=int(params['poi_switch_after'])
            and servers[1]['until']<active['until']):
        active = servers[1]
    totals = {k:sum(s[k] for s in servers) for k in ('requests','success','errors','offset')}
    used = totals['requests']-totals.pop('offset')
    until = active['until']
    reason = active['reason'] if until>now else ''
    for s in servers:
        gap = s['started']+int(params['poi_interval']) if s['started'] else 0
        if max(s['protected'],gap)>until:
            until = max(s['protected'],gap)
            reason = 'Mindestabstand oder Anbieterfrist'
    if used>=maximum and (day+1)*86400>=until:
        until = (day+1)*86400
        reason = 'Tageslimit erreicht'
    return dict(**totals,used=used,maximum=maximum,servers=servers,active=active['url'],
                reason=(reason or 'Mindestabstand') if until>now else '',
                wait=max(0,math.ceil(until-now)),until=math.ceil(until) if until>now else None)


def reserve(c,source,params):
    with c:
        c.execute('BEGIN IMMEDIATE')
        state = budget(c,source,params)
        if state['wait']:
            return None
        url = state['active']
        now = time.time()
        day = int(now//86400)
        c.execute("""INSERT INTO poi_usage VALUES (?,?,1) ON CONFLICT(provider) DO UPDATE SET
            requests=CASE WHEN day=excluded.day THEN requests+1 ELSE 1 END,day=excluded.day""",(url,day))
        c.execute("""INSERT INTO poi_health VALUES (?,?,0,0,0,0,'') ON CONFLICT(provider)
            DO UPDATE SET day=excluded.day,success=0,errors=0,offset=0 WHERE day!=excluded.day""",(url,day))
        c.execute("""INSERT INTO poi_server VALUES (?,?,0,0,0,?) ON CONFLICT(provider) DO UPDATE SET
            started=excluded.started,day=excluded.day,
            samples=CASE WHEN day=excluded.day THEN samples ELSE 0 END,
            seconds=CASE WHEN day=excluded.day THEN seconds ELSE 0 END""",(url,day,now))
        gap = int(params['poi_interval'])
        places.set_limit(c,url,gap,gap)
    if state['used']+1>=state['maximum']:
        events.record('Strecke',f"Tageslimit von {state['maximum']} Gebietsabfragen erreicht. Weiter ab 00:00 UTC.")
    return url


def record(c,url,elapsed,outage=False):
    c.execute("""UPDATE poi_server SET samples=samples+1,seconds=seconds+?,
        outages=CASE WHEN ? THEN min(7,outages+1) ELSE 0 END WHERE provider=?""",(elapsed,outage,url))


def release(c,source):
    day = int(time.time()//86400)
    for url in endpoints(source):
        c.execute("""INSERT INTO poi_health
            SELECT provider,day,0,0,requests,0,'' FROM poi_usage WHERE provider=? AND day=?
            ON CONFLICT(provider) DO UPDATE SET offset=excluded.offset,day=excluded.day""",(url,day))


def reset(c,source):
    for url in endpoints(source):
        places.reset(c,url)
        c.execute("UPDATE poi_health SET streak=0,reason='' WHERE provider=?",(url,))
        c.execute('UPDATE poi_server SET outages=0 WHERE provider=?',(url,))
