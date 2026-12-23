import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

from fastapi.testclient import TestClient

from archive.main import app

GPX = b'''<gpx xmlns="http://www.topografix.com/GPX/1/1" version="1.1" creator="test">
<trk><name>Test</name><trkseg>
<trkpt lat="50" lon="8"><ele>100</ele><time>2025-01-02T10:00:00Z</time></trkpt>
<trkpt lat="50" lon="8.001"><ele>101</ele><extensions><sample>42</sample></extensions></trkpt>
<trkpt lat="50" lon="8.002"><ele>102</ele><time>2025-01-02T10:05:00Z</time></trkpt>
</trkseg><trkseg/><trkseg>
<trkpt lat="52" lon="9"><ele>150</ele></trkpt>
<trkpt lat="52" lon="9.001"><ele>151</ele><time>2025-01-02T11:00:00Z</time></trkpt>
</trkseg></trk></gpx>'''
HEADERS = {'X-GPX-Action':'1'}


class EditorTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, GPX_DATA=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app).__enter__()
        self.addCleanup(self.client.__exit__,None,None,None)
        self.client.post('/api/import?name=test.gpx',content=GPX,headers=HEADERS)
        self.key = self.client.get('/api/tracks').json()[0]['id']
        self.base = '/api/tracks/'+self.key
        self.data = self.get('editor')
        self.parts = self.data['segments']

    def get(self,name):
        return self.client.get(self.base+'/'+name).json()

    def post(self,action='save',revision=0,save=True):
        return self.client.post(self.base+'/editor',params={'save':save},headers=HEADERS,
                                json=dict(revision=revision,action=action,segments=self.parts))

    def test_parallel_gpx_namespaces(self):
        from concurrent.futures import ThreadPoolExecutor
        from archive.gpx_xml import serialize
        def check(version):
            ns = f' xmlns="http://www.topografix.com/GPX/{version}"' if version else ''
            raw = (f'<gpx{ns} xmlns:t="http://www.garmin.com/xmlschemas/TrackPointExtension/v1" '
                   'xmlns:g="http://www.garmin.com/xmlschemas/GpxExtensions/v3" xmlns:u="urn:custom" '
                   'xmlns:o="https://osmand.net" xmlns:c="http://www.cluetrust.com/XML/GPXDATA/1/0">'
                   '<trk><extensions><t:hr>90</t:hr><g:DisplayColor>Red</g:DisplayColor>'
                   '<o:color>#123456</o:color><c:hr>120</c:hr>'
                   '<u:data u:key="1"><plain xmlns="">ns0:test</plain></u:data></extensions></trk></gpx>')
            result = serialize(ET.fromstring(raw))
            self.assertIn(b'<gpx ',result)
            self.assertIn(b'<trk>',result)
            self.assertIn(b'<gpxtpx:hr>',result)
            self.assertIn(b'<gpxx:DisplayColor>',result)
            self.assertIn(b'<osmand:color>',result)
            self.assertIn(b'<gpxdata:hr>',result)
            def fields(xml):
                return [(e.tag,e.attrib,e.text) for e in ET.fromstring(xml).iter()]
            self.assertEqual(fields(result),fields(raw))
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(check,['1/0','1/1','']*25))

    def test_preview_history_original_and_export(self):
        self.parts[0][1]['ele'] = 106
        preview = self.post(save=False).json()
        self.assertEqual(preview['before']['km'],preview['after']['km'])
        self.assertEqual(self.get('editor'),self.data | {'segments':self.data['original']})
        self.assertFalse(self.post().json()['geometry_changed'])
        self.assertEqual(self.post().status_code,409)
        self.assertEqual(self.get('elevation')['extrema']['high'],151)
        raw = self.client.get(self.base+'/edited').content
        self.assertIn(b'<gpx ',raw)
        self.assertIn(b'<trkpt ',raw)
        self.assertNotIn(b'ns0:',raw)
        node = ET.fromstring(raw).findall('.//{*}trkpt')[1]
        self.assertEqual(node.findtext('{*}ele'),'106')
        self.assertEqual(node.findtext('.//{*}sample'),'42')
        self.parts.pop(1)
        self.assertTrue(self.post(revision=1).json()['geometry_changed'])
        self.assertEqual(self.get('elevation')['extrema']['high'],106)
        self.assertEqual(len(self.get('editor')['history']),2)
        self.assertEqual(self.client.get(self.base+'/original').content,GPX)
        self.assertEqual(self.client.post('/api/import?name=dup.gpx',content=GPX,
                                         headers=HEADERS).json()['status'],'bereits vorhanden')
        self.assertTrue(self.post('undo',2).is_success)
        self.assertEqual(self.client.get(self.base+'/edited').content,raw)
        self.assertTrue(self.post('reset',3).is_success)
        self.assertEqual(self.get('editor')['history'],[])
        self.assertEqual(self.client.get(self.base+'/edited').status_code,404)
        self.assertEqual(self.get('editor')['segments'],self.data['original'])

    def test_delete_edited_track(self):
        from archive import core, settings
        self.parts[0][1]['ele'] = 106
        settings.save(dict(settings.read(),backup_auto_gpx='1'))
        self.assertTrue(self.post().is_success)
        self.assertEqual(self.client.delete(self.base+'?revision=0',headers=HEADERS).status_code,409)
        self.assertTrue(self.client.delete(self.base+'?revision=1',headers=HEADERS).is_success)
        self.assertEqual(self.client.get(self.base+'/editor').status_code,404)
        with core.db() as c:
            self.assertIsNone(c.execute('SELECT 1 FROM track_edits WHERE id=?',(self.key,)).fetchone())
            self.assertIsNone(c.execute('SELECT 1 FROM export_queue WHERE id=?',(self.key,)).fetchone())
        self.assertEqual(self.client.post('/api/import?name=test.gpx',content=GPX,headers=HEADERS).json()['status'],'zuvor gelöscht')
        self.assertEqual(self.client.post('/api/import?name=test.gpx&reimport=true',content=GPX,headers=HEADERS).json()['status'],'importiert')
        self.assertEqual(self.get('editor')['history'],[])
        self.assertEqual(self.get('editor')['segments'],self.data['original'])

    def test_new_start_and_filters(self):
        self.client.get('/api/overview')
        self.parts[0].insert(0,dict(lat=50,lon=7.999,ref=None,part=0,time=None,ele=None))
        self.assertTrue(self.post().is_success)
        t = self.client.get('/api/tracks').json()[0]
        self.assertIsNone(t['start'])
        self.assertLess(t['km'],1)
        self.assertEqual(t['height_check']['missing'],1)
        self.assertEqual(self.client.get('/api/overview').json()[self.key],self.get('geometry'))
        self.assertEqual(len(self.client.get('/api/tracks?lat=50&lon=7.999&radius=0.01').json()),1)
        self.assertTrue(self.post('reset',1).is_success)
        self.assertEqual(self.client.get('/api/tracks?lat=50&lon=7.999&radius=0.01').json(),[])

    def test_invalid_changes_are_atomic(self):
        for bad in [[],[[]],[[self.parts[0][0]]],[self.parts[0][::-1]],
                    [self.parts[0]*2],[self.parts[0]+self.parts[1]],
                    [[dict(p,ele=100001) for p in self.parts[0]]]]:
            self.parts = bad
            self.assertEqual(self.post().status_code,422)
        self.assertEqual(self.get('editor'),self.data)
        self.assertEqual(self.client.post(self.base+'/editor?save=true',json={}).status_code,403)

    def test_move_preserves_original_samples_and_extensions(self):
        self.parts[0][1].update(lat=50.02,lon=8.1)
        self.parts[0][0].update(lat=50.01,time=None)
        self.assertIn('2 Punkte verschoben',self.post(save=False).json()['summary'])
        self.assertTrue(self.post().json()['geometry_changed'])
        self.assertEqual(self.get('geometry')[0][1],[50.02,8.1])
        nodes = ET.fromstring(self.client.get(self.base+'/edited').content).findall('.//{*}trkpt')
        self.assertEqual(nodes[0].findtext('{*}time'),'2025-01-02T10:00:00Z')
        self.assertEqual(nodes[1].get('lon'),'8.1')
        self.assertEqual(nodes[1].findtext('.//{*}sample'),'42')
        self.assertEqual(self.client.get(self.base+'/original').content,GPX)
        self.assertTrue(self.post('undo',1).is_success)
        self.assertEqual(self.get('geometry')[0][1],[50,8.001])

    def test_estimated_time_and_reset(self):
        self.parts[-1].append(dict(ref=None,part=1,lat=52,lon=9.002,ele=None,
                                   time='2025-01-02T11:05:00Z',estimated=True))
        self.assertTrue(self.post().is_success)
        item = self.client.get('/api/tracks').json()[0]
        self.assertIn('geschätzt',item['time_note'])
        self.assertEqual(item['finish'],'2025-01-02T11:05:00Z')
        self.assertTrue(self.post('reset',1).is_success)
        self.assertIsNone(self.client.get('/api/tracks').json()[0]['time_note'])

    def test_invalid_move(self):
        self.parts[0][0]['lat'] = 91
        self.assertEqual(self.post().status_code,422)
        self.assertEqual(self.get('editor')['segments'],self.data['original'])
