import json
import os
import tempfile
import threading
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from archive import core, settings, track_editor, height_checks


def sample():
    points = [f'<trkpt lat="50" lon="{8+i/100}"><ele>{100+i}</ele>'
              f'<time>2026-01-01T10:0{i}:00Z</time><extensions><x>{i}</x></extensions></trkpt>'
              for i in range(6)]
    segments = ''.join(points[:2]) + '</trkseg><trkseg>' + ''.join(points[2:])
    return f'<gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><name>Test</name><trkseg>{segments}</trkseg></trk></gpx>'.encode()


class SplitTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, GPX_DATA=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        core.init()
        settings.init()
        _, self.key = core.ingest('weg.gpx', sample())
        self.body = dict(action='split',revision=0,segment=1,point=1,
                         first=dict(name='Weg',activity='0'),second=dict(name='Fahrt',activity='7'))

    def test_preview_and_split(self):
        with core.db() as c:
            c.execute("UPDATE tracks SET meta=?,location_edits=?",
                      (json.dumps({'Notizen':'Test'}),json.dumps({'destination':{'town':'Ziel'}})))
            c.execute("""INSERT INTO waypoints(id,name,description,latitude,longitude,category_id)
                         VALUES ('a','Start','',50,8,'0'),('b','Ende','',50,8.05,'0')""")
            for uid in ('a','b'):
                c.execute('INSERT INTO track_waypoints(track_id,waypoint_id,note) VALUES(?,?,?)',
                          (self.key,uid,'Notiz '+uid))
        preview = track_editor.apply(self.key,self.body,False)
        self.assertEqual((preview['first']['count'],preview['second']['count']),(4,3))
        self.assertEqual(preview['first']['finish'],preview['second']['start'])
        with core.db() as c:
            total = c.execute('SELECT km FROM tracks').fetchone()[0]
        self.assertAlmostEqual(total,preview['first']['km']+preview['second']['km'])
        new = track_editor.apply(self.key,self.body,True)['second_id']
        height_checks.backfill(threading.Event())
        with core.db() as c:
            first, second = [c.execute('SELECT * FROM tracks WHERE id=?',(key,)).fetchone()
                             for key in (self.key,new)]
            self.assertEqual(set(height_checks.snapshot(c)),{self.key,new})
            self.assertEqual(first['original'],sample())
            self.assertEqual(second['title'],'Fahrt')
            self.assertIn(b'<name>Fahrt</name>',second['original'])
            self.assertIn(b'<x>3</x>',second['original'])
            self.assertNotIn(b'<x>2</x>',second['original'])
            self.assertEqual(json.loads(first['segments'])[-1][-1],json.loads(second['segments'])[0][0])
            self.assertEqual(json.loads(first['meta']),{'Trackname':'Weg','Aktivität':'0','Notizen':'Test'})
            self.assertEqual(json.loads(second['meta']),{'Trackname':'Fahrt','Aktivität':'7'})
            self.assertEqual(json.loads(first['location_edits']),{})
            self.assertIn('destination',json.loads(second['location_edits']))
            self.assertEqual(dict(c.execute('SELECT track_id,note FROM track_waypoints')),
                             {self.key:'Notiz a',new:'Notiz b'})
        self.assertEqual(core.ingest('teil.gpx',second['original']),('bereits vorhanden',new))

    def test_rollback_and_duplicate_after_undo(self):
        for args in [dict(segment=0,point=0),dict(point=3),dict(point=-1),dict(segment=2),
                     dict(second=dict(name='X',activity='unknown')),dict(revision=1)]:
            with self.assertRaises(HTTPException):
                track_editor.apply(self.key,dict(self.body,**args),True)
            self.assertEqual(track_editor.editor(self.key)['revision'],0)
        new = track_editor.apply(self.key,self.body,True)['second_id']
        for action in ('undo','reset'):
            self.assertTrue(track_editor.apply(self.key,dict(action=action,revision=1),False)['split_warning'])
        track_editor.apply(self.key,dict(action='undo',revision=1),True)
        with self.assertRaises(HTTPException) as error:
            track_editor.apply(self.key,dict(self.body,revision=2),True)
        self.assertEqual(error.exception.status_code,409)
        self.assertEqual(track_editor.editor(self.key)['history'],[])
        self.assertEqual(track_editor.editor(new)['title'],'Fahrt')
        with core.db() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM tracks').fetchone()[0],2)

    def test_uses_saved_snapshot(self):
        parts = track_editor.editor(self.key)['segments']
        parts[1][1]['ele'] = 250
        track_editor.apply(self.key,dict(action='save',revision=0,segments=parts),True)
        new = track_editor.apply(self.key,dict(self.body,revision=1),True)['second_id']
        self.assertEqual(track_editor.editor(new)['original'][0][0]['ele'],250)
        self.assertEqual(track_editor.editor(self.key)['segments'][-1][-1]['ele'],250)

    def test_missing_name_and_warning_after_later_edit(self):
        _, key = core.ingest('test.gpx',sample().replace(b'<name>Test</name>', b''))
        body = dict(self.body,second=dict(name=' Heimweg & Bus ',activity=''))
        new = track_editor.apply(key,body,True)['second_id']
        with core.db() as c:
            title, raw = c.execute('SELECT title,original FROM tracks WHERE id=?',(new,)).fetchone()
            self.assertEqual(title,'Heimweg & Bus')
            self.assertIn(b'<name>Heimweg &amp; Bus</name>',raw)
        parts = track_editor.editor(key)['segments']
        parts[0][0]['ele'] = 999
        track_editor.apply(key,dict(action='save',revision=1,segments=parts),True)
        self.assertFalse(track_editor.apply(key,dict(action='undo',revision=2),False)['split_warning'])
        self.assertTrue(track_editor.apply(key,dict(action='reset',revision=2),False)['split_warning'])

    def test_terrain_heights_roundtrip_and_undo(self):
        parts = track_editor.editor(self.key)['segments']
        parts[0].insert(1,dict(part=0,ref=None,lat=50,lon=8.005,ele=142.25,
                               time='2026-01-01T10:00:30Z',estimated=True,terrain=True))
        track_editor.apply(self.key,dict(action='save',revision=0,segments=parts),True)
        with core.db() as c:
            raw, edited = c.execute('SELECT original,edited FROM tracks').fetchone()
            self.assertEqual(raw,sample())
            self.assertIn(b'<ele>142.25</ele><time>2026-01-01T10:00:30Z</time><src>',edited)
            self.assertEqual(edited.count(b'Mapzen Terrain Tiles'),1)
        self.assertTrue(track_editor.editor(self.key)['segments'][0][1]['terrain'])
        track_editor.apply(self.key,dict(action='undo',revision=1),True)
        self.assertEqual(track_editor.editor(self.key)['segments'][0][1]['ref'],1)

    def test_terrain_on_recorded_points(self):
        parts = track_editor.editor(self.key)['segments']
        parts[0][1].update(ele=133.25,terrain=True)
        track_editor.apply(self.key,dict(action='save',revision=0,segments=parts),True)
        self.assertEqual(track_editor.editor(self.key)['segments'],parts)
        with core.db() as c:
            raw, edited = c.execute('SELECT original,edited FROM tracks').fetchone()
            self.assertEqual(raw,sample())
            self.assertIn(b'<ele>133.25</ele><time>2026-01-01T10:01:00Z</time><src>',edited)
            self.assertIn(b'</src><extensions><x>1</x>',edited)
            self.assertEqual(edited.count(b'Mapzen Terrain Tiles'),1)
        track_editor.apply(self.key,dict(action='undo',revision=1),True)
        with core.db() as c:
            self.assertIsNone(c.execute('SELECT edited FROM tracks').fetchone()[0])
