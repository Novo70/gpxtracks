import json
from pathlib import Path
import unittest

from archive.main import app


class VersionTest(unittest.TestCase):
    def test_api_matches_frontend(self):
        frontend = Path(__file__).resolve().parents[1] / 'frontend'
        package = json.loads((frontend / 'package.json').read_text())
        lock = json.loads((frontend / 'package-lock.json').read_text())
        self.assertEqual(app.title, 'gpxTracks')
        self.assertEqual(app.version, package['version'])
        self.assertEqual(app.version, lock['version'])
        self.assertEqual(app.version, lock['packages']['']['version'])
