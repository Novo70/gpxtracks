"""Geofabrik download index, with separate display hierarchy and download paths."""
from functools import lru_cache
import json
import logging
import os
from pathlib import Path
import re
import tempfile
import threading
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

from fastapi import HTTPException
import shapely
from shapely.geometry import shape

BASE = 'https://download.geofabrik.de/'
INDEX = BASE+'index-v1.json'
BUNDLED = Path(__file__).with_name('regions.json')
LOCK = threading.Lock()
# The two island groups have different geographical parents at Geofabrik.
PARENTS = {'canary-islands':'spain','azores':'portugal','faroe-islands':'denmark'}
NAMES = {
    'germany':'Deutschland','austria':'Österreich','switzerland':'Schweiz','liechtenstein':'Liechtenstein',
    'ireland-and-northern-ireland':'Irland und Nordirland','great-britain':'Großbritannien',
    'france':'Frankreich','italy':'Italien','netherlands':'Niederlande','belgium':'Belgien',
    'luxembourg':'Luxemburg','poland':'Polen','czech-republic':'Tschechien','denmark':'Dänemark',
    'croatia':'Kroatien','portugal':'Portugal','spain':'Spanien','norway':'Norwegen','sweden':'Schweden',
    'finland':'Finnland','iceland':'Island','greece':'Griechenland','slovenia':'Slowenien',
    'slovakia':'Slowakei','hungary':'Ungarn','andorra':'Andorra','malta':'Malta',
}
NAMES.update({
    'albania':'Albanien','alps':'Alpen','azores':'Azoren','bosnia-herzegovina':'Bosnien und Herzegowina',
    'britain-and-ireland':'Großbritannien und Irland','bulgaria':'Bulgarien','cyprus':'Zypern',
    'dach':'Deutschland, Österreich und Schweiz','estonia':'Estland','faroe-islands':'Färöer',
    'georgia':'Georgien','guernsey-jersey':'Guernsey und Jersey','latvia':'Lettland','lithuania':'Litauen',
    'macedonia':'Nordmazedonien','moldova':'Republik Moldau','romania':'Rumänien','serbia':'Serbien',
    'turkey':'Türkei','united-kingdom':'Vereinigtes Königreich','scotland':'Schottland','falklands':'Falklandinseln',
    'islas-baleares':'Balearen','canary-islands':'Kanarische Inseln','andalucia':'Andalusien',
    'aragon':'Aragonien','asturias':'Asturien','cantabria':'Kantabrien','castilla-la-mancha':'Kastilien-La Mancha',
    'castilla-y-leon':'Kastilien und León','cataluna':'Katalonien','galicia':'Galicien','pais-vasco':'Baskenland',
    'alsace':'Elsass','bourgogne':'Burgund','corse':'Korsika','lorraine':'Lothringen','guyane':'Französisch-Guayana',
    'centro':'Mittelitalien','isole':'Sizilien und Sardinien','nord-est':'Nordostitalien',
    'nord-ovest':'Nordwestitalien','sud':'Süditalien','praha':'Prag','karlovarsky':'Region Karlsbad',
    'jihocesky':'Südböhmen','jihomoravsky':'Südmähren','stredocesky':'Mittelböhmen (mit Prag)',
    'liberecky':'Region Liberec','plzensky':'Region Pilsen','moravskoslezky':'Mährisch-Schlesien',
    'ustecky':'Region Ústí nad Labem','pardubicky':'Region Pardubice','vysocina':'Hochland (Vysočina)',
    'olomoucky':'Region Olmütz','kralovehradecky':'Region Königgrätz','zlinsky':'Region Zlín',
    'nord-norge':'Nordnorwegen','ostlandet':'Ostnorwegen','sorlandet':'Südnorwegen','vestlandet':'Westnorwegen',
    'svalbard-janmayen':'Spitzbergen und Jan Mayen','trondelag':'Trøndelag','noord-holland':'Nordholland',
    'zuid-holland':'Südholland','noord-brabant':'Nordbrabant','greater-london':'Großraum London',
    'dolnoslaskie':'Niederschlesien','kujawsko-pomorskie':'Kujawien-Pommern','lodzkie':'Łódź',
    'lubelskie':'Lublin','lubuskie':'Lebus','malopolskie':'Kleinpolen','mazowieckie':'Masowien',
    'opolskie':'Oppeln','podkarpackie':'Karpatenvorland','podlaskie':'Podlachien','pomorskie':'Pommern',
    'slaskie':'Schlesien','swietokrzyskie':'Heiligkreuz','warminsko-mazurskie':'Ermland-Masuren',
    'wielkopolskie':'Großpolen','zachodniopomorskie':'Westpommern',
})


def compile_index(document):
    """Keep the original extract ID even when a country has several levels."""
    features = {f['properties']['id']:f for f in document['features']}
    records,areas = {},{}
    for key,feature in features.items():
        if key=='europe':
            continue
        chain = []
        current = key
        while current in features and current not in chain and len(chain)<12:
            chain.append(current)
            current = PARENTS.get(current,features[current]['properties'].get('parent'))
            if current=='europe':
                break
        if current!='europe':
            continue
        props = feature['properties']
        urls = props['urls']
        if not urls.get('pbf') or not urls.get('geojson'):
            continue
        prefix = urls['pbf'].removesuffix('-latest.osm.pbf')
        if (not prefix.startswith(BASE) or urls['pbf']!=prefix+'-latest.osm.pbf'
                or urls['geojson']!=prefix+'.geojson'):
            raise ValueError('Unerwartete Downloadadresse')
        name = NAMES.get(key,props['name'].split('<')[0].strip())
        records[key] = dict(name=name,parents=chain[1:],path=prefix[len(BASE):],overlaps=[])
        area = shape(feature['geometry'])
        areas[key] = area if area.is_valid else shapely.make_valid(area)
    # Ignore tiny border strips but include true containment and cross-country packages.
    keys = list(areas)
    tree = shapely.STRtree(list(areas.values()))
    for i,key in enumerate(keys):
        area = areas[key]
        for j in tree.query(area):
            if j>=i:
                continue
            other = keys[j]
            if area.intersection(areas[other]).area > .05*min(area.area,areas[other].area):
                records[key]['overlaps'].append(other)
                records[other]['overlaps'].append(key)
    for record in records.values():
        record['overlaps'].sort()
    validate(records)
    return records


def validate(records):
    if not {'hessen','thueringen','germany','spain','canary-islands','islas-baleares'}<=records.keys():
        raise ValueError('Unvollständiger Katalog')
    for key,r in records.items():
        if (not re.fullmatch('[a-z0-9][a-z0-9_-]{0,99}',key)
                or not re.fullmatch('(?:[a-z0-9_-]+/){1,12}'+re.escape(key),r['path'])
                or not r['name'] or len(r['name'])>160 or not isinstance(r['name'],str)
                or any(k not in records for k in r['parents']+r['overlaps'])
                or any(records[k]['parents']!=r['parents'][i+1:] for i,k in enumerate(r['parents']))):
            raise ValueError('Ungültiger Regionseintrag')


def cache():
    return Path(os.getenv('GPX_DATA','data'))/'osm'/'catalog.json'


@lru_cache(maxsize=4)
def read(filename,stamp):
    try:
        records = json.loads(filename.read_text(encoding='utf-8'))
        validate(records)
        return records,stamp
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        if filename==BUNDLED:
            raise
        logging.warning('Ungültiger Regionskatalog, verwende mitgelieferte Daten')
        return read(BUNDLED,0)


def snapshot():
    filename = cache()
    try:
        stamp = filename.stat().st_mtime_ns
    except FileNotFoundError:
        return read(BUNDLED,0)
    return read(filename,stamp)


def entries():
    return snapshot()[0]


def item(key):
    if key not in entries():
        raise HTTPException(404,'Unbekannte OSM-Region.')
    return entries()[key]


def prefix(key):
    return BASE+item(key)['path']


def refresh():
    if not LOCK.acquire(blocking=False):
        raise HTTPException(409,'Der Katalog wird bereits geladen.')
    try:
        try:
            with urlopen(INDEX,timeout=60) as response:
                raw = response.read(32*1024*1024)
            records = compile_index(json.loads(raw))
            previous = entries()
            if len(records)<len(previous)*.8:
                raise ValueError('Unvollständiger Katalog')
            # Retain earlier extract IDs, including installed files which may disappear upstream.
            records = previous | records
            validate(records)
            target = cache()
            target.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.TemporaryDirectory(dir=target.parent) as folder:
                staged = Path(folder)/'catalog.json'
                staged.write_text(json.dumps(records,ensure_ascii=False),encoding='utf-8')
                os.replace(staged,target)
            read.cache_clear()
            return {'count':len(records)}
        except Exception as exc:
            logging.exception('Geofabrik-Katalog konnte nicht aktualisiert werden')
            raise HTTPException(502,'Katalogaktualisierung fehlgeschlagen. Die bisherige Auswahl bleibt verfügbar.') from exc
    finally:
        LOCK.release()


class HeadRedirect(HTTPRedirectHandler):
    # urllib's normal 307 handling can turn HEAD into a full PBF GET.
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not newurl.startswith(BASE):
            return None
        return Request(newurl,method='HEAD',headers={'Accept-Encoding':'identity'})


def size(key):
    request = Request(prefix(key)+'-latest.osm.pbf',method='HEAD',headers={'Accept-Encoding':'identity'})
    try:
        with build_opener(HeadRedirect).open(request,timeout=15) as response:
            length = int(response.headers.get('Content-Length',0))
            return {'bytes':length if response.status==200 and length>0 else None}
    except (OSError,ValueError):
        return {'bytes':None}
