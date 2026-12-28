import json
import unittest

from archive import basemaps, settings


class MapTests(unittest.TestCase):
    source = dict(name='Karte', id='abc', zoom=19, enabled=True, credit='Quelle',
                  url='https://example.org/{z}/{x}/{y}.png', key='')

    def test_valid(self):
        for sources in ([], [self.source], [dict(self.source,url=basemaps.SATELLITE,key='Demo_1')]):
            raw = json.dumps(sources)
            self.assertEqual(settings.validate(dict(settings.DEFAULTS, basemaps=raw),restoring=True)[0]['basemaps'],raw)

    def test_invalid(self):
        for patch in [dict(zoom=True),dict(zoom=23),dict(url='http://example.org/{z}/{x}/{y}'),
                      dict(url=self.source['url']+'?token=123'),dict(key='abc'),dict(id='off'),
                      dict(url=basemaps.SATELLITE),dict(credit=' '),dict(enabled='0')]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                basemaps.validate(json.dumps([self.source|patch]),settings.check_url)
        for raw in ('{','{}','[null]',json.dumps([self.source]*2)):
            with self.assertRaises(ValueError):
                basemaps.validate(raw,settings.check_url)
