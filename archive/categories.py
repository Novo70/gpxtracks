"""Category preferences apply to local results, never to the download budget."""
DEFAULTS = {
    'castle': ('Burgen und Schlösser',300),
    'ruins': ('Ruinen',250),
    'viewpoint': ('Aussichtspunkte',150),
    'tower': ('Aussichtstürme',200),
    'museum': ('Museen',150),
    'attraction': ('Touristische Attraktionen',200),
    'historic_building': ('Historische Gebäude',150),
    'archaeological_site': ('Archäologische Fundstätten',150),
    'natural_monument': ('Naturdenkmäler',150),
    'peak': ('Gipfel',200),
    'waterfall': ('Wasserfälle',200),
    'cave_entrance': ('Höhlen',100),
    'monument': ('Denkmäler und Gedenkstätten',75),
    'church': ('Kirchen',100),
    'artwork': ('Kunstwerke',50),
    'gallery': ('Galerien',75),
    'stolperstein': ('Stolpersteine',25),
    'theme_park': ('Freizeitparks und Zoos',200),
}
OFF = {'church','artwork','gallery','stolperstein','theme_park'}
ALIASES = {'fort':'castle','lighthouse':'tower','memorial':'monument','zoo':'theme_park'}


def init(c):
    c.execute('''CREATE TABLE IF NOT EXISTS poi_categories(
        code TEXT PRIMARY KEY, enabled INTEGER NOT NULL, meters INTEGER NOT NULL)''')
    c.executemany('INSERT OR IGNORE INTO poi_categories VALUES (?,?,?)',
                  ((k,k not in OFF,v[1]) for k,v in DEFAULTS.items()))


def read(c):
    rows = {r[0]:r for r in c.execute('SELECT * FROM poi_categories')}
    return {k:dict(name=name,enabled=bool(rows[k][1]),meters=rows[k][2],
                   default_enabled=k not in OFF,default_meters=m)
            for k,(name,m) in DEFAULTS.items()}


def save(c,options):
    if not isinstance(options,dict) or options.keys()!=DEFAULTS.keys():
        raise ValueError('Unvollständige Kategorien.')
    for code,item in options.items():
        if (not isinstance(item,dict) or type(item.get('enabled')) is not bool
                or type(item.get('meters')) is not int or not 10<=item['meters']<=1000):
            raise ValueError('Pro Kategorie sind 10 bis 1000 ganze Meter zulässig.')
        c.execute('UPDATE poi_categories SET enabled=?,meters=? WHERE code=?',
                  (item['enabled'],item['meters'],code))


def classify(tags):
    if 'stolperstein' in (tags.get('memorial'),tags.get('memorial:type')):
        return 'stolperstein'
    if (tags.get('natural')=='monument' or tags.get('denotation')=='natural_monument'
            or tags.get('protect_class')=='3' or tags.get('protection_title','').lower()=='naturdenkmal'):
        return 'natural_monument'
    historic = tags.get('historic')
    if historic in ('building','manor','house','palace','farm','mill') or (
            tags.get('building') and historic=='yes'):
        return 'historic_building'
    for k in ('historic','tourism','natural','man_made','building'):
        value = tags.get(k)
        if value in DEFAULTS or value in ALIASES:
            return ALIASES.get(value,value)
    return None


def visible(hits,options):
    for p in hits:
        option = options.get(p.get('code'))
        if option and option['enabled'] and p['meters']<=option['meters']:
            yield p
