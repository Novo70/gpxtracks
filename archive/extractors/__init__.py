"""Only application-defined field names may enter this registry."""
from dataclasses import dataclass
from collections.abc import Callable
from typing import Literal

from ..geometry import bounds, gap
from .description import description
from .oruxmaps import gpx_extra


@dataclass(frozen=True)
class Extractor:
    name: str
    fields: tuple[str, ...]
    version: int
    source: Literal["original", "segments"]
    read: Callable
    rebuild_on_restore: bool = False

    def extract(self, data):
        result = self.read(data)
        return dict(zip(self.fields, (result,) if len(self.fields)==1 else result, strict=True))


REGISTRY = (
    Extractor('description', ('description',), 1, 'original', description),
    Extractor('gpx_extra', ('gpx_extra',), 2, 'original', gpx_extra),
    Extractor('gap_m', ('gap_m',), 1, 'segments', gap),
    Extractor('spatial_bounds', ('center_lat', 'center_lon', 'radius_km'), 1, 'segments', bounds, rebuild_on_restore=True),
)


def validate(steps):
    names, fields = set(), set()
    for step in steps:
        if not step.name.isidentifier() or step.name in names or not step.fields:
            raise ValueError(f'Ungültige oder doppelte Auswertung: {step.name}')
        names.add(step.name)
        for field in step.fields:
            if not field.isidentifier() or field.casefold() in fields:
                raise ValueError(f'Ungültiges oder mehrfach belegtes Feld: {field}')
            fields.add(field.casefold())


validate(REGISTRY)


def evaluate(root, segments, steps=REGISTRY):
    values = {}
    for step in steps:
        values.update(step.extract(root if step.source == 'original' else segments))
    return values


def geometry_values(segments):
    return evaluate(None, segments, (step for step in REGISTRY if step.source == 'segments'))


def invalidate(c, *, restoring=False):
    for step in REGISTRY:
        name = step.name + '_version'
        row = c.execute('SELECT wert FROM parameter WHERE name=?', (name,)).fetchone()
        rebuild = restoring and step.rebuild_on_restore
        if not rebuild and row and row[0] == str(step.version):
            continue
        c.execute('DELETE FROM extraction_errors WHERE extractor=?', (step.name,))
        # Unversioned 1.4 archives already contain the original v1 values.
        if rebuild or row or step.version != 1:
            assignments = ','.join(f'{field}=NULL' for field in step.fields)
            populated = ' OR '.join(f'{field} IS NOT NULL' for field in step.fields)
            c.execute(f'UPDATE tracks SET {assignments} WHERE {populated}')
        c.execute('INSERT OR REPLACE INTO parameter(name,wert) VALUES (?,?)', (name,str(step.version)))
