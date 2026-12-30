import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from archive import core, main


class CompressionTest(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, GPX_DATA=tmp))
        self.enterContext(patch.object(main,'start_workers'))
        self.enterContext(patch.object(main,'stop_workers'))
        self.client = self.enterContext(TestClient(main.app))
        self.raw = b'<gpx><trk><desc>'+b'Wald '*700+b'</desc><trkseg><trkpt lat="51" lon="9"/></trkseg></trk></gpx>'
        _,key = core.ingest('weg.gpx',self.raw)
        self.track = '/api/tracks/'+key

    def test_json_negotiation(self):
        url = self.track+'/details'
        for encoding,compress in [('identity',False),('br',False),('gzip;q=0',False),
                                  ('deflate, gzip',True),('GZIP;q=0.7',True)]:
            with self.subTest(encoding=encoding):
                r = self.client.get(url,headers={'Accept-Encoding':encoding})
                self.assertEqual(r.json()['description'],('Wald '*700).strip())
                self.assertIn('Accept-Encoding',r.headers['vary'])
                self.assertEqual(r.headers.get('content-encoding'),'gzip' if compress else None)
                self.assertEqual(int(r.headers['content-length'])<len(r.content),compress)

    def test_small_json_and_downloads(self):
        for url in (self.track+'/geometry',self.track+'/original',self.track+'/kml','/api/backup','/openapi.json'):
            with self.subTest(url=url):
                r = self.client.get(url,headers={'Accept-Encoding':'gzip'})
                r.raise_for_status()
                self.assertNotIn('content-encoding',r.headers)
                if url.endswith('/original'):
                    self.assertEqual(r.content,self.raw)

    def test_large_response_and_zip(self):
        with core.db() as c:
            c.execute('UPDATE tracks SET description=?', ('ü'*150000,))
        response = self.client.get(self.track+'/details',headers={'Accept-Encoding':'gzip'})
        self.assertEqual(response.headers['content-encoding'],'gzip')
        self.assertEqual(response.json()['description'],'ü'*150000)
        download = self.client.post('/api/export',json={'ids':[self.track.split('/')[-1]],'mode':'original'},
                                    headers={'X-GPX-Action':'1','Accept-Encoding':'gzip'})
        download.raise_for_status()
        self.assertNotIn('content-encoding',download.headers)
        self.assertTrue(download.content.startswith(b'PK'))
