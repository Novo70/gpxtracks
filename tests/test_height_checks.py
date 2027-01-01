import os
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from archive import core, height_checks
from archive.main import app

H = {'X-GPX-Action':'1'}


def gpx(heights):
    points = ''.join(f'<trkpt lat="0" lon="{i/10000}"><ele>{z}</ele></trkpt>'
                     for i,z in enumerate(heights))
    return f'<gpx><trk><trkseg>{points}</trkseg></trk></gpx>'.encode()


class HeightCheckTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ,GPX_DATA=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        core.init()

    def test_existing_tracks_and_resume(self):
        for i,series in enumerate(([1,2,3],['',''],[1,'',2],[60]*4+[30,30]+[60]*4)):
            core.ingest(f'{i}.gpx',gpx(series))
        height_checks.init()
        stop = threading.Event()
        stop.set()
        height_checks.backfill(stop)
        with core.db() as c:
            self.assertFalse(height_checks.snapshot(c))
        stop.clear()
        height_checks.backfill(stop)
        with core.db() as c:
            values = list(height_checks.snapshot(c).values())
        self.assertEqual(len(values),4)
        self.assertEqual(sum(r['empty'] for r in values),1)
        self.assertEqual(sum(r['missing'] for r in values),3)
        self.assertEqual(sum(r['warnings'] for r in values),1)
        with patch.object(height_checks,'analyze') as analyze:
            height_checks.init()
            height_checks.backfill(stop)
            analyze.assert_not_called()

    def test_import_review_restart_and_reset(self):
        raw = gpx([200,350,200])
        with TestClient(app) as client:
            self.assertEqual(client.post('/api/import?name=test.gpx',content=raw,headers=H).status_code,200)
            key = client.get('/api/tracks').json()[0]['id']
            url = '/api/tracks/'+key+'/height-review'
            for _ in range(100):
                checks = client.get('/api/height-checks').json()
                if key in checks:
                    break
                time.sleep(.02)
            self.assertEqual(checks[key]['spikes'],1)
            self.assertEqual(client.post(url,json=True).status_code,403)
            self.assertEqual(client.post(url,json=1,headers=H).status_code,422)
            self.assertEqual(client.post(url,json=True,headers=H).status_code,200)
            self.assertEqual(client.get('/api/tracks/'+key+'/original').content,raw)
        with TestClient(app) as client:
            with patch.object(height_checks,'analyze') as analyze:
                track = client.get('/api/tracks?q=test').json()[0]
                self.assertTrue(track['height_check']['reviewed'])
                self.assertEqual(track['revision'],0)
                self.assertEqual(client.post(url,json=False,headers=H).status_code,200)
                check = client.get('/api/height-checks').json()[key]
                self.assertEqual(check,checks[key])
                analyze.assert_not_called()

    def test_no_review_for_unaffected_track(self):
        core.ingest('ok.gpx',gpx([4,5,6]))
        height_checks.init()
        height_checks.backfill(threading.Event())
        with TestClient(app) as client:
            key = client.get('/api/tracks').json()[0]['id']
            for track_id,status in [(key,409),('unknown',404)]:
                result = client.post('/api/tracks/'+track_id+'/height-review',json=True,headers=H)
                self.assertEqual(result.status_code,status)

    def test_quality_review_endpoint(self):
        raw = gpx([200,350,200]).replace(b'0.0001', b'0.01')
        _, key = core.ingest('jump.gpx',raw)
        height_checks.backfill(threading.Event())
        with TestClient(app) as client:
            url = '/api/tracks/'+key+'/quality-review'
            data = dict(kind='outlier',revision=0,reviewed=True)
            self.assertEqual(client.post(url,json=data).status_code,403)
            self.assertEqual(client.post(url,json=dict(data,kind='other'),headers=H).status_code,422)
            self.assertEqual(client.post(url,json=data,headers=H).status_code,200)
            check = client.get('/api/height-checks').json()[key]
            self.assertTrue(check['quality']['outlier']['reviewed'])
            self.assertFalse(check['reviewed'])
