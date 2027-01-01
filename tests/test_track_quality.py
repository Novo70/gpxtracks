import json
import os
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

from archive import metadata, core, height_checks, settings, track_editor, track_quality


def gpx(*parts):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    def point(lon, seconds):
        time = (start + timedelta(seconds=seconds)).isoformat() if isinstance(seconds,int) else seconds
        return f'<trkpt lat="0" lon="{lon}"><time>{time}</time></trkpt>'
    segments = ''.join('<trkseg>'+''.join(point(*p) for p in part)+'</trkseg>' for part in parts)
    return f'<gpx><trk>{segments}</trk></gpx>'.encode()


def findings(*parts):
    return track_quality.decode(height_checks.analyze(gpx(*parts))[-1])


class TrackQualityTests(unittest.TestCase):
    def test_documented_measurement_rules(self):
        q = track_quality
        doc = (Path(__file__).resolve().parents[1] / 'docs' / 'BEDIENUNG.md').read_text(encoding='utf-8')
        rows = {parts[1].strip(): parts[2].strip()
                for line in doc.splitlines() if line.startswith('| ')
                for parts in [line.split('|')] if len(parts) == 4}
        for label, criteria in {
            'GPS-Ausreißer': (
                f'mindestens {q.OUTLIER_MIN_LEG_M} m vom Einzelpunkt',
                f'weniger als {q.OUTLIER_RETURN_RATIO * 100:g} %'),
            'Großer Punktabstand': (f'Mindestens {q.GAP_MIN_M} m zwischen',),
            'Zeitlücke': (f'Mindestens {q.PAUSE_MIN_SECONDS} s ({q.PAUSE_MIN_SECONDS / 60:g} Minuten)',),
            'Hohe Geschwindigkeit': (f'mindestens {q.SPEED_MIN_LEG_M} m überschreitet',),
            'Geschwindigkeitswechsel': (
                f'Mindestens {q.CHANGE_MIN_LEGS} aufeinanderfolgende Teilstrecken',
                f'mindestens {q.CHANGE_MIN_SECONDS} s',
                f'mindestens das {q.CHANGE_MIN_FACTOR:g}-Fache',
                f'der {q.CHANGE_BASELINE_LEGS} vorherigen Teilstrecken'),
        }.items():
            for criterion in criteria:
                with self.subTest(rule=label, criterion=criterion):
                    self.assertIn(criterion, rows[label])

    def test_isolated_jump_not_counted_as_two_gaps(self):
        data = findings([], [(0,0),(.01,5),(.0001,10)])
        self.assertEqual(set(data), {'duration','outlier'})
        self.assertEqual((data['outlier']['segment'],data['outlier']['point']), (0,1))

    def test_gaps_and_duration(self):
        data = findings([(0,0),(.01,600),(.03,50000)])
        self.assertEqual(set(data), {'duration','distance','pause'})
        self.assertEqual(data['pause']['value'],49400)
        self.assertEqual(data['distance']['point'],2)
        self.assertEqual(data['duration']['value'],50000)

    def test_segment_boundaries_and_bad_times(self):
        self.assertEqual(findings([(0,0)],[(1,600)]),{'duration':{'value':600}})
        for t in (0,-1,'bad','2026-01-01T01:00:00',''):
            self.assertEqual(findings([(0,0),(.001,t)]),{})

    def test_change_needs_sustained_speed_after_walking(self):
        walk = [(i*.0001,i*10) for i in range(4)]
        drive = [(.0008,40),(.0028,60),(.0048,80),(.0068,100)]
        self.assertIn('speed',findings(walk+drive[:2]))
        self.assertNotIn('change',findings(walk+drive[:-1]))
        self.assertNotIn('change',findings(walk,drive))
        early, change = findings(walk+drive)['change']['candidates']
        self.assertEqual(early['point'],3)
        self.assertAlmostEqual(early['value'],20,delta=.1)
        self.assertEqual((change['segment'],change['point']),(0,4))
        self.assertAlmostEqual(change['value'],40,delta=.1)

    def test_upgrade_review_edit_and_reset(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, GPX_DATA=tmp):
            core.init()
            settings.init()
            raw = gpx([(0,0),(.01,5),(.0001,10)])
            _, key = core.ingest('test.gpx',raw)
            with core.db() as c:
                c.execute('ALTER TABLE height_check DROP COLUMN quality')
                c.execute('PRAGMA user_version=3')
                c.execute('INSERT INTO height_check VALUES (?,1,0,0,3,1,1,0)',(key,))
            core.init()
            height_checks.init()
            height_checks.backfill(threading.Event())
            track_quality.review(key,'outlier',0,True)
            height_checks.init()
            with core.db() as c:
                check = height_checks.snapshot(c)[key]
                self.assertTrue(check['reviewed'])
                self.assertTrue(check['quality']['outlier']['reviewed'])
            parts = track_editor.editor(key)['segments']
            del parts[0][1]
            track_editor.apply(key,dict(revision=0,action='save',segments=parts),True)
            with core.db() as c:
                self.assertNotIn('outlier',height_checks.snapshot(c)[key]['quality'])
            track_editor.apply(key,dict(revision=1,action='reset'),True)
            with self.assertRaises(HTTPException) as conflict:
                track_quality.review(key,'outlier',0,True)
            self.assertEqual(conflict.exception.status_code,409)
            with core.db() as c:
                self.assertNotIn('reviewed',height_checks.snapshot(c)[key]['quality']['outlier'])
                self.assertEqual(c.execute('SELECT original FROM tracks').fetchone()[0],raw)

    def test_existing_heights_survive_failure_and_retry(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, GPX_DATA=tmp):
            core.init()
            _, key = core.ingest('weg.gpx',gpx([(0,0),(.001,40)]))
            with core.db() as c:
                c.execute('INSERT INTO height_check VALUES (?,1,0,0,2,1,1,0,NULL)', (key,))
                state = height_checks.snapshot(c)[key]
                self.assertTrue(state['quality_pending'] and state['reviewed'])
                self.assertEqual(state['missing'],2)
            with patch.object(height_checks,'analyze',side_effect=ValueError()), self.assertLogs(level='ERROR'):
                height_checks.backfill(threading.Event())
            with core.db() as c:
                state = height_checks.snapshot(c)[key]
                self.assertTrue(state['quality_failed'] and state['reviewed'])
                self.assertFalse(state['failed'] or state['quality_pending'])
            height_checks.init()
            height_checks.backfill(threading.Event())
            with core.db() as c:
                state = height_checks.snapshot(c)[key]
                self.assertTrue(state['reviewed'])
                self.assertEqual(state['missing'],2)
                self.assertFalse(state['quality_failed'] or state['quality_pending'])
                self.assertAlmostEqual(state['quality']['speed']['value'],10,delta=.1)

    def test_old_activities_and_fallback(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, GPX_DATA=tmp):
            core.init()
            with core.db() as c:
                data = json.loads(json.dumps(metadata.DEFAULT))
                for item in data['items']:
                    del item['max_speed']
                data['items'][0]['name']='Wanderung'
                c.execute("INSERT OR REPLACE INTO parameter VALUES ('activities',?)",(json.dumps(data),))
                current = metadata.catalogue(c)
                items = current['items']
                self.assertEqual(metadata.speed_limits(items)[None],15)
                self.assertEqual(items[0]['max_speed'],15)
                for item in items:
                    item['max_speed']=None
                self.assertIsNone(metadata.speed_limits(items)[None])
                items.append(dict(items[0],id='custom',name='Rennrad',max_speed=9.5))
                metadata.save(c,current)
                limits = metadata.speed_limits(metadata.catalogue(c)['items'])
                self.assertEqual(limits[None],9.5)
                self.assertIsNone(limits['0'])
                for bad in (0,-5,True,'4'):
                    items[0]['max_speed']=bad
                    with self.assertRaises(ValueError):
                        metadata.validate(current)

    def test_sustained_speed_below_old_cutoff(self):
        data = findings([(0,0),(.0001,20),(.0002,40),(.0003,60),(.0009,80),(.0015,100),(.0021,120)])
        self.assertAlmostEqual(data['change']['candidates'][0]['value'],12,delta=.1)
        self.assertEqual(data['change']['candidates'][0]['point'],3)

    def test_walk_drive_congestion_motorway(self):
        # Twenty walking legs, three minutes driving, one minute of congestion.
        speeds = [4]*20 + [40]*9 + [12]*3 + [95]*6
        points = [(0,0)]
        for speed in speeds:
            lon, seconds = points[-1]
            points.append((lon+speed*20/3600/111.19508, seconds+20))
        data = findings(points)
        self.assertEqual(data['change']['candidates'],[
            dict(segment=0,point=20,value=40),dict(segment=0,point=32,value=95)])
        self.assertEqual(data['speed']['value'],95)
        self.assertIsNone(track_quality.decode(track_quality.encode({
            'change':dict(candidates=data['change']['candidates'][::-1])})))

    def test_raw_comparison_keeps_first_maximum(self):
        consume, result = track_quality.measure()
        stamps = [f'2026-01-01T10:00:{s:02d}Z' for s in (0,10,20,30)]
        consume(0,[(0,0)]*4,stamps,[20.001,20.001,20.0009])
        self.assertEqual(track_quality.decode(result())['speed']['point'],1)
        consume, result = track_quality.measure()
        consume(0,[(0,0)]*4,stamps,[20.002,20.0025,20.002])
        self.assertEqual(track_quality.decode(result())['speed']['point'],2)

    def test_change_starts_in_order_with_irregular_sampling(self):
        speeds = [4,4,4,40,40,40,40]
        stamps = [0,10,20,30,31,32,33,100]
        self.assertEqual(list(track_quality.changes(speeds,stamps)),[(3,40),(4,40)])
        self.assertEqual(list(track_quality.changes([4,4,4,None,40,40,40],stamps)),[])
