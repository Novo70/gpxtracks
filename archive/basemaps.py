"""Additional XYZ sources in the existing parameter table."""
import json
import re

DEFAULTS = {'basemaps': '[]'}
QUARANTINED = ('invalid_basemaps', 'invalid_tiles', 'invalid_attribution')
SATELLITE = 'https://api.maptiler.com/tiles/satellite-v2/{z}/{x}/{y}.jpg'


def validate(raw, check_url):
    try:
        items = json.loads(raw)
    except (ValueError, RecursionError):
        raise ValueError('Ungültige Kartendienste.') from None
    if not isinstance(items, list) or len(items) > 16:
        raise ValueError('Höchstens 16 Kartendienste einrichten.')
    ids, names = set(), set()
    for item in items:
        if (not isinstance(item, dict) or set(item) != {'id','name','url','credit','zoom','enabled','key'}
                or not all(isinstance(item[k], str) for k in ('id','name','url','credit','key'))
                or not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}', item['id'])
                or type(item['enabled']) is not bool or type(item['zoom']) is not int
                or not 1 <= item['zoom'] <= 22):
            raise ValueError('Kartendienst und Zoomstufe (1–22) prüfen.')
        name = item['name'].strip().casefold()
        if not name or len(name)>60 or name in names or item['id']=='off' or item['id'] in ids:
            raise ValueError('Bitte eindeutige Kartennamen mit maximal 60 Zeichen verwenden.')
        ids.add(item['id'])
        names.add(name)
        if not item['url'] or not item['credit'].strip() or len(item['credit'])>200:
            raise ValueError('Kartenadresse und Quellenangabe prüfen.')
        check_url(item['url'], tiles=True)
        if any(p['key_param'] and p['source']['url'] == item['url'] for p in PRESETS):
            if not re.fullmatch(r'[a-zA-Z0-9_-]{1,128}', item['key']):
                raise ValueError('Öffentlichen MapTiler-Schlüssel prüfen.')
        elif item['key']:
            raise ValueError('Schlüssel nur für MapTiler-Satellitenbilder zulässig.')


# Preserve the previous browser-side migration, including the IDs and default order.
LEGACY_PRESETS = [
    dict(id='osm', name='Standardkarte', url='https://tile.openstreetmap.org/{z}/{x}/{y}.png',
         credit='© OpenStreetMap-Mitwirkende', zoom=19, enabled=True, key=''),
    dict(id='topo', name='Topografisch', url='https://a.tile.opentopomap.org/{z}/{x}/{y}.png',
         credit='© OpenStreetMap-Mitwirkende, SRTM · © OpenTopoMap (CC-BY-SA)', zoom=17, enabled=True, key='')
]


# Keep legacy IDs and order frozen. Capabilities are never persisted with user input.
PRESETS = [
    dict(source=LEGACY_PRESETS[0], provider='OpenStreetMap', terrain=True, key_param=None),
    dict(source=LEGACY_PRESETS[1], provider='OpenTopoMap', terrain=True, key_param=None),
    dict(source=dict(id='sat', name='Satellit', url=SATELLITE, credit='© MapTiler',
                     zoom=22, enabled=True, key=''),
         provider='MapTiler', terrain=True, key_param='key', dem='maptiler'),
]


def migrated(options, check_url):
    """Normalize old and new backups without changing an explicitly configured list."""
    raw = options.get('basemaps', '')
    if not raw:
        url = options.get('tiles', '').strip()
        items = []
        if url:
            preset = next((p for p in LEGACY_PRESETS if p['url'] == url),
                          dict(id='legacy', name='Bisherige Karte', zoom=19, enabled=True, key=''))
            items = [dict(preset, url=url, credit=options.get('attribution', '').strip())]
            items.extend(p for p in LEGACY_PRESETS if p['url'] != url)
        raw = json.dumps(items, ensure_ascii=False)
    validate(raw, check_url)
    return raw


def replaced(previous, values):
    """Only a genuinely changed list counts as a repair, not JSON reformatting."""
    return (any(key in previous for key in QUARANTINED)
            and json.loads(values['basemaps']) != json.loads(previous['basemaps']))


def normalize(conn, check_url, *, recover=False):
    """Validate current settings and consume any leftover legacy keys once."""
    options = dict(conn.execute("SELECT name,wert FROM parameter WHERE name IN ('basemaps','tiles','attribution')"))
    disabled = False
    try:
        if not all(isinstance(value, str) for value in options.values()):
            raise ValueError('Ungültige Karteneinstellungen.')
        raw = migrated(options, check_url)
    except ValueError:
        if not recover:
            raise
        # Quarantine original values locally. They may contain keys or private URLs.
        conn.executemany("INSERT OR REPLACE INTO parameter(name,wert) VALUES (?,?)",
                         [('invalid_'+name, value) for name,value in options.items()])
        conn.execute("INSERT OR REPLACE INTO parameter(name,wert) VALUES ('tiles_enabled','0')")
        raw = '[]'
        disabled = True
    if options.get('basemaps') != raw:
        conn.execute("INSERT OR REPLACE INTO parameter(name,wert) VALUES ('basemaps',?)", (raw,))
    if 'tiles' in options or 'attribution' in options:
        conn.execute("DELETE FROM parameter WHERE name IN ('tiles','attribution')")
    return disabled
