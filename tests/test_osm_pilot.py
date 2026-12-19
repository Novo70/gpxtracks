import argparse
import sqlite3
import importlib.util
from pathlib import Path
import tempfile
import unittest
from contextlib import closing


if importlib.util.find_spec('osmium'):
    from archive import osm_import, osm_query, osm_places, osm_cli, route


@unittest.skipUnless(importlib.util.find_spec('osmium'), 'optional osmium dependency')
class PilotTest(unittest.TestCase):
    def test_import_lookup_and_failed_rebuild(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            data = folder/'test.osm'
            db = folder/'osm.sqlite'
            data.write_text("""<osm version="0.6">
            <node id="1" lat="50" lon="9"/>
            <node id="2" lat="50" lon="9.1"/>
            <node id="3" lat="50.1" lon="9.1"/>
            <node id="4" lat="50.1" lon="9"/>
            <node id="5" lat="50.05" lon="9.05">
              <tag k="name" v="Kirche"/><tag k="building" v="church"/>
            </node>
            <node id="6" lat="50.05" lon="9.02">
              <tag k="name" v="Gipfel"/><tag k="natural" v="peak"/>
            </node>
            <way id="7">
              <nd ref="1"/><nd ref="2"/><nd ref="3"/><nd ref="4"/><nd ref="1"/>
              <tag k="name" v="Park"/><tag k="tourism" v="attraction"/>
              <tag k="wikidata" v="Q123"/>
            </way>
            <relation id="8">
              <member type="way" ref="7" role="outer"/>
              <tag k="boundary" v="administrative"/><tag k="admin_level" v="8"/>
              <tag k="name" v="Gemeinde"/>
            </relation></osm>""")
            osm_import.build(db,data)
            original = db.read_bytes()
            data.write_text('<osm version="0.6"/>')
            with self.assertRaises(ValueError):
                osm_import.build(db,data)
            self.assertEqual(original,db.read_bytes())
            # The peak is in the gap between segments; the church is disabled by default.
            parts = [[(50.05,9.01)],[(50.05,9.05)]]
            with closing(osm_query.readonly(db)) as conn:
                candidates,towns,missing = osm_query.lookup(conn,parts)
            self.assertEqual(missing,0)
            self.assertEqual([t['name'] for t in towns],['Gemeinde'])
            self.assertEqual(len(candidates),3)
            hits = osm_query.visible(parts,candidates)
            self.assertEqual([h['osm'] for h in hits],['way/7'])
            self.assertEqual(hits[0]['info']['wikidata'],'Q123')

    def test_refuse_foreign_database(self):
        with tempfile.TemporaryDirectory() as work:
            target = Path(work)/'existing.sqlite'
            target.touch()
            with self.assertRaises(ValueError):
                osm_import.build(target)

    def test_settlement_distance_and_gaps(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            data = folder/'places.osm'
            data.write_text("""<osm version="0.6">
            <node id="1" lat="50" lon="9"/>
            <node id="2" lat="50" lon="9.02"/>
            <node id="3" lat="50.02" lon="9.02"/>
            <node id="4" lat="50.02" lon="9"/>
            <node id="5" lat="50.01" lon="9.01">
              <tag k="name" v="Dorf"/><tag k="place" v="village"/>
            </node>
            <node id="6" lat="50.01" lon="9.05">
              <tag k="name" v="Weiler"/><tag k="place" v="hamlet"/>
            </node>
            <way id="7">
              <nd ref="1"/><nd ref="2"/><nd ref="3"/><nd ref="4"/><nd ref="1"/>
              <tag k="landuse" v="residential"/>
            </way>
            </osm>""")
            db = folder/'osm.sqlite'
            osm_import.build(db,data)
            with closing(osm_query.readonly(db)) as conn:
                # The northern edge is 334 m away, the village node over 1 km.
                parts = [[(50.023,8.99),(50.023,9.03)]]
                hits = osm_places.nearby_places(conn,parts,500)
                self.assertEqual([(h['name'],h['basis']) for h in hits],[('Dorf','residential')])
                self.assertAlmostEqual(hits[0]['meters'],334,delta=1)
                self.assertFalse(osm_places.nearby_places(conn,parts,300))
                parts = [[(50.01,8.99),(50.01,9.06)]]
                hits = osm_places.nearby_places(conn,parts,0)
                self.assertEqual([h['basis'] for h in hits],['residential','node'])
                self.assertFalse(osm_places.nearby_places(conn,[[p] for p in parts[0]],500))
                self.assertFalse(osm_query.lookup(conn,parts)[0])

    def test_named_area_and_multiple_places(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.executescript(osm_import.SCHEMA)
            points = [('node/1','A','town',50.01,9.01),('node/2','B','quarter',50.02,9.02)]
            rings = [('outer',[(50,9),(50.03,9),(50.03,9.03),(50,9.03),(50,9)])]
            areas = [('way/3',{'landuse':'residential'},rings),
                     ('way/4',{'name':'A','place':'town'},rings)]
            osm_import.store_places(db,points,areas)
            hits = osm_places.nearby_places(db,[[(50.01,9.01)]],2000)
            self.assertEqual(sorted((h['name'],h['basis']) for h in hits),[('A','place'),('B','node')])
            self.assertFalse(osm_import.place_area({'boundary':'administrative','place':'town','name':'A'}))

    def test_old_schema_and_radius(self):
        with closing(sqlite3.connect(':memory:')) as db:
            with self.assertRaisesRegex(ValueError,'build'):
                osm_places.nearby_places(db,[[(50,9)]],500)
            db.executescript(osm_import.SCHEMA)
            osm_import.store_places(db,[('node/1','A','village',50.12,9)],[])
            self.assertTrue(osm_places.nearby_places(db,[[(50.099,9)]],2500))
        with self.assertRaises(argparse.ArgumentTypeError):
            osm_cli.place_meters('-1')

    def test_group_round_trip_keep_village_and_raw_hits(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.executescript(osm_import.SCHEMA)
            boundary = [('outer',[(49,8),(49,10),(51,10),(51,8),(49,8)])]
            osm_import.feature(db,'relation',1,dict(name='Stadt',boundary='administrative',admin_level='8'),
                          rings=boundary)
            points = [('node/1','Stadt','town',50.002,9),
                      ('node/2','Nord','suburb',50,9),
                      ('node/3','Süd','quarter',49.999,9),
                      ('node/4','Dorf','village',50,9.003)]
            osm_import.store_places(db,points,[])
            parts = [[(50,9),(50,9.03),(50,9)]]
            raw,profile = osm_places.place_results(db,parts,750)
            self.assertEqual(len(raw),4)
            self.assertEqual([v['name'] for v in profile],['Stadt','Dorf','Dorf','Stadt'])
            self.assertEqual(profile[0]['km'],0)
            self.assertEqual(profile[-1]['km'],round(list(route.samples(parts,100))[-1][1],3))
            for v in (profile[0],profile[-1]):
                self.assertEqual(v['meters'],0)
                self.assertCountEqual(v['members'],['node/1','node/2','node/3'])

    def test_no_group_across_boundary_distance_or_segment(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.executescript(osm_import.SCHEMA)
            boundary = [('outer',[(50,8),(50,10),(51,10),(51,8),(50,8)])]
            osm_import.feature(db,'relation',1,dict(name='Stadt',boundary='administrative',admin_level='8'),
                          rings=boundary)
            points = [('node/1','Stadt','town',50.001,9),
                      ('node/2','Außen','suburb',49.999,9),
                      ('node/3','Ost','quarter',50.001,9.01)]
            osm_import.store_places(db,points,[])
            _,profile = osm_places.place_results(db,[[(50.001,9),(50.001,9.01)]],300)
            self.assertCountEqual([v['name'] for v in profile],['Stadt','Außen','Ost'])
            _,profile = osm_places.place_results(db,[[(50.001,9)],[(50.001,9.01)]],0)
            self.assertEqual([v['name'] for v in profile],['Stadt','Ost'])

    def test_exit_margin_and_direct_visit_precedence(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.executescript(osm_import.SCHEMA)
            osm_import.store_places(db,[('node/1','Dorf','village',50,9)],[])
            parts = [[(50,9),(50,9.0005),(50,9),(50,9.02),(50,9.005),(50,9.02)]]
            _,profile = osm_places.place_results(db,parts,750)
            self.assertEqual([v['km'] for v in profile],[0])
            self.assertEqual(osm_places.DEFAULT_PLACE_METERS,750)
