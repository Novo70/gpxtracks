import errno
import hashlib
import json
from io import BytesIO
from pathlib import Path
import os
import sqlite3
import tempfile
import threading
import unittest

import osmium as osm
from contextlib import closing
from unittest.mock import patch

from fastapi.testclient import TestClient
from shapely.geometry import box
from archive import core, local_osm, locations, osm_import, osm_query, osm_places, regions, route, settings
from archive.main import app

HEADERS = {'X-GPX-Action':'1'}
GPX = b'<gpx><trk><trkseg><trkpt lat="50" lon="9"/><trkpt lat="50" lon="9.01"/></trkseg></trk></gpx>'


class RegionTest(unittest.TestCase):
    def setUp(self):
        self.scheduler = regions.run
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for ctx in (patch.dict(os.environ,GPX_DATA=tmp.name),patch.object(regions,'run'),
                    patch.object(local_osm,'run'),patch.object(locations,'run'),patch.object(route,'run')):
            ctx.start()
            self.addCleanup(ctx.stop)
        self.client = TestClient(app).__enter__()
        self.addCleanup(self.client.__exit__,None,None,None)
        self.addCleanup(regions.job.clear)
        core.ingest('Runde.gpx',GPX)
        self.key = self.client.get('/api/tracks').json()[0]['id']

    def install(self,key='hessen'):
        regions.root().mkdir(exist_ok=True)
        with closing(sqlite3.connect(regions.path(key))) as db,db:
            db.executescript(osm_import.SCHEMA)
            db.execute(f'PRAGMA application_id={osm_query.APPLICATION_ID}')
            db.execute("INSERT INTO metadata VALUES('outline',?)",(box(8.9,49.9,9.1,50.1).wkb,))
            osm_import.store_places(db,[('node/1','Testdorf','village',50,9)],[])
            osm_import.feature(db,'node',2,{'name':'Testmuseum','tourism':'museum'},(50,9.005))

    def mode(self,mode):
        return settings.save(settings.read()|dict(osm_mode=mode,reverse='https://test.invalid/reverse',
                         overpass=settings.MAIN,route_places='1'))

    def test_track_coverage_uses_route_samples_and_follows_local_index(self):
        def coverage():
            return {t['id']:t['locations'].get('osm_outside') for t in self.client.get('/api/tracks').json()}

        self.mode('local')
        self.assertIsNone(coverage()[self.key])
        self.assertTrue(local_osm.index_next())
        self.assertTrue(coverage()[self.key])  # No region installed.
        self.install()
        regions.invalidate()
        self.assertIsNone(coverage()[self.key])
        self.assertTrue(local_osm.index_next())
        self.assertIs(coverage()[self.key],False)

        self.mode('hybrid')
        detour = GPX.replace(b'<trkpt lat="50" lon="9.01"/>',
                             b'<trkpt lat="50" lon="9.12"/><trkpt lat="50" lon="9.01"/>')
        _,key = core.ingest('Abstecher.gpx',detour)
        self.assertTrue(local_osm.index_next())
        self.assertIs(coverage()[key],True)
        live = self.client.get('/api/locations/tracks').json()
        self.assertIs(live[key]['osm_outside'],True)
        self.assertIs(live[self.key]['osm_outside'],False)
        with core.db() as c:
            c.execute('UPDATE osm_track SET error=1 WHERE id=?',(key,))
        self.assertIsNone(coverage()[key])
        self.mode('online')
        self.assertIsNone(coverage()[self.key])

    def test_local_automatic_endpoints_filter_search_and_deduplication(self):
        self.install()
        self.install('germany')
        params = self.mode('local')
        self.assertTrue(local_osm.index_next())
        self.assertFalse(local_osm.index_next())
        self.assertEqual(route.config(params)[:2],(0,''))
        url = '/api/tracks/'+self.key
        data = self.client.get(url+'/route').json()
        self.assertEqual([p['name'] for p in data['pois']],['Testmuseum'])
        self.assertEqual([t['name'] for t in data['towns']],['Testdorf'])
        self.assertEqual(data['missing'],0)
        self.assertEqual(len(self.client.get('/api/tracks?q=museum').json()),1)
        self.assertEqual(self.client.post(url+'/refresh/places',headers=HEADERS).status_code,409)
        t = self.client.get('/api/tracks').json()[0]
        self.assertEqual(t['locations']['origin']['auto']['town'],'Testdorf')
        with core.db() as c:
            c.execute("""UPDATE tracks SET location_edits='{"origin":{"town":"Korrektur"}}'""")
        self.assertIn('Korrektur',self.client.get('/api/tracks').json()[0]['origin'])
        params['categories']['museum']['enabled']=False
        settings.save(params)
        self.assertEqual(self.client.get(url+'/route').json()['pois'],[])
        self.assertFalse(self.client.get('/api/tracks?q=Testmuseum').json())

    def test_hybrid_no_covered_requests_and_partial_route(self):
        self.install()
        self.mode('hybrid')
        params = settings.read()
        with patch('archive.places.request_json') as remote, patch('archive.route.download') as overpass:
            with core.db() as c:
                route.prepare(c,params)
                self.assertEqual(c.execute('SELECT cells FROM route_index').fetchone()[0],'[]')
                self.assertFalse(c.execute('SELECT 1 FROM route_sample').fetchone())
                route.process(c,params)
            locations.step()
            remote.assert_not_called()
            overpass.assert_not_called()
        for kind in ('pois','places'):
            self.assertEqual(self.client.post('/api/tracks/'+self.key+'/refresh/'+kind,headers=HEADERS).status_code,409)
        cells = local_osm.cells([[(50,9),(50,9.23)]],params)
        self.assertIn('500,92',cells)
        self.assertNotIn('500,90',cells)
        self.assertTrue(local_osm.allow_point(params)('50.000,9.230'))
        self.assertFalse(local_osm.allow_point(params)('50.000,9.000'))

    def test_endpoint_district_and_cached_results(self):
        self.install()
        with closing(sqlite3.connect(regions.path('hessen'))) as db,db:
            boundary = [('outer',[(49,8),(49,10),(51,10),(51,8),(49,8)])]
            osm_import.feature(db,'relation',1,dict(name='Stadt',boundary='administrative',admin_level='8'),
                              rings=boundary)
            osm_import.store_places(db,[('node/2','Nord','suburb',50,9.01),
                                        ('node/3','Stadt','town',50.009,9.01)],[])
        self.mode('local')
        settings.save(settings.read()|dict(osm_m='500'))
        with core.db() as c:
            c.execute('UPDATE osm_version SET signature=?',(json.dumps(local_osm.version()),))
            c.execute("INSERT INTO osm_track VALUES(?, '{}',0)",(self.key,))
        with patch.object(regions,'invalidate') as reset:
            local_osm.synchronize()
            reset.assert_not_called()
        self.assertTrue(local_osm.index_next())
        local_osm.synchronize()
        self.assertFalse(local_osm.index_next())
        result = self.client.get('/api/tracks?q=Stadt').json()[0]['locations']
        self.assertEqual(result['origin']['auto']['town'],'Testdorf')
        self.assertEqual(result['destination']['auto']['town'],'Stadt (Nord)')

    def test_endpoint_requires_nearby_district_in_same_unique_municipality(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.executescript(osm_import.SCHEMA)
            osm_import.store_places(db,[('node/1','Ost','quarter',50.001,9),
                                        ('node/2','Weiler','hamlet',50.001,9.1)],[])
            boundary = [('outer',[(50,8),(50,10),(51,10),(51,8),(50,8)])]
            for i,name in enumerate(['Stadt','Andere'],1):
                osm_import.feature(db,'relation',i,dict(name=name,boundary='administrative',admin_level='8'),
                                  rings=boundary)
                if i==1:
                    self.assertEqual(osm_places.endpoint_name(db,(50.001,9),500),'Stadt (Ost)')
                    self.assertEqual(osm_places.endpoint_name(db,(49.999,9),500),'Ost')
                    self.assertEqual(osm_places.endpoint_name(db,(50.001,9.1),500),'Weiler')
                    self.assertIsNone(osm_places.endpoint_name(db,(50.01,9),500))
            self.assertEqual(osm_places.endpoint_name(db,(50.001,9),500),'Ost')

    def test_radius_local_and_hybrid(self):
        self.install()
        self.install('germany')
        settings.save(settings.read()|dict(osm_mode='local',geocoder='https://test.invalid/search'))
        local = '/api/places/local'
        url = '/api/places?q=Test'
        with patch('archive.places.download',return_value=[]) as download:
            self.assertEqual(self.client.post(local,content='test').status_code,403)
            self.assertEqual(self.client.post(local,headers=HEADERS,content='x').status_code,422)
            hits = self.client.post(local,headers=HEADERS,content='TEST').json()
            self.assertEqual(hits,[dict(name='Testdorf',area='Hessen, Deutschland',lat=50,lon=9)])
            self.assertEqual(self.client.post(url,headers=HEADERS).json(),hits)
            self.assertEqual(self.client.post(url+'&online=true',headers=HEADERS).status_code,409)
            settings.save(settings.read()|dict(osm_mode='hybrid'))
            self.assertEqual(self.client.post(url,headers=HEADERS).json(),hits)
            self.assertEqual(self.client.post(local,headers=HEADERS,content='unbekannt').json(),[])
            download.assert_not_called()
            self.assertEqual(self.client.post(url+'&online=true',headers=HEADERS).json(),[])
            download.assert_called_once()

    def test_local_place_ranking_unicode_and_same_names(self):
        url = '/api/places/local'
        def search(q):
            return self.client.post(url,headers=HEADERS,content=q).json()
        self.assertEqual(search('Marburg'),[])
        self.install()
        with closing(sqlite3.connect(regions.path('hessen'))) as db,db:
            osm_import.store_places(db,[('node/2','Alt-Münden','town',50,9),
                                        ('node/3','Münden','village',50,9.1),
                                        ('node/4','Münden','town',50,9.2),
                                        ('node/5','Münden-West','suburb',50,9.3)],[])
        hits = search('MÜNDEN')
        self.assertEqual([h['name'] for h in hits],['Münden','Münden','Münden-West','Alt-Münden'])
        self.assertNotEqual(hits[0]['area'],hits[1]['area'])
        self.assertEqual(search('%%'),[])

    def test_missing_region_and_invalidation(self):
        self.mode('local')
        local_osm.index_next()
        url = '/api/tracks/'+self.key+'/route'
        self.assertGreater(self.client.get(url).json()['missing'],0)
        self.install()
        local_osm.synchronize()
        self.assertTrue(local_osm.index_next())
        self.assertEqual(self.client.get(url).json()['missing'],0)
        settings.save(settings.read()|dict(osm_m='250'))
        self.assertTrue(local_osm.index_next())
        self.assertEqual(self.client.post('/api/osm/hessen/remove',headers=HEADERS).status_code,200)
        self.assertFalse(regions.path('hessen').exists())
        self.assertTrue(local_osm.index_next())
        self.assertGreater(self.client.get(url).json()['missing'],0)

    def test_import_guard_and_settings(self):
        url = '/api/osm/hessen/update'
        self.assertEqual(self.client.post(url).status_code,403)
        self.assertEqual(self.client.post('/api/osm/other/update',headers=HEADERS).status_code,404)
        self.assertEqual(self.client.post(url,headers=HEADERS).status_code,200)
        self.assertEqual(self.client.post(url,headers=HEADERS).status_code,409)
        self.assertEqual(self.client.post('/api/osm/hessen/remove',headers=HEADERS).status_code,409)
        for change in (dict(osm_days='1'),dict(osm_m='5001'),dict(osm_mode='other')):
            with self.assertRaises(ValueError):
                settings.save(settings.read()|change)

    def test_publish_reads_real_import_progress_and_replaces_region(self):
        # Only the network is simulated. Run the same child process as the NAS.
        self.install('thueringen')
        self.mode('local')
        self.assertTrue(local_osm.index_next())
        source = regions.root()/'fixture.osm.pbf'
        with osm.SimpleWriter(str(source)) as writer:
            writer.add_node(osm.osm.mutable.Node(
                id=42,location=(9.0,50.0),tags={'name':'Neudorf','place':'village'}))
        data = source.read_bytes()
        digest = hashlib.md5(data,usedforsecurity=False).hexdigest().encode()
        outline = b'{"type":"Polygon","coordinates":[[[8,49],[10,49],[10,51],[8,51],[8,49]]]}'

        def response(body):
            stream = BytesIO(body)
            stream.url = 'https://download.geofabrik.de/thueringen-261213.osm.pbf'
            stream.headers = {'Content-Length':str(len(body))}
            stream.status = 200
            return stream

        with patch.object(regions,'urlopen',side_effect=list(map(response,[outline,data,digest]))), \
                patch.object(regions,'progress',wraps=regions.progress) as progress:
            regions.publish('thueringen',threading.Event())
        phases = [call.args[0][:3] for call in progress.call_args_list if '/5' in call.args[0]]
        self.assertEqual(phases,['1/5','2/5','3/5','4/5','5/5'])
        self.assertTrue(local_osm.index_next())
        route_data = self.client.get('/api/tracks/'+self.key+'/route').json()
        self.assertEqual([t['name'] for t in route_data['towns']],['Neudorf'])
        self.assertFalse(list(regions.root().glob('.build-*')))

    def test_failed_import_preserves_region(self):
        self.install()
        old = regions.path('hessen').read_bytes()
        with patch.object(regions,'download',side_effect=ValueError('Prüfsumme')):
            with self.assertRaises(ValueError):
                regions.publish('hessen',threading.Event())
        self.assertEqual(regions.path('hessen').read_bytes(),old)
        self.assertFalse(list(regions.root().glob('.build-*')))

    def test_schedule_only_due_installed_regions(self):
        self.install()
        self.install('bayern')
        os.utime(regions.path('bayern'),(1,1))
        settings.save(settings.read()|dict(osm_days='7'))
        stop = threading.Event()
        timer = threading.Timer(2,stop.set)
        timer.start()
        self.addCleanup(timer.cancel)
        regions.wake.set()
        with patch.object(regions,'publish',side_effect=lambda key,event:event.set()) as publish:
            # Exercise the actual scheduler even though startup uses a stub.
            self.scheduler(stop)
            publish.assert_called_once_with('bayern',stop)

    def test_switch_to_local_stops_online_queue(self):
        self.mode('online')
        url = '/api/tracks/'+self.key+'/refresh/'
        for kind in ('pois','places'):
            self.assertEqual(self.client.post(url+kind,headers=HEADERS).status_code,200)
        self.mode('local')
        with core.db() as c:
            self.assertFalse(c.execute('SELECT 1 FROM track_refresh').fetchone())
        with patch('archive.places.request_json') as remote:
            locations.step()
            remote.assert_not_called()


class TransferTest(unittest.TestCase):
    url = 'https://download.geofabrik.de/europe/germany/thueringen/thueringen-261213.osm.pbf'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.stop = threading.Event()
        self.wait = self.enterContext(patch.object(self.stop,'wait',return_value=False))
        self.log = self.enterContext(patch.object(regions.events,'record'))
        self.open = self.enterContext(patch.object(regions,'urlopen'))
        self.geo = self.response(b'{"type":"Polygon","coordinates":[[[9,50],[10,50],[10,51],[9,50]]]}')
        self.md5 = hashlib.md5(b'abcdef',usedforsecurity=False).hexdigest().encode()
        self.addCleanup(regions.job.clear)

    def response(self,body,length=None,status=200,content_range=None):
        stream = BytesIO(body)
        stream.url = self.url
        stream.status = status
        stream.headers = {'Content-Length':str(len(body) if length is None else length),'ETag':'"test"'}
        if content_range:
            stream.headers['Content-Range'] = content_range
        return stream

    def transfer(self,*responses):
        self.open.side_effect = [self.geo,*responses]
        file,_ = regions.download('thueringen',self.folder,self.stop)
        return file.read_bytes()

    def test_short_body_resumes_same_version(self):
        data = self.transfer(self.response(b'abc',6),self.response(b'def',3,206,'bytes 3-5/6'),
                             self.response(self.md5+b'  file.osm.pbf'))
        self.assertEqual(data,b'abcdef')
        request = self.open.call_args_list[2].args[0]
        self.assertEqual(request.full_url,self.url)
        self.assertEqual(request.get_header('Range'),'bytes=3-')
        self.assertEqual(request.get_header('If-range'),'"test"')
        self.assertEqual(self.open.call_args.args[0],self.url+'.md5')
        self.assertIn('3 von 6 Byte',self.log.call_args.args[1])

    def test_ignored_range_replaces_partial_download(self):
        self.assertEqual(self.transfer(self.response(b'xx',6),self.response(b'abcdef'),
                                       self.response(self.md5)),b'abcdef')

    def test_wrong_range_is_discarded(self):
        data = self.transfer(self.response(b'abc',6),self.response(b'xxx',3,206,'bytes 2-4/6'),
                             self.response(b'abcdef'),self.response(self.md5))
        self.assertEqual(data,b'abcdef')
        self.assertFalse(self.open.call_args_list[3].args[0].has_header('Range'))

    def test_md5_retry_does_not_reload_data(self):
        data = self.transfer(self.response(b'abcdef'),TimeoutError(),self.response(b'error'),
                             self.response(self.md5.upper()))
        self.assertEqual(data,b'abcdef')
        self.assertEqual([call.args[0] for call in self.open.call_args_list[2:]],[self.url+'.md5']*3)

    def test_checksum_failure_restarts_once(self):
        data = self.transfer(self.response(b'broken'),self.response(self.md5),
                             self.response(b'abcdef'),self.response(self.md5))
        self.assertEqual(data,b'abcdef')
        self.assertIn('Neudownload',self.log.call_args.args[1])

    def test_persistent_mismatch_aborts(self):
        with self.assertRaisesRegex(ValueError,'MD5.*Import abgebrochen'):
            self.transfer(self.response(b'broken'),self.response(self.md5),
                          self.response(b'broken'),self.response(self.md5))
        self.assertEqual(self.open.call_count,5)

    def test_timeout_limit_and_nonretryable_error(self):
        with self.assertRaisesRegex(ValueError,'PBF-Download.*Zeitüberschreitung'):
            self.transfer(TimeoutError(),TimeoutError(),TimeoutError())
        self.assertEqual(self.wait.call_count,2)
        self.assertIn('Speicherplatz',regions.describe(OSError(errno.ENOSPC,'full')))

    def test_cancel_during_retry(self):
        self.wait.return_value=True
        with self.assertRaises(InterruptedError):
            self.transfer(TimeoutError())
        self.assertEqual(self.open.call_count,2)
