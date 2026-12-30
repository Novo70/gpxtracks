import os
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from archive import core, geometry, migrations, restore, settings, gpx_xml
from archive.routers.tracks import tracks

RAW = b'<gpx><trk><desc>Uferweg</desc><trkseg><trkpt lat="51" lon="9"/><trkpt lat="51" lon="9.01"/></trkseg></trk></gpx>'


class ArchitectureTest(unittest.TestCase):
    def setUp(self):
        self.tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, GPX_DATA=self.tmp))
        core.init()
        settings.init()
        _, self.key = core.ingest('weg.gpx', RAW)

    def test_atomic_upgrade(self):
        def fail(c):
            c.execute('ALTER TABLE tracks ADD COLUMN aborted TEXT')
            raise ValueError('cancel')

        with core.db() as c:
            previous = migrations.check_version(c)
            with patch.object(migrations, 'STEPS', migrations.STEPS + (fail,)):
                with self.assertRaises(ValueError):
                    migrations.apply(c)
            self.assertEqual(migrations.check_version(c),previous)
            self.assertNotIn('aborted', [r[1] for r in c.execute('PRAGMA table_info(tracks)')])

    def test_future_version_blocked(self):
        path = Path(self.tmp)/'future.sqlite'
        with core.db() as live, closing(sqlite3.connect(path)) as src:
            live.backup(src)
            src.execute('PRAGMA user_version=9999')
        with self.assertRaises(ValueError):
            restore.compatible(path)
        with core.db() as c:
            self.assertEqual(migrations.check_version(c),len(migrations.STEPS))
            c.execute('PRAGMA user_version=9999')
        with self.assertRaises(ValueError):
            core.init()

    def test_geometry_without_xml_and_xml_only_once(self):
        with core.db() as c:
            c.execute('UPDATE tracks SET gap_m=NULL')
        with patch.object(gpx_xml,'parse',wraps=gpx_xml.parse) as parse:
            self.assertEqual(core.backfill(threading.Event()),1)
            parse.assert_not_called()
            with core.db() as c:
                c.execute('UPDATE tracks SET description=NULL,gpx_extra=NULL')
            self.assertEqual(core.backfill(threading.Event()),1)
            parse.assert_called_once_with(RAW)
        self.assertEqual(core.backfill(threading.Event()),0)
        self.assertEqual(tracks(q='uferweg')[0]['id'],self.key)

    def test_geo_filter_and_fallback_while_pending(self):
        core.ingest('fern.gpx',RAW.replace(b'lat="51"',b'lat="31"'))
        with patch.object(core,'distance_km', wraps=core.distance_km) as distance:
            hits = tracks(lat=51,lon=9,radius=1)
            self.assertEqual([t['id'] for t in hits],[self.key])
            self.assertEqual(distance.call_count,1)
        with core.db() as c:
            c.execute('UPDATE tracks SET radius_km=NULL')
        self.assertEqual(tracks(lat=51,lon=9,radius=1),hits)

    def test_date_line_pole_and_hemisphere(self):
        with core.db() as c:
            for segment, query in [
                ([(0,179.9),(0,-179.9)], (0,180)),
                ([(89.9,0),(89.9,180)], (90,0)),
                ([(0,-85),(0,85)], (0,0)),
            ]:
                where = geometry.restrict(c,query,0.1)
                c.execute('UPDATE tracks SET center_lat=?,center_lon=?,radius_km=?',geometry.bounds([segment]))
                self.assertEqual(c.execute('SELECT count(*) FROM tracks'+where).fetchone()[0],1)

    def test_map_capabilities_are_server_owned(self):
        options = settings.public()
        presets = options['basemap_presets']
        self.assertEqual([p['source']['id'] for p in presets if p['terrain']],['osm','topo','sat'])
        self.assertEqual([p['source']['id'] for p in presets if p['key_param']],['sat'])
        with core.db() as c:
            self.assertIsNone(c.execute("SELECT 1 FROM parameter WHERE name='basemap_presets'").fetchone())

    def test_restore_does_not_trust_stale_bounds(self):
        from archive import backup
        path = Path(self.tmp)/'snapshot.sqlite'
        backup.snapshot(path)
        with closing(sqlite3.connect(path)) as c, c:
            c.execute('UPDATE tracks SET center_lat=0,center_lon=0,radius_km=0')
        self.assertTrue(restore.compatible(path))
        restore.replace(path)
        self.assertEqual(tracks(lat=51,lon=9,radius=1)[0]['id'],self.key)
        self.assertEqual(core.backfill(threading.Event()),1)
        self.assertEqual(tracks(lat=51,lon=9,radius=1)[0]['id'],self.key)

    def test_v2_upgrade_preserves_spatial_cache(self):
        with core.db() as c:
            c.execute('DROP TABLE extraction_errors')
            c.execute('DROP TABLE provider_error')
            c.execute('PRAGMA user_version=2')
            c.execute("UPDATE parameter SET name='center_lat_version' WHERE name='spatial_bounds_version'")
            c.execute("INSERT INTO parameter VALUES ('poi_m','50')")
            c.execute('UPDATE tracks SET radius_km=123')
        core.init()
        core.init()
        with core.db() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM provider_error').fetchone()[0],0)
            params = dict(c.execute('SELECT name,wert FROM parameter'))
            self.assertNotIn('center_lat_version',params)
            self.assertNotIn('poi_m',params)
            self.assertEqual(params['spatial_bounds_version'],'1')
            self.assertEqual(c.execute('SELECT radius_km FROM tracks').fetchone()[0],123)
        self.assertEqual(core.backfill(threading.Event()),0)

    def test_invalid_maps_strict_preview_and_safe_startup(self):
        from archive import backup
        for name,value in [('tiles','http://invalid.example/private'), ('basemaps','{private')]:
            with self.subTest(name=name):
                with core.db() as c:
                    c.execute("DELETE FROM parameter WHERE name='basemaps'")
                    c.execute("INSERT INTO parameter VALUES (?,?)",(name,value))
                    c.execute("UPDATE parameter SET wert='1' WHERE name='tiles_enabled'")
                path = Path(self.tmp)/(name+'.sqlite')
                backup.snapshot(path)
                with self.assertRaises(ValueError):
                    restore.compatible(path)
                settings.init()
                settings.init()
                self.assertEqual(settings.read()['tiles_enabled'],'0')
                self.assertEqual(settings.read()['basemaps'],'[]')
                self.assertNotIn(value,str(settings.public()))
                with core.db() as c:
                    self.assertEqual(c.execute('SELECT wert FROM parameter WHERE name=?',
                                               ('invalid_'+name,)).fetchone()[0],value)
                    rows = c.execute("SELECT message FROM events WHERE area='System'").fetchall()
                    self.assertEqual(len(rows),1)
                    self.assertNotIn(value,rows[0][0])
                    c.execute('DELETE FROM events')

    def test_registry_rejects_duplicate_names_and_fields(self):
        from dataclasses import replace
        from archive.extractors import REGISTRY, validate
        first = REGISTRY[0]
        for other in (replace(first, name='new'),replace(first,fields=('new',))):
            with self.assertRaises(ValueError):
                validate((first,other))

    def test_failed_xml_does_not_block_geometry_or_repeat(self):
        with core.db() as c:
            c.execute("UPDATE tracks SET original=X'31', description=NULL,gpx_extra=NULL,radius_km=NULL")
        errors = []
        core.backfill(threading.Event(),errors.append)
        core.init()
        with patch.object(gpx_xml,'parse') as parse:
            core.backfill(threading.Event(),errors.append)
            parse.assert_not_called()
        self.assertEqual(errors,[self.key])
        with core.db() as c:
            self.assertGreater(c.execute('SELECT radius_km FROM tracks').fetchone()[0],0)
            self.assertEqual(dict(c.execute('SELECT extractor,reason FROM extraction_errors')),
                             {'description':'XML','gpx_extra':'XML'})
            c.execute('UPDATE tracks SET original=?',(RAW,))
        self.assertEqual(core.backfill(threading.Event(),retry=True),1)
        with core.db() as c:
            self.assertFalse(c.execute('SELECT * FROM extraction_errors').fetchall())
            self.assertEqual(c.execute('SELECT description FROM tracks').fetchone()[0],'Uferweg')

    def test_independent_extractors_and_version_change(self):
        from archive.extractors import REGISTRY, Extractor
        with core.db() as c:
            c.execute('UPDATE tracks SET description=NULL,gpx_extra=NULL')
        def read(step,data):
            if step.name=='description':
                raise ValueError('bad field')
            return original(step,data)
        original = Extractor.extract
        with patch.object(Extractor,'extract',read):
            core.backfill(threading.Event())
        with core.db() as c:
            self.assertEqual(tuple(c.execute('SELECT description,gpx_extra FROM tracks').fetchone()),(None,''))
            self.assertEqual(c.execute('SELECT extractor FROM extraction_errors').fetchone()[0],REGISTRY[0].name)
            c.execute("UPDATE parameter SET wert='0' WHERE name='description_version'")
        core.init()
        self.assertEqual(core.backfill(threading.Event()),1)
        with core.db() as c:
            self.assertFalse(c.execute('SELECT * FROM extraction_errors').fetchall())

    def test_transient_failure_not_persisted(self):
        with core.db() as c:
            c.execute('UPDATE tracks SET description=NULL')
        with patch.object(gpx_xml,'parse',side_effect=OSError()), self.assertRaises(OSError):
            core.backfill(threading.Event())
        self.assertEqual(core.backfill(threading.Event()),1)

    def test_delete_removes_error(self):
        with core.db() as c:
            c.execute("UPDATE tracks SET original=X'31',description=NULL")
        core.backfill(threading.Event())
        core.delete_track(self.key,0)
        with core.db() as c:
            self.assertFalse(c.execute('SELECT * FROM extraction_errors').fetchall())

    def test_historical_mirrors_are_independent_of_current_providers(self):
        primary = 'https://overpass-api.de/api/interpreter'
        mirror = 'https://overpass.private.coffee/api/interpreter'
        with core.db() as c:
            c.execute('DROP TABLE extraction_errors')
            c.execute('PRAGMA user_version=2')
            c.executemany("INSERT INTO poi_area(provider,cell,data) VALUES (?,?,'[]')",
                          [(mirror,'old'),('https://new.test/api','new')])
        with patch.object(settings,'MAIN','https://other.test/api'), patch.object(settings,'BACKUP','https://new.test/api'):
            core.init()
        with core.db() as c:
            self.assertEqual(dict(c.execute('SELECT cell,provider FROM poi_area')),
                             {'old':primary,'new':'https://new.test/api'})

    def test_quarantined_maps_only_removed_on_successful_repair(self):
        import json
        from archive import basemaps
        with core.db() as c:
            c.executemany("INSERT OR REPLACE INTO parameter(name,wert) VALUES (?,?)",
                          [('basemaps','{secret-marker-73'),('tiles','secret-marker-73'),('attribution','secret-marker-73'),
                           ('invalid_other','keep')])
        settings.init()
        options = settings.public()
        self.assertTrue(options['invalid_maps'])
        self.assertNotIn('secret-marker-73',str(options))
        options = settings.save(dict(options,radius='25',basemaps='[ ]'))
        self.assertTrue(options['invalid_maps'])
        with self.assertRaises(ValueError):
            settings.save(dict(options,basemaps='[{}]'))
        valid = json.dumps([basemaps.LEGACY_PRESETS[0]])
        with patch('archive.providers.replace_key',side_effect=OSError()), self.assertRaises(OSError):
            settings.save(dict(options,basemaps=valid,remove_key=True))
        with core.db() as c:
            state = dict(c.execute('SELECT name,wert FROM parameter'))
            self.assertTrue(set(basemaps.QUARANTINED).issubset(state))
            self.assertEqual(state['basemaps'],'[ ]')
        self.assertFalse(settings.save(dict(options,basemaps=valid))['invalid_maps'])
        with core.db() as c:
            state = dict(c.execute('SELECT name,wert FROM parameter'))
            self.assertFalse(set(basemaps.QUARANTINED).intersection(state))
            self.assertEqual(state['invalid_other'],'keep')

    def test_explicit_discard_without_replacement(self):
        with core.db() as c:
            c.execute("INSERT INTO parameter VALUES ('invalid_tiles','private')")
        with self.assertRaises(ValueError):
            settings.save(dict(settings.read(),discard_invalid_maps='false'))
        self.assertTrue(settings.public()['invalid_maps'])
        result = settings.save(dict(settings.read(),discard_invalid_maps=True))
        self.assertFalse(result['invalid_maps'])
        self.assertEqual(result['basemaps'],'[]')
