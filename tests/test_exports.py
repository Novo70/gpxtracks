from datetime import datetime
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from fastapi.testclient import TestClient

from archive import exports, settings
from archive.main import app

H = {'X-GPX-Action':'1'}
GPX = b'<gpx><trk><trkseg><trkpt lat="50" lon="8"><time>2025-03-01T10:00:00Z</time></trkpt><trkpt lat="51" lon="8"/></trkseg></trk></gpx>'


class ExportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/'nas'
        self.root.mkdir()
        self.enterContext(patch.dict('os.environ',GPX_DATA=tmp.name))
        self.enterContext(patch.object(exports,'ROOT',str(self.root)))
        self.enterContext(patch.object(exports,'run',lambda stop:None))
        self.client = self.enterContext(TestClient(app))
        self.client.post('/api/import?name=test.gpx',headers=H,content=GPX)
        self.key = self.client.get('/api/tracks').json()[0]['id']
        self.editor = '/api/tracks/'+self.key+'/editor'

    def action(self,action,**body):
        return self.client.post('/api/backup/nas/'+action,json=body,headers=H)

    def edit(self,height):
        obj = self.client.get(self.editor).json()
        obj['segments'][0][0]['ele'] = height
        response = self.client.post(self.editor+'?save=true',headers=H,json=dict(
            revision=obj['revision'],action='save',segments=obj['segments']))
        self.assertTrue(response.is_success,response.text)

    def test_isolation_and_probe(self):
        self.assertEqual(self.client.post('/api/backup/nas/database',json={}).status_code,403)
        for path in ('/data','/backup/../data','/backup//x','/backup/.'):
            self.assertEqual(self.action('probe',**dict(settings.read(),backup_path=path)).status_code,422)
        (self.root/'GPX').symlink_to(self.root.parent)
        self.assertEqual(self.action('probe',**settings.read()).status_code,422)
        self.assertEqual(self.action('gpx',mode='original').status_code,422)
        (self.root/'GPX').unlink()
        self.assertTrue(self.action('probe',**settings.read()).is_success)
        self.assertEqual(list((self.root/'GPX').iterdir()),[])

    def test_database_retention(self):
        manual = self.action('database').json()['name']
        check = self.action('check',name=manual)
        self.assertEqual(check.json()['tracks'],1)
        self.assertEqual(self.action('check',name='../archive.sqlite').status_code,422)
        settings.save(dict(settings.read(),backup_schedule='daily',backup_keep='1'))
        dest = self.root/'Datenbank'
        foreign = dest/'gpxTracks_20000101_010203_abcdef12.sqlite'
        foreign.write_bytes(b'other')
        exports.tick(datetime(2026,1,1,4))
        exports.tick(datetime(2026,1,1,5))
        self.assertEqual(len(list(dest.iterdir())),3)
        exports.tick(datetime(2026,1,2,4))
        self.assertEqual(len(list(dest.iterdir())),3)
        self.assertTrue((dest/manual).is_file())
        self.assertEqual(foreign.read_bytes(),b'other')
        latest = self.client.get('/api/backup/status').json()['files'][0]['name']
        (dest/latest).write_bytes(b'changed')
        exports.tick(datetime(2026,1,3,4))
        self.assertEqual((dest/latest).read_bytes(),b'changed')

    def test_zip_without_mount(self):
        self.root.rmdir()
        self.assertFalse(self.client.get('/api/backup/status').json()['available'])
        self.edit(111)
        self.client.post('/api/import?name=test.gpx',headers=H,content=GPX+b'\n')
        for mode,count in [('current',2),('edited',1),('original',2)]:
            data = self.client.get('/api/backup/zip?mode='+mode)
            with ZipFile(BytesIO(data.content)) as z:
                self.assertEqual(len(set(z.namelist())),count)
                if mode=='original':
                    self.assertEqual({z.read(n) for n in z.namelist()},{GPX,GPX+b'\n'})
                else:
                    self.assertIn(b'111',z.read('2025/test_bearbeitet.gpx'))

    def test_export_after_edit_and_collision(self):
        settings.save(dict(settings.read(),backup_auto_gpx='1'))
        self.edit(101)
        self.assertEqual(self.client.get('/api/backup/status').json()['pending'],1)
        now = datetime.now()
        exports.tick(now)
        dest = self.root/'GPX'/'2025'
        target = dest/'test_bearbeitet.gpx'
        self.assertIn(b'101',target.read_bytes())
        self.edit(102)
        exports.tick(now)
        self.assertIn(b'102',target.read_bytes())
        self.assertEqual(self.client.get('/api/backup/status').json()['changed'],0)
        target.write_bytes(b'external')
        self.edit(103)
        exports.tick(now)
        self.assertEqual(target.read_bytes(),b'external')
        self.assertEqual(len(list(dest.iterdir())),2)
        self.assertEqual(self.action('gpx',mode='edited').json()['unchanged'],1)
        self.edit(104)
        self.assertEqual(self.action('gpx',mode='edited').json()['skipped'],1)
        self.assertEqual(self.client.get(self.editor.replace('/editor','/original')).content,GPX)

    def test_missing_mount_does_not_lose_edit(self):
        self.root.rmdir()
        settings.save(dict(settings.read(),backup_auto_gpx='1'))
        self.edit(112)
        with self.assertRaises(FileNotFoundError):
            exports.tick(datetime.now())
        self.assertEqual(self.client.get(self.editor).json()['segments'][0][0]['ele'],112)
        self.root.mkdir()
        exports.tick(datetime.now())
        self.assertEqual(self.client.get('/api/backup/status').json()['pending'],0)

    def test_schedule(self):
        p = dict(settings.read(),backup_schedule='monthly')
        self.assertIsNone(exports.period(p,datetime(2026,1,1,2)))
        self.assertTrue(exports.period(p,datetime(2026,1,1,3)))
        self.assertIsNone(exports.period(p,datetime(2026,1,2,3)))
        p['backup_schedule']='weekly'
        self.assertTrue(exports.period(p,datetime(2026,1,5,3)))
        self.assertIsNone(exports.period(p,datetime(2026,1,6,3)))

    def test_existing_copy_can_be_checked_but_not_symlinks(self):
        dest = self.root/'Datenbank'
        dest.mkdir()
        (dest/'alt.sqlite').write_bytes(self.client.get('/api/backup').content)
        (dest/'link.sqlite').symlink_to(dest/'alt.sqlite')
        self.assertTrue(self.action('check',name='alt.sqlite').is_success)
        self.assertEqual(self.action('check',name='link.sqlite').status_code,422)

    def test_independent_tasks(self):
        settings.save(dict(settings.read(),backup_auto_gpx='1',backup_schedule='daily'))
        (self.root/'Datenbank').write_bytes(b'occupied')
        self.edit(110)
        with self.assertRaises(OSError):
            exports.tick(datetime(2026,1,1,5))
        self.assertTrue((self.root/'GPX'/'2025'/'test_bearbeitet.gpx').exists())

    def restore(self, token, confirm='ERSETZEN'):
        return self.client.post('/api/backup/restore',headers=H,json=dict(token=token,confirm=confirm))

    def test_restore_schema_three_keeps_review_original_and_editor_history(self):
        import sqlite3
        from contextlib import closing

        self.edit(123)
        path = self.root / 'schema3.sqlite'
        path.write_bytes(self.client.get('/api/backup').content)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute('ALTER TABLE height_check DROP COLUMN quality')
            db.execute('PRAGMA user_version=3')
            db.execute('UPDATE height_check SET reviewed=1 WHERE track_id=?',(self.key,))
        self.edit(456)
        check = self.client.post('/api/backup/check',headers=H,content=path.read_bytes())
        self.assertEqual(check.status_code,200,check.text)
        result = self.restore(check.json()['token'])
        self.assertEqual(result.status_code,200,result.text)
        track = self.client.get('/api/tracks').json()[0]
        self.assertTrue(track['height_check']['reviewed'])
        self.assertEqual(self.client.get(self.editor.replace('/editor','/original')).content,GPX)
        editor = self.client.get(self.editor).json()
        self.assertEqual(len(editor['history']),1)
        self.assertEqual(editor['segments'][0][0]['ele'],123)

    def test_restore_with_edits_and_recovery(self):
        self.edit(123)
        settings.save(dict(settings.read(),backup_auto_gpx='1',backup_schedule='weekly'))
        original = self.client.get('/api/backup').content
        self.edit(456)
        self.client.post('/api/import?name=second.gpx',headers=H,content=GPX+b' ')
        check = self.client.post('/api/backup/check',headers=H,content=original)
        token = check.json()['token']
        self.assertTrue(token)
        self.assertEqual(self.restore(token,'').status_code,400)
        self.assertEqual(self.restore('wrong').status_code,409)
        self.assertEqual(self.client.get('/api/backup/previous').status_code,404)
        response = self.restore(token)
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(self.restore(token).status_code,409)
        self.assertEqual(len(self.client.get('/api/tracks').json()),1)
        self.assertEqual(self.client.get(self.editor).json()['segments'][0][0]['ele'],123)
        self.assertEqual(settings.read()['backup_auto_gpx'],'0')
        self.assertEqual(settings.read()['backup_schedule'],'off')
        old = self.client.get('/api/backup/previous').content
        check = self.client.post('/api/backup/check',headers=H,content=old)
        self.assertEqual(check.json()['tracks'],2)
        self.assertTrue(self.restore(check.json()['token']).is_success)
        self.assertEqual(self.client.get(self.editor).json()['segments'][0][0]['ele'],456)
        self.assertEqual(self.client.get(self.editor.replace('/editor','/original')).content,GPX)

    def test_restore_from_nas_uses_preview(self):
        name = self.action('database').json()['name']
        first = self.action('check',name=name).json()
        token = self.action('check',name=name).json()['token']
        self.assertEqual(self.restore(first['token']).status_code,409)
        (self.root/'Datenbank'/name).write_bytes(b'changed')
        self.client.post('/api/import?name=extra.gpx',headers=H,content=GPX+b' ')
        self.assertTrue(self.restore(token).is_success)
        self.assertEqual(len(self.client.get('/api/tracks').json()),1)

    def test_restore_failure_rolls_back(self):
        def fail(conn, tables):
            conn.execute('DELETE FROM tracks')
            raise ValueError()
        token = self.client.post('/api/backup/check',headers=H,content=self.client.get('/api/backup').content).json()['token']
        with patch('archive.restore.copy_rows',fail):
            self.assertEqual(self.restore(token).status_code,500)
        self.assertEqual(len(self.client.get('/api/tracks').json()),1)
        self.assertFalse(app.state.restoring)
        self.assertFalse(app.state.stop.is_set())

    def test_restore_guards(self):
        self.assertEqual(self.client.post('/api/backup/restore',json={}).status_code,403)
        with patch('archive.restore.limit',return_value=10):
            for content in [b'0'*12,iter([b'0'*6,b'0'*6])]:
                self.assertEqual(self.client.post('/api/backup/check',headers=H,content=content).status_code,413)
        snapshot = self.client.get('/api/backup').content
        token = self.client.post('/api/backup/check',headers=H,content=snapshot).json()['token']
        app.state.restore.until = 0
        self.assertEqual(self.restore(token).status_code,409)
        self.assertEqual(self.client.get('/api/backup/status').headers['x-frame-options'],'DENY')
        self.assertEqual(self.client.get('/api/missing').headers['x-content-type-options'],'nosniff')

    def test_incompatible_backup_is_preview_only(self):
        import sqlite3
        name = self.action('database').json()['name']
        db = self.root/'Datenbank'/name
        with sqlite3.connect(db) as other:
            other.execute('DROP TABLE track_edits')
        other.close()
        check = self.action('check',name=name).json()
        self.assertEqual(check['tracks'],1)
        self.assertIsNone(check['token'])
        self.assertEqual(self.restore(None).status_code,409)

    def test_failed_safety_copy_leaves_archive_intact(self):
        payload = self.client.get('/api/backup').content
        token = self.client.post('/api/backup/check',headers=H,content=payload).json()['token']
        self.client.post('/api/import?name=second.gpx',headers=H,content=GPX+b' ')
        with patch('archive.backup.snapshot',side_effect=OSError('full')):
            self.assertEqual(self.restore(token).status_code,500)
        self.assertEqual(len(self.client.get('/api/tracks').json()),2)
        self.assertFalse(app.state.stop.is_set())

    def test_missing_edit_history_rejected(self):
        import sqlite3
        self.edit(120)
        name = self.action('database').json()['name']
        other = sqlite3.connect(self.root/'Datenbank'/name)
        with other:
            other.execute('DELETE FROM track_edits')
        other.close()
        self.assertEqual(self.action('check',name=name).status_code,422)
        self.assertEqual(self.client.get(self.editor).json()['segments'][0][0]['ele'],120)
