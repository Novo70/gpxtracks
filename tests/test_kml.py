import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from fastapi.testclient import TestClient

from archive.main import app

H = {'X-GPX-Action': '1'}
GPX = b'''<gpx><trk><name>A &amp; B</name>
<trkseg><trkpt lat="51" lon="9"/><trkpt lat="51.1" lon="9.2"/></trkseg>
<trkseg><trkpt lat="52" lon="10"/></trkseg></trk></gpx>'''


class KmlTest(unittest.TestCase):
    def test_download(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict('os.environ', GPX_DATA=folder))
        client = self.enterContext(TestClient(app))
        client.post('/api/import?name=test.gpx', headers=H, content=GPX)
        url = '/api/tracks/' + client.get('/api/tracks').json()[0]['id']
        category = client.get('/api/settings').json()['waypoint_categories']['items'][0]['id']
        saved = client.post(url+'/waypoints', headers=H, json=dict(action='save', name='A < B',
                            latitude=51, longitude=9, category_id=category, description='privat'))
        self.assertEqual(saved.status_code, 200, saved.text)
        result = client.get(url+'/kml')
        self.assertEqual(result.headers['content-type'], 'application/vnd.google-earth.kml+xml')
        root = ET.fromstring(result.content)
        self.assertEqual(root.tag, '{http://www.opengis.net/kml/2.2}kml')
        self.assertEqual([x.text for x in root.findall('.//{*}name')], ['A & B'])
        self.assertEqual(root.findtext('.//{*}LineString/{*}coordinates'), '9.0,51.0 9.2,51.1')
        self.assertEqual(root.findtext('.//{*}Point/{*}coordinates'), '10.0,52.0')
        extra = client.get(url+'/kml?include_waypoints=true')
        self.assertNotIn('privat', extra.text)
        self.assertEqual([x.text for x in ET.fromstring(extra.content).findall('.//{*}name')], ['A & B','A < B'])
        self.assertEqual(client.get(url+'/original').content, GPX)
        self.assertEqual(client.get('/api/tracks/missing/kml').status_code, 404)
