"""Only send credentials to the exact HTTPS endpoints of the selected provider."""
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

MAPS_HOST = 'geocode.maps.co'
MAPS = {name: f'https://{MAPS_HOST}/{route}' for name, route in
        [('geocoder', 'search'), ('reverse', 'reverse')]}


def key_path():
    return Path(os.getenv('GPX_DATA', 'data')) / 'maps-co.key'


def get_key():
    try:
        return key_path().read_text(encoding='ascii').strip()
    except FileNotFoundError:
        return ''


def replace_key(value):
    path = key_path()
    if not value:
        path.unlink(missing_ok=True)
        return
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(value.encode('ascii'))
            tmp.close()
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def headers(url, config):
    if config['provider'] != 'maps_co' or url not in MAPS.values():
        return {}
    key = get_key()
    if not key:
        raise ValueError('API-Schlüssel fehlt.')
    return {'Authorization': 'Bearer ' + key}
