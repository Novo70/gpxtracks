"""Shared settings. Only the first installation reads the legacy environment."""
import os
import re
from urllib.parse import urlsplit

from .core import db
from . import basemaps, proximity, providers, categories, metadata, waypoints

MAIN = 'https://overpass-api.de/api/interpreter'
BACKUP = 'https://overpass.private.coffee/api/interpreter'
SERVERS = {MAIN:'FOSSGIS',BACKUP:'Private.coffee'}


def area_source(url):
    return MAIN if url in SERVERS else url


BACKUP_DEFAULTS = dict(backup_path='/backup', backup_db='Datenbank', backup_gpx='GPX',
                       backup_suffix='_bearbeitet', backup_year='1', backup_replace='0',
                       backup_schedule='off', backup_time='03:00', backup_keep='14', backup_auto_gpx='0')


def backup_options(data):
    options = {k:data.get(k) for k in BACKUP_DEFAULTS}
    if not all(isinstance(v,str) for v in options.values()):
        raise ValueError('Sicherungseinstellungen unvollständig.')
    root = options['backup_path']
    names = [options['backup_db'], options['backup_gpx']]
    if (root.split('/')[0:2]!=['','backup'] or len(root)>180 or names[0].casefold()==names[1].casefold()
            or any(not re.fullmatch(r'[\w-][\w -]{0,59}',part) for part in root.split('/')[2:]+names)):
        raise ValueError('Unter /backup zwei verschiedene Ordner wählen. Buchstaben, Ziffern, Leerzeichen, - und _ sind erlaubt.')
    if not re.fullmatch(r'[\w-]{1,32}',options['backup_suffix']):
        raise ValueError('Dateizusatz prüfen. Buchstaben, Ziffern, - und _ sind erlaubt.')
    if (options['backup_schedule'] not in ('off','daily','weekly','monthly')
            or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',options['backup_time'])
            or not re.fullmatch(r'[1-9][0-9]{0,2}',options['backup_keep'])
            or any(options[k] not in ('0','1') for k in ('backup_auto_gpx','backup_year','backup_replace'))):
        raise ValueError('Sicherungsintervall, Uhrzeit und Anzahl (1 bis 999) prüfen.')
    return options


DEFAULTS = dict(**basemaps.DEFAULTS,**proximity.DEFAULTS,**BACKUP_DEFAULTS,osm_mode='online',osm_days='0',osm_m='750',poi_failover='1', poi_switch_after='3', poi_timeout='90', poi_daily='100', poi_interval='10',
                elevation_enabled='1', elevation_window='50', elevation_threshold='3',
                poi_auto='1', poi_log_all='0', route_places='0', sample_m='1000', overpass='', loop_m='100', provider='custom', reverse='', geocoder='', tiles_enabled='1', radius='15', interval='1.1')


def check_url(url, tiles=False):
    if not url:
        return
    try:
        parts = urlsplit(url)
        if (len(url) > 1024 or not re.fullmatch(r'https://[a-zA-Z0-9.-]+(?::443)?/[^?#\s\\]*', url)
                or not parts.hostname or parts.port not in (None, 443)):
            raise ValueError()
        if tiles:
            for token in ('{x}', '{y}', '{z}'):
                if url.count(token) != 1:
                    raise ValueError()
                url = url.replace(token, '')
        if '{' in url or '}' in url or not url.isascii():
            raise ValueError()
    except ValueError:
        raise ValueError('HTTPS-Adresse ohne Zugangsdaten oder Suchparameter prüfen. Karten brauchen {z}, {x} und {y}.')


def init():
    with db() as c:
        categories.init(c)
        values = DEFAULTS.copy()
        if not c.execute("SELECT 1 FROM parameter WHERE name='geocoder'").fetchone():
            legacy = os.getenv('GPX_GEOCODER_URL', '').strip()
            try:
                check_url(legacy)
                values['geocoder'] = legacy
            except ValueError:
                pass  # Unsupported legacy endpoints must not prevent startup.
        disabled = basemaps.normalize(c, check_url, recover=True)
        c.executemany('INSERT OR IGNORE INTO parameter VALUES (?,?)', values.items())
    # events.record opens its own writer. Release the settings transaction first.
    if disabled:
        from . import events
        events.record('System', 'Ungültige Karteneinstellungen. Hintergrundkarten wurden deaktiviert. '
                      'Bitte die Kartendarstellung prüfen.', 'Fehler')


def read():
    with db() as c:
        return {k: v for k, v in c.execute('SELECT name, wert FROM parameter') if k in DEFAULTS}


def rejected():
    with db() as c:
        return bool(c.execute("SELECT 1 FROM provider_error WHERE provider='maps_co'").fetchone())


# Inactive URLs are deliberately absent from read(), the workers' configuration.
REMEMBER = ('geocoder','reverse','overpass')


def public():
    with db() as c:
        invalid_maps = c.execute('SELECT 1 FROM parameter WHERE name IN (?,?,?) LIMIT 1',
                                 basemaps.QUARANTINED).fetchone() is not None
        options = categories.read(c)
        activities = metadata.catalogue(c)
        waypoint_categories = waypoints.settings_catalogue(c)
        saved = {k:v for k,v in c.execute("SELECT name,wert FROM parameter WHERE name LIKE 'saved_%'")}
        active = {k:v for k,v in c.execute('SELECT name,wert FROM parameter') if k in DEFAULTS}
    urls = {k:saved.get('saved_'+k,'') for k in REMEMBER}
    for k in REMEMBER:
        if active[k] and (k=='overpass' or active['provider']=='custom'):
            urls[k] = active[k]
    return dict(active, invalid_maps=invalid_maps, basemap_presets=basemaps.PRESETS, activities=activities, waypoint_categories=waypoint_categories, saved_urls=urls, categories=options, overpass_servers=SERVERS,
                key_saved=bool(providers.get_key()), maps_endpoints=providers.MAPS)


def check_reverse(url):
    host = urlsplit(url).hostname
    if host and host.rstrip('.')=='nominatim.openstreetmap.org':
        raise ValueError('Für automatische Abfragen bitte einen dafür zugelassenen Dienst wählen.')


def validate(data, restoring=False):
    if not isinstance(data, dict):
        raise ValueError('Ungültige Einstellungen.')
    data = data.copy()
    data.pop('invalid_maps', None)
    if not isinstance(data.pop('discard_invalid_maps', False), bool):
        raise ValueError('Ungültige Bestätigung für die Karteneinstellungen.')
    data.pop('basemap_presets',None)
    data.pop('activities',None)
    data.pop('waypoint_categories',None)
    options = data.pop('categories',None)
    data.pop('key_saved', None)
    data.pop('overpass_servers',None)
    data.pop('maps_endpoints', None)
    saved = data.pop('saved_urls',{})
    if not isinstance(saved,dict) or set(saved)-set(REMEMBER):
        raise ValueError('Ungültige Dienstadressen.')
    for field,url in saved.items():
        if not isinstance(url,str):
            raise ValueError('Ungültige Dienstadresse.')
        check_url(url)
        if field=='reverse':
            check_reverse(url)
    key = data.pop('api_key', '')
    remove = data.pop('remove_key', False)
    if not isinstance(key, str) or not isinstance(remove, bool):
        raise ValueError('Ungültiger Schlüssel.')
    key = key.strip()
    if key and (remove or not re.fullmatch(r'[!-~]{1,512}', key)):
        raise ValueError('API-Schlüssel prüfen.')
    if (not isinstance(data, dict) or data.keys() != DEFAULTS.keys()
            or not all(isinstance(v, str) for v in data.values())):
        raise ValueError('Unvollständige Einstellungen.')
    values = {k: v.strip() for k, v in data.items()}
    for field,low,high in [('waypoint_radius',10,1000),('waypoint_duplicate',0,100)]:
        if not re.fullmatch(r'[0-9]{1,4}',values[field]) or not low<=int(values[field])<=high:
            raise ValueError(f'Abstand für persönliche Wegpunkte von {low} bis {high} m wählen.')
    backup_options(values)
    if values['osm_mode'] not in ('local','hybrid','online') or values['osm_days'] not in ('0','7','30','90'):
        raise ValueError('OSM-Betrieb und Aktualisierung prüfen.')
    if not re.fullmatch(r'[0-9]{1,4}',values['osm_m']) or int(values['osm_m'])>5000:
        raise ValueError('Abstand zu Ortschaften von 0 bis 5000 m wählen.')
    if values['provider'] not in ('custom', 'maps_co'):
        raise ValueError('Unbekannter Anbieter.')
    if values['provider'] == 'maps_co':
        if any(values[k] and values[k] != url for k,url in providers.MAPS.items()):
            raise ValueError('Ungültige Dienstadresse für Geocode.maps.co.')
        if (values['geocoder'] or values['reverse']) and not restoring and (remove or not (key or providers.get_key())):
            raise ValueError('Bitte API-Schlüssel hinterlegen oder beide Dienste deaktivieren.')
    elif key:
        raise ValueError('Bitte zuerst Geocode.maps.co auswählen.')
    if values['elevation_enabled'] not in ('0','1'):
        raise ValueError('Höhenglättung prüfen.')
    for field,low,high in [('elevation_window',5,500),('elevation_threshold',0,30)]:
        if not re.fullmatch(r'[0-9]{1,3}',values[field]) or not low<=int(values[field])<=high:
            raise ValueError('Glättungsstrecke (5–500 m) und Mindesthöhenänderung (0–30 m) prüfen.')
    if values['tiles_enabled'] not in ('0', '1'):
        raise ValueError('Ungültige Einstellung für die Hintergrundkarte.')
    check_url(values['overpass'])
    if values['poi_failover'] not in ('0','1'):
        raise ValueError('Serverwechsel prüfen.')
    for field,low,high in [('poi_switch_after',1,7),('poi_timeout',30,180),
                           ('poi_daily',1,1000),('poi_interval',10,3600)]:
        if not re.fullmatch(r'[0-9]{1,4}',values[field]) or not low<=int(values[field])<=high:
            raise ValueError('Overpass-Grenzwerte prüfen.')
    if values['poi_log_all'] not in ('0','1'):
        raise ValueError('POI-Protokollierung prüfen.')
    if values['poi_auto'] not in ('0','1'):
        raise ValueError('POI-Automatik prüfen.')
    if values['route_places'] not in ('0','1'):
        raise ValueError('Ortszuordnung prüfen.')
    if not values['reverse']:
        values['route_places'] = '0'
    for field, low, high in [('sample_m',250,10000),]:
        if not re.fullmatch(r'[0-9]{1,5}', values[field]) or not low <= int(values[field]) <= high:
            raise ValueError('Stichprobenabstand für Zwischenorte (250–10000 m) prüfen.')
    check_url(values['reverse'])
    check_reverse(values['reverse'])
    check_url(values['geocoder'])
    basemaps.validate(values['basemaps'], check_url)
    if not re.fullmatch(r'[0-9]{1,4}', values['loop_m']) or int(values['loop_m']) > 5000:
        raise ValueError('Rundtrack-Abstand muss zwischen 0 und 5000 Metern liegen.')
    for field, low, high in [('radius', 0.1, 1000), ('interval', 1.1, 3600)]:
        v = values[field]
        if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', v) or not low <= float(v) <= high:
            raise ValueError('Radius (0,1–1000 km) oder Wartezeit (1,1–3600 s) prüfen.')
    return values, options, saved, key, remove


def save(data):
    values, options, saved, key, remove = validate(data)
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        if 'activities' in data:
            metadata.save(c,data['activities'])
        if 'waypoint_categories' in data:
            waypoints.save_categories(c,data['waypoint_categories'])
        if options is not None:
            categories.save(c,options)
        previous = dict(c.execute('SELECT name,wert FROM parameter'))
        for field in REMEMBER:
            # Built-in maps.co endpoints are constants, never overwrite custom URLs with them.
            custom = field=='overpass' or values['provider']=='custom'
            old = previous[field] if field=='overpass' or previous['provider']=='custom' else ''
            url = (values[field] if custom else '') or saved.get(field) or old
            if url:
                c.execute('INSERT OR REPLACE INTO parameter(name,wert) VALUES (?,?)',('saved_'+field,url))
        if values['backup_auto_gpx']=='0' and previous.get('backup_auto_gpx')=='1':
            c.execute('DELETE FROM export_queue')
        if previous['osm_mode']!=values['osm_mode']:
            for table in ('route_index','route_sample','track_refresh'):
                c.execute('DELETE FROM '+table)
        if previous['osm_m']!=values['osm_m']:
            c.execute('DELETE FROM osm_track')
        for kind,fields in [('places',('provider','reverse','route_places','sample_m')),
                            ('pois',('overpass',))]:
            if kind=='pois' and area_source(previous['overpass'])==area_source(values['overpass']):
                continue
            if any(previous[k]!=values[k] for k in fields):
                c.execute('DELETE FROM track_refresh WHERE kind=?',(kind,))
        c.executemany('UPDATE parameter SET wert=? WHERE name=?', [(v, k) for k, v in values.items()])
        # The form submits all sections together. Toggling visibility alone is not a repair.
        if data.get('discard_invalid_maps') or basemaps.replaced(previous, values):
            c.execute('DELETE FROM parameter WHERE name IN (?,?,?)', basemaps.QUARANTINED)
        if key or remove:
            providers.replace_key(key)
            c.execute("DELETE FROM provider_error WHERE provider='maps_co'")
    return public()
