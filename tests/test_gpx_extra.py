import os
import tempfile
import threading
import unittest
from unittest.mock import patch

from archive import core, gpx_xml
from archive.extractors.oruxmaps import gpx_extra
from legacy_fixture import unversion

WEATHER = 'Klarer Himmel\nTemperatur: 4 °C\nWind: 11,12 km/h (250°) & <Text>'
EXT = '''<extensions><xyz:oruxmapsextensions>
<xyz:ext type="ICON" subtype="0">15</xyz:ext>
<xyz:ext type="TEXTO" subtype="0">Klarer Himmel
Temperatur: 4 °C
Wind: 11,12 km/h (250°) &amp; &lt;Text&gt;</xyz:ext>
<xyz:ext type="TEXTO">  </xyz:ext>
<other:ext type="TEXTO">Fremder Namensraum</other:ext>
</xyz:oruxmapsextensions></extensions>'''
POINT = '<trkpt lat="51" lon="9"/>'

def gpx(document='', meta='', track='', point=POINT, waypoint=''):
    return f'''<gpx xmlns="http://www.topografix.com/GPX/1/1" xmlns:xyz="http://www.oruxmaps.com/test" xmlns:other="urn:other">
    {document}<metadata>{meta}</metadata>{waypoint}<trk>{track}<trkseg>{point}</trkseg></trk></gpx>'''.encode()


class GpxExtraTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, GPX_DATA=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        core.init()

    def test_scopes_and_multiline_text(self):
        for raw in (gpx(document=EXT), gpx(meta=EXT), gpx(track=EXT)):
            with self.subTest(raw=raw):
                status, key = core.ingest('weather.gpx', raw)
                self.assertEqual(status, 'importiert')
                with core.db() as c:
                    row = c.execute('SELECT original,gpx_extra,description FROM tracks WHERE id=?',(key,)).fetchone()
                    self.assertEqual(tuple(row), (raw, WEATHER, ''))

    def test_ignore_icons_empty_foreign_and_point_extensions(self):
        no_text = '<extensions><xyz:oruxmapsextensions><xyz:ext type="ICON">15</xyz:ext><xyz:ext type="TEXTO"> </xyz:ext></xyz:oruxmapsextensions></extensions>'
        raw = gpx(document=no_text, meta='<extensions><other:ext type="TEXTO">Fremd</other:ext></extensions>',
                  point=f'<trkpt lat="51" lon="9">{EXT}</trkpt>')
        _, key = core.ingest('points.gpx',raw)
        with core.db() as c:
            self.assertEqual(c.execute('SELECT gpx_extra FROM tracks WHERE id=?',(key,)).fetchone()[0], '')

    def test_existing_tracks_backfill_and_original_unchanged(self):
        raw = gpx(track='<desc>Beschreibung</desc>'+EXT)
        _, key = core.ingest('old.gpx', raw)
        _, empty = core.ingest('empty.gpx', gpx())
        with core.db() as c:
            unversion(c)
            c.execute('ALTER TABLE tracks DROP COLUMN gpx_extra')
            c.execute('UPDATE tracks SET gap_m=123,revision=2 WHERE id=?',(key,))
        core.init()
        stop = threading.Event()
        stop.set()
        self.assertEqual(core.backfill(stop), 0)
        stop.clear()
        self.assertEqual(core.backfill(stop), 2)
        self.assertEqual(core.backfill(stop), 0)
        with core.db() as c:
            self.assertEqual(tuple(c.execute('SELECT original,gpx_extra,description,gap_m,revision FROM tracks WHERE id=?',(key,)).fetchone()),
                             (raw, WEATHER, 'Beschreibung', 123, 2))
            self.assertEqual(c.execute('SELECT gpx_extra FROM tracks WHERE id=?',(empty,)).fetchone()[0], '')

    def test_oruxmaps_end_waypoint_and_reprocess_previous_cache(self):
        # OruxMaps may attach weather to the end waypoint rather than the track.
        raw = gpx(waypoint='<wpt lat="51" lon="9"><type>Startpunkt</type>'
                         '<extensions><xyz:oruxmapsextensions><xyz:ext type="ICON">38</xyz:ext>'
                         '</xyz:oruxmapsextensions></extensions></wpt>'
                         '<wpt lat="51" lon="9"><desc>Andere Beschreibung</desc>'
                         '<type>Endpunkt</type>'+EXT+'</wpt>')
        _, key = core.ingest('orux.gpx',raw)
        _, empty = core.ingest('empty.gpx',gpx())
        _, existing = core.ingest('track.gpx',gpx(track=EXT))
        with core.db() as c:
            self.assertEqual(c.execute('SELECT gpx_extra FROM tracks WHERE id=?',(key,)).fetchone()[0], WEATHER)
            # Simulate the old extractor: already processed, but no waypoint text.
            c.execute("UPDATE tracks SET gpx_extra='' WHERE id=?",(key,))
            c.execute("DELETE FROM parameter WHERE name='gpx_extra_version'")
        core.init()
        stop = threading.Event()
        self.assertEqual(core.backfill(stop),3)
        core.init()
        self.assertEqual(core.backfill(stop),0)
        with core.db() as c:
            self.assertEqual(tuple(c.execute('SELECT original,gpx_extra,description FROM tracks WHERE id=?',(key,)).fetchone()),
                             (raw, WEATHER, ''))
            self.assertEqual(c.execute('SELECT gpx_extra FROM tracks WHERE id=?',(empty,)).fetchone()[0], '')
            self.assertEqual(c.execute('SELECT gpx_extra FROM tracks WHERE id=?',(existing,)).fetchone()[0], WEATHER)

    def test_multiple_text_blocks(self):
        extra = '<extensions><xyz:oruxmapsextensions><xyz:ext type="TEXTO">Zweiter Absatz</xyz:ext></xyz:oruxmapsextensions></extensions>'
        root = gpx_xml.parse(gpx(document=EXT, track=extra))
        self.assertEqual(gpx_extra(root), WEATHER+'\n\nZweiter Absatz')
