import os
import select
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from fastapi.testclient import TestClient

from archive import backfill, core, main, maintenance, restore


def retry():
    return subprocess.run([sys.executable, '-m', 'archive.retry_extractions'],
                          capture_output=True, text=True, timeout=15)


class MaintenanceTest(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, GPX_DATA=tmp))
        core.init()

    def assert_cli_busy(self):
        result = retry()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn('Archivwartung', result.stderr)
        self.assertNotIn('Traceback', result.stderr)

    def test_retry_excluded_during_both_recalculations(self):
        with patch.object(backfill, '_run', side_effect=lambda *args: self.assert_cli_busy()):
            for manual in (False, True):
                core.backfill(threading.Event(), retry=manual)
        self.assertEqual(retry().returncode, 0)

    def test_startup_wait_can_be_interrupted(self):
        stop = threading.Event()
        waiting = threading.Event()
        wait = stop.wait

        def signal_wait(timeout):
            waiting.set()
            return wait(timeout)

        with patch.object(stop, 'wait', signal_wait), patch.object(backfill, '_run') as work:
            with ThreadPoolExecutor(1) as pool, maintenance.exclusive():
                task = pool.submit(core.backfill,stop)
                self.assertTrue(waiting.wait(3))
                stop.set()
                self.assertEqual(task.result(3),0)
                work.assert_not_called()

    def test_restore_rejects_busy_archive_then_succeeds(self):
        headers = {'X-GPX-Action':'1'}
        with TestClient(main.app) as client:
            snapshot = client.get('/api/backup').content
            core.ingest('weg.gpx', b'<gpx><trk><trkseg><trkpt lat="51" lon="9"/></trkseg></trk></gpx>')

            def replace():
                check = client.post('/api/backup/check',content=snapshot,headers=headers)
                return client.post('/api/backup/restore', headers=headers,
                                   json={'token':check.json()['token'],'confirm':'ERSETZEN'})

            # A separate process holds the same lock as the manual command.
            script = ("import threading\nfrom archive import maintenance\n"
                      "with maintenance.exclusive(wait_until_stopped=threading.Event()):\n"
                      "    print('ready',flush=True)\n"
                      "    input()")
            with subprocess.Popen([sys.executable,'-c',script], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE,text=True) as holder:
                try:
                    self.assertTrue(select.select([holder.stdout],[],[],10)[0])
                    self.assertEqual(holder.stdout.readline().strip(),'ready')
                    self.assertEqual(replace().status_code,409)
                    self.assertEqual(len(client.get('/api/tracks').json()),1)
                    self.assertFalse(restore.previous().exists())
                finally:
                    holder.terminate()

            copy = restore.copy_rows
            def during_restore(*args):
                self.assert_cli_busy()
                copy(*args)

            with patch.object(restore,'copy_rows',side_effect=during_restore):
                self.assertEqual(replace().status_code,200)
            self.assertEqual(client.get('/api/tracks').json(),[])

    def test_exception_releases_lock(self):
        with self.assertRaises(ValueError), maintenance.exclusive():
            raise ValueError()
        self.assertEqual(retry().returncode,0)
