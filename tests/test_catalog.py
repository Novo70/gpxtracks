import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from io import BytesIO
from unittest.mock import patch

from fastapi import HTTPException
from shapely.geometry import box, mapping

from archive import catalog, local_osm, osm_import, osm_query, regions


class CatalogTest(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ,GPX_DATA=tmp))

    def test_islands_and_nested_regions(self):
        records = catalog.entries()
        self.assertEqual(records['oberbayern']['parents'],['bayern','germany'])
        self.assertIn('islas-baleares',records['spain']['overlaps'])
        self.assertNotIn('canary-islands',records['spain']['overlaps'])
        self.assertTrue(catalog.prefix('canary-islands').startswith(catalog.BASE+'africa/'))
        for key,name,lat,lon in [('islas-baleares','Balearen',39.57,2.65),
                                 ('canary-islands','Kanarische Inseln',28.683,-17.764)]:
            regions.root().mkdir(exist_ok=True)
            with closing(sqlite3.connect(regions.path(key))) as db,db:
                db.executescript(osm_import.SCHEMA)
                db.execute(f'PRAGMA application_id={osm_query.APPLICATION_ID}')
                db.execute("INSERT INTO metadata VALUES('outline',?)",(box(lon-.1,lat-.1,lon+.1,lat+.1).wkb,))
                osm_import.store_places(db,[('node/1','Testort','town',lat,lon)],[])
            result = local_osm.analyze([[(lat,lon)]],750,local_osm.version())
            self.assertEqual(result['ends']['origin'],dict(country='Spanien',region=name,town='Testort'))

    def test_refresh_preserves_existing_files_and_last_good_catalog(self):
        regions.root().mkdir(exist_ok=True)
        regions.path('thueringen').write_bytes(b'existing')
        features = []
        for i,(key,record) in enumerate(catalog.entries().items()):
            prefix = catalog.prefix(key)
            parent = (record['parents'] or ['europe'])[0]
            if key=='canary-islands':
                parent = 'africa'
            urls = dict(pbf=prefix+'-latest.osm.pbf',geojson=prefix+'.geojson')
            props = dict(id=key,name=record['name'],parent=parent,urls=urls)
            features.append(dict(properties=props,geometry=mapping(box(i,0,i+1,1))))
        raw = json.dumps(dict(features=features)).encode()
        with patch.object(catalog,'urlopen',return_value=BytesIO(raw)):
            catalog.refresh()
        self.assertGreater(catalog.snapshot()[1],0)
        self.assertEqual(catalog.item('canary-islands')['parents'],['spain'])
        previous = catalog.cache().read_bytes()
        with patch.object(catalog,'urlopen',return_value=BytesIO(b'{}')),self.assertLogs(level='ERROR'):
            with self.assertRaises(HTTPException) as error:
                catalog.refresh()
        self.assertEqual(error.exception.status_code,502)
        self.assertEqual(catalog.cache().read_bytes(),previous)
        self.assertEqual(regions.path('thueringen').read_bytes(),b'existing')

    def test_size_uses_head_even_on_redirect(self):
        with patch.object(catalog,'build_opener') as opener:
            send = opener.return_value.open
            reply = send.return_value.__enter__.return_value
            reply.status,reply.headers = 200,{'Content-Length':'23456'}
            self.assertEqual(catalog.size('islas-baleares'),{'bytes':23456})
            req = send.call_args.args[0]
            self.assertEqual(req.get_method(),'HEAD')
            redirect = catalog.HeadRedirect().redirect_request
            self.assertEqual(redirect(req,None,307,'',{},catalog.BASE+'other').get_method(),'HEAD')
            self.assertIsNone(redirect(req,None,307,'',{},'https://example.org/'))
            send.side_effect = TimeoutError()
            self.assertIsNone(catalog.size('hessen')['bytes'])
            with self.assertRaises(HTTPException):
                catalog.size('../bad')
