"""Personal track data and the ordered, shared activity catalogue."""
import json
import re

from fastapi import HTTPException

SPEED_DEFAULTS = {'0':15, '1':15, '2':90, '3':90, '4':35}

DEFAULT = dict(version=0, default='', items=[
    dict(id=str(i), name=name, icon=icon, color='#'+color, enabled=True, difficulty=i<5, max_speed=SPEED_DEFAULTS.get(str(i)))
    for i,(name,icon,color) in enumerate([
        ('Wandern','🥾','00786b'), ('Spaziergang','🚶','64820d'), ('Fahrradtour','🚲','1456b3'),
        ('Mountainbike','🚵','7545a5'), ('Laufen','🏃','af2358'), ('Autofahrt','🚗','a04707'),
        ('Motorradtour','🏍️','873f35'), ('Bahnfahrt','🚆','334155'), ('Bootsfahrt','⛵','007ea8'),
        ('Flug','✈️','604bd4'), ('Sonstiges','•','984685')])])
OPTIONS = {'Bewertung':list('12345'), 'Schwierigkeit':['Sehr leicht','Leicht','Mittel','Schwer','Sehr schwer'],
           'Tourenform':['Rundtour','Streckentour','Hin- und Rückweg']}
WEATHER = ['Sonnig','Heiter','Bewölkt','Nebel','Regen','Gewitter','Schnee','Wind']
FIELDS = {'Trackname','Aktivität','Tags','Wetter','Notizen',*OPTIONS}


def catalogue(c):
    row = c.execute("SELECT wert FROM parameter WHERE name='activities'").fetchone()
    if not row:
        return DEFAULT
    data = json.loads(row[0])
    # Older catalogues and backups predate speed limits. Explicit null disables checks.
    if isinstance(data, dict) and isinstance(data.get('items'), list):
        for item in data['items']:
            if isinstance(item, dict) and isinstance(item.get('id'), str):
                item.setdefault('max_speed', SPEED_DEFAULTS.get(item['id']))
    return data


def speed_limits(items):
    limits = {item['id']:item['max_speed'] for item in items}
    limits[None] = min((v for v in limits.values() if v is not None), default=None)
    return limits


def validate(data):
    if (not isinstance(data,dict) or data.keys()!=DEFAULT.keys() or type(data['version'])!=int or data['version']<0
            or not isinstance(data['items'],list) or len(data['items'])>100):
        raise ValueError('Aktivitäten prüfen (maximal 100).')
    ids, names = set(), {'ohne aktivität'}
    for a in data['items']:
        if (not isinstance(a,dict) or a.keys()!=DEFAULT['items'][0].keys()
                or not all(isinstance(a[k],str) for k in ('id','name','color','icon'))
                or not re.fullmatch('[a-zA-Z0-9_-]{1,48}',a['id']) or a['id'] in ids
                or not re.fullmatch('#[a-fA-F0-9]{6}',a['color']) or not 1<=len(a['icon'].strip())<=12
                or not isinstance(a['enabled'],bool) or not isinstance(a['difficulty'],bool)):
            raise ValueError('Symbol und Farbe der Aktivitäten prüfen.')
        limit = a['max_speed']
        if limit is not None and (type(limit) not in (int,float) or not 0 < limit < float('inf')):
            raise ValueError('Höchstgeschwindigkeit muss positiv oder leer sein.')
        a['name'] = a['name'].strip()
        if not 1<=len(a['name'])<=60 or a['name'].casefold() in names:
            raise ValueError('Jede Aktivität braucht einen eindeutigen Namen (maximal 60 Zeichen).')
        ids.add(a['id'])
        names.add(a['name'].casefold())
    if data['default']!='' and not any(a['enabled'] and a['id']==data['default'] for a in data['items']):
        raise ValueError('Bitte eine aktive Standardaktivität auswählen.')
    return ids


def save(c,data):
    ids = validate(data)
    old = catalogue(c)
    if old==data:
        return
    if old['version']!=data['version']:
        raise ValueError('Aktivitäten wurden geändert. Bitte neu laden.')
    removed = {a['id'] for a in old['items']} - ids
    if removed and any(json.loads(row[0]).get('Aktivität') in removed for row in c.execute('SELECT meta FROM tracks')):
        raise ValueError('Verwendete Aktivitäten zuerst neu zuordnen oder deaktivieren.')
    c.execute("INSERT OR REPLACE INTO parameter VALUES ('activities',?)",
              (json.dumps(dict(data,version=data['version']+1)),))


def split(value):
    unique = {}
    for part in re.split('[,;]',value):
        if part.strip():
            unique.setdefault(part.strip().casefold(),part.strip())
    return list(unique.values())


def visible(raw):
    # Old free-text fields have no reliable mapping to the new choices.
    return {k:v for k,v in raw.items() if k in FIELDS and v.strip()
            and (k not in OPTIONS or v in OPTIONS[k])
            and (k!='Wetter' or set(split(v))<=set(WEATHER))}


def clean(meta,items,previous):
    if not isinstance(meta,dict) or not all(k in FIELDS and isinstance(v,str) for k,v in meta.items()):
        raise ValueError()
    result = {k:v.strip() for k,v in meta.items() if v.strip()}
    if visible(result)!=result:
        raise ValueError()
    for k in ('Wetter','Tags'):
        if k in result:
            result[k] = ', '.join(split(result[k]))
            if not result[k]:
                del result[k]
    if any(len(v)>{'Notizen':10000,'Tags':2000}.get(k,500) for k,v in result.items()):
        raise HTTPException(422,'Eingabe zu lang. Bitte Namen, Stichwörter oder Notizen kürzen.')
    key = result.get('Aktivität')
    if key:
        activity = items.get(key)
        if not activity or not activity['enabled'] and key!=previous.get('Aktivität'):
            raise HTTPException(422,'Aktivität nicht verfügbar. Bitte Auswahl prüfen.')
    return result


def bulk(db,body):
    rows,patch = body['tracks'],body['meta']
    if (not isinstance(rows,list) or not rows or not isinstance(patch,dict)
            or not patch or set(patch)-{'Aktivität','Tags'} or not all(isinstance(v,str) for v in patch.values())):
        raise ValueError()
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        items = {a['id']:a for a in catalogue(c)['items']}
        for row in rows:
            if not isinstance(row,dict) or not isinstance(row['id'],str) or type(row['revision'])!=int:
                raise ValueError()
            args = row['id'],row['revision']
            found = c.execute('SELECT meta FROM tracks WHERE id=? AND revision=?',args).fetchone()
            if not found:
                raise HTTPException(409,'Auswahl wurde geändert. Keine Änderungen gespeichert. Bitte neu laden.')
            old = visible(json.loads(found[0]))
            new = old | patch
            if 'Tags' in patch:
                new['Tags'] = old.get('Tags','')+','+patch['Tags']
            result = clean(new,items,old)
            c.execute('UPDATE tracks SET meta=?,revision=revision+1 WHERE id=? AND revision=?',
                      (json.dumps(result),*args))
    return {'count':len(rows)}
