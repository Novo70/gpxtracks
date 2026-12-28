import json
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from archive import share
from archive.main import app

FRONTEND = Path(__file__).resolve().parents[1] / 'frontend'


class ShareTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        index = patch.object(share, 'INDEX', FRONTEND / 'index.html')
        index.start()
        self.addCleanup(index.stop)

    def test_manifest(self):
        manifest = json.loads((FRONTEND / 'public/manifest.webmanifest').read_text())
        self.assertEqual(manifest['display'], 'standalone')
        self.assertEqual(manifest['share_target']['action'], './teilen')
        self.assertEqual(manifest['share_target']['params']['files'][0]['name'], 'files')
        self.assertEqual({i['sizes'] for i in manifest['icons']}, {'192x192', '512x512'})
        for icon in manifest['icons']:
            png = (FRONTEND / 'public' / icon['src']).read_bytes()
            self.assertEqual([int.from_bytes(png[i:i+4], 'big') for i in (16,20)],
                             list(map(int, icon['sizes'].split('x'))))

    @patch('archive.core.ingest')
    def test_pending_only(self, ingest):
        r = self.client.post('/gpx/teilen', files=[
            ('files', ('<img onerror=x>.gpx', b'abc')),
            ('files', ('Tour.GPX', b'def'))])
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers['cache-control'], 'no-store')
        self.assertIn('&lt;img onerror=x&gt;.gpx', r.text)
        self.assertNotIn('<img onerror=x>', r.text)
        self.assertIn('YWJj', r.text)
        self.assertIn('ZGVm', r.text)
        self.assertEqual(r.text.count('data-gpx-share='), 2)
        ingest.assert_not_called()

    def test_bad_shares(self):
        for files in [[('files', ('invalid.txt', b'abc'))], [('files', ('empty.gpx', b''))],
                      [('other', ('bad.gpx', b'a'))], [('files', ('x.gpx', b'a'))]*11]:
            self.assertEqual(self.client.post('/gpx/teilen', files=files).status_code, 400)
        self.assertEqual(self.client.post('/gpx/teilen', content=b'x').status_code, 415)
        self.assertEqual(self.client.post('/gpx/teilen', headers={'Sec-Fetch-Site':'cross-site'}).status_code, 403)

    @patch.object(share, 'LIMIT', 5)
    def test_limits(self):
        for size in (3, 65537):
            r = self.client.post('/gpx/teilen', files=[('files', ('a.gpx', b'x'*size))]*2)
            self.assertEqual(r.status_code, 413)
