import os
import tempfile
import threading
import unittest
from unittest.mock import patch

from archive import core, elevation, height_checks, settings

RAW = b"""<gpx><trk><trkseg/><trkseg>
<trkpt lat="51" lon="9"><ele>100</ele><time>2026-04-04T10:00:00Z</time></trkpt>
<trkpt lat="51" lon="9.01"><ele>140</ele></trkpt>
<trkpt lat="51" lon="9.02"/>
</trkseg><trkseg><trkpt lat="51" lon="10"><ele>200</ele></trkpt></trkseg></trk></gpx>"""


class TourTests(unittest.TestCase):
    def test_times_and_runs(self):
        profile = elevation.profile(RAW, timeline=True)
        self.assertEqual(profile['times'], [['2026-04-04T10:00:00Z', None, None], [None]])
        self.assertEqual(profile['run_segments'], [0, 1])
        self.assertNotIn('times', elevation.profile(RAW))

    def test_background_gain(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, GPX_DATA=tmp):
            core.init()
            settings.init()
            core.ingest('sample.gpx', RAW)
            stop, wake = threading.Event(), threading.Event()
            height_checks.fill_gains(stop, wake)
            params = settings.read()
            with core.db() as c:
                self.assertEqual(list(height_checks.gains(c, params).values()), [40])
                self.assertEqual(height_checks.gains(c, dict(params, elevation_window='90')), {})
                c.execute('UPDATE tracks SET revision=revision+1')
                self.assertEqual(height_checks.gains(c, params), {})

    def test_persistent_gain_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, GPX_DATA=tmp), \
                patch.dict(height_checks._gains, clear=True):
            core.init()
            settings.init()
            core.ingest('sample.gpx', RAW)
            core.ingest('empty.gpx', RAW.replace(b'ele', b'other'))
            stop, wake = threading.Event(), threading.Event()

            def restart():
                height_checks._gains.clear()
                with patch.object(elevation, 'profile', wraps=elevation.profile) as calculate:
                    height_checks.fill_gains(stop, wake)
                    return calculate.call_count

            self.assertEqual(restart(), 2)
            self.assertEqual(restart(), 0)
            with core.db() as c:
                c.execute('UPDATE tracks SET revision=revision+1')
            self.assertEqual(restart(), 0)
            with core.db() as c:
                c.execute('UPDATE tracks SET edited=? WHERE original=?', (RAW.replace(b'140', b'155'), RAW))
            self.assertEqual(restart(), 1)
            self.assertEqual(restart(), 0)
            # Same ID and revision, different contents after a restore.
            with core.db() as c:
                c.execute('UPDATE tracks SET edited=? WHERE original=?', (RAW.replace(b'140', b'160'), RAW))
            self.assertEqual(restart(), 1)
            with core.db() as c:
                self.assertIn(60, height_checks.gains(c,settings.read()).values())
                c.execute("UPDATE parameter SET wert='90' WHERE name='elevation_window'")
            self.assertEqual(restart(), 2)
            self.assertEqual(restart(), 0)
