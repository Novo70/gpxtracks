import os
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from archive.main import app
from archive import core
from legacy_fixture import unversion

GPX=b'<gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><name>Test</name><trkseg><trkpt lat="0" lon="0"><time>2025-01-02T10:00:00Z</time></trkpt><trkpt lat="0" lon="2"/></trkseg><trkseg><trkpt lat="40" lon="2"/></trkseg></trk></gpx>'
H={'X-GPX-Action':'1'}


class ArchiveTest(unittest.TestCase):
    def test_speed_fallback_without_activity(self):
        track = self.load()
        self.assertEqual(track['max_speed'],15)
        settings = self.client.get('/api/settings').json()
        items = settings['activities']['items']
        items[0].update(name='Wanderung',max_speed=7.5)
        response = self.client.put('/api/settings',headers=H,json=settings)
        self.assertEqual(response.status_code,200)
        self.assertEqual(self.client.get('/api/tracks').json()[0]['max_speed'],7.5)
        settings = response.json()
        for item in settings['activities']['items']:
            item['max_speed'] = None
        self.assertEqual(self.client.put('/api/settings',headers=H,json=settings).status_code,200)
        self.assertIsNone(self.client.get('/api/tracks').json()[0]['max_speed'])

    def test_activity_catalogue(self):
        def save(data):
            return self.client.put('/api/settings',headers=H,json=data)
        settings=self.client.get('/api/settings').json()
        catalogue=settings['activities']
        catalogue['default']='0'
        self.assertEqual(save(settings).status_code,200)
        t=self.load()
        self.assertEqual(t['activity'],'Wandern')
        self.assertEqual(t['meta'],{'Aktivität':'0'})
        self.assertEqual(save(settings).status_code,422)
        settings=self.client.get('/api/settings').json()
        activity=settings['activities']['items'][0]
        activity['name']='Wandertour'
        activity['enabled']=False
        self.assertEqual(save(settings).status_code,422)
        settings['activities']['default']=''
        updated=save(settings).json()
        self.assertEqual(self.client.get('/api/tracks?q=wandertour').json()[0]['activity'],'Wandertour')
        updated['activities']['items'].pop(0)
        self.assertEqual(save(updated).status_code,422)
        self.assertEqual(self.client.put('/api/tracks/'+t['id'],headers=H,json={
            'meta':{'Aktivität':'0','Notizen':'Schöner Weg'},'revision':0}).status_code,200)

    def test_personal_data(self):
        t=self.load()
        def edit(meta):
            return self.client.put('/api/tracks/'+t['id'],headers=H,json={'meta':meta,'revision':0})
        for invalid in [{'Bewertung':'6'},{'Aktivität':'Bus'},{'Wetter':'Sonnig, Test'},
                        {'Schwierigkeit':'x'},{'Notizen':2},{'Verkehrsmittel':'Bahn'}]:
            self.assertEqual(edit(invalid).status_code,422)
        meta={'Trackname':'Tour','Aktivität':'0','Bewertung':'5','Schwierigkeit':'Mittel',
              'Wetter':'Sonnig, Regen','Notizen':'Hütte\nAussicht','Tourenform':'Hin- und Rückweg','Tags':'See'}
        self.assertEqual(edit(meta).status_code,200)
        self.assertEqual(self.client.get('/api/tracks?q=Hütte').json()[0]['meta'],meta)

    def test_bulk_metadata_atomic(self):
        first=self.load()
        second=self.post('import?name=B.gpx',GPX.replace(b'Test',b'Other')).json()
        personal={'Notizen':'Pause','Bewertung':'5','Schwierigkeit':'Leicht'}
        self.assertEqual(self.client.put('/api/tracks/'+first['id'],headers=H,json={
            'meta':personal,'revision':0}).status_code,200)
        rows=[{'id':first['id'],'revision':1},{'id':second['id'],'revision':1}]
        def update(patch):
            return self.client.put('/api/metadata',headers=H,json={'tracks':rows,'meta':patch})
        self.assertEqual(update({'Tags':'Wald'}).status_code,409)
        self.assertTrue(all('Tags' not in t['meta'] for t in self.client.get('/api/tracks').json()))
        rows[1]['revision']=0
        self.assertEqual(update({'Notizen':'x'}).status_code,422)
        self.assertEqual(update({'Aktivität':'2','Tags':'Wald'}).json(),{'count':2})
        for row in rows:
            row['revision']+=1
        self.assertEqual(update({'Tags':'wald, See'}).status_code,200)
        for t in self.client.get('/api/tracks').json():
            previous=personal if t['id']==first['id'] else {}
            self.assertEqual(t['meta'],previous|{'Aktivität':'2','Tags':'Wald, See'})
            self.assertEqual(t['revision'],3 if previous else 2)

    def test_tag_length_after_normalization(self):
        track=self.load()
        url='/api/tracks/'+track['id']
        # The limit refers to stored, normalized tags, including separators.
        self.assertEqual(self.client.put(url,headers=H,json={
            'meta':{'Tags':'a'*1998+',b'},'revision':0}).status_code,422)
        word='x'*2000
        self.assertEqual(self.client.put(url,headers=H,json={
            'meta':{'Tags':word},'revision':0}).status_code,200)
        # Repeated tags do not increase the length in a bulk update.
        self.assertEqual(self.client.put('/api/metadata',headers=H,json={
            'tracks':[{'id':track['id'],'revision':1}],'meta':{'Tags':word}}).status_code,200)
        self.assertEqual(self.client.get('/api/tracks').json()[0]['meta']['Tags'],word)

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env=patch.dict(os.environ,GPX_DATA=tmp.name, GPX_GEOCODER_URL='https://example.test/search')
        env.start()
        self.addCleanup(env.stop)
        self.client=TestClient(app).__enter__()
        self.addCleanup(self.client.__exit__,None,None,None)
    def post(self,url,body):
        return self.client.post('/api/'+url,content=body,headers=H)
    def load(self):
        result=self.post('import?name=Test.gpx',GPX).json()
        track=self.client.get('/api/tracks').json()[0]
        self.assertEqual(result,{'status':'importiert','id':track['id']})
        return track
    def test_waypoints_and_backup(self):
        from archive import core, waypoints
        import sqlite3
        from pathlib import Path
        key=self.load()['id']
        url='/api/tracks/'+key+'/waypoints'
        def write(**data):
            return self.client.post(url,headers=H,json=data)
        def restore(data):
            token=self.post('backup/check',data).json()['token']
            self.assertTrue(token)
            result=self.client.post('/api/backup/restore',headers=H,json=dict(token=token,confirm='ERSETZEN'))
            self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(self.client.post(url,json={}).status_code,403)
        settings=self.client.get('/api/settings').json()
        cat=dict(id='test',name='Test',color='#115599',enabled=True)
        settings['waypoint_categories']['items'].append(cat)
        self.assertEqual(self.client.put('/api/settings',headers=H,json=settings).status_code,200)
        self.assertEqual(write(action='category',name='Test',color='#115599').status_code,422)
        point=dict(name='Turm',description='Aussicht',latitude=51,longitude=9,category_id=cat['id'])
        self.assertEqual(write(action='save',**dict(point,latitude=91)).status_code,422)
        point=write(action='save',**point).json()['items'][0]
        settings=self.client.get('/api/settings').json()
        catalogue=settings['waypoint_categories']
        self.assertEqual(catalogue['items'][-1]['waypoints'],1)
        self.assertEqual(catalogue['items'][-1]['tracks'],1)
        used=catalogue['items'].pop()
        self.assertEqual(self.client.put('/api/settings',headers=H,json=settings).status_code,422)
        catalogue['items'].insert(0,dict(used,name='Aussichtspunkt'))
        self.assertEqual(self.client.put('/api/settings',headers=H,json=settings).status_code,422)
        catalogue['items'][0]=dict(used,name='Aussicht Test',enabled=False,color='#445566')
        inactive={**settings,'waypoint_categories':{**catalogue,'items':[dict(a,enabled=False) for a in catalogue['items']]}}
        self.assertEqual(self.client.put('/api/settings',headers=H,json=inactive).status_code,422)
        response=self.client.put('/api/settings',headers=H,json=settings)
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(self.client.get(url).json()['categories'][0]['name'],'Aussicht Test')
        self.assertEqual(write(action='save',name='Neu',latitude=51,longitude=9,category_id=cat['id']).status_code,422)
        self.assertEqual(self.client.put('/api/settings',headers=H,json=settings).status_code,422)
        updated=write(action='save',**dict(point,longitude=9.0001)).json()['items'][0]
        self.assertEqual(write(action='remove',**point).status_code,409)
        self.assertEqual(updated['longitude'],9.0001)
        snapshot=self.client.get('/api/backup').content
        self.assertEqual(write(action='remove',**updated).json()['items'],[])
        restore(snapshot)
        self.assertEqual(self.client.get(url).json()['items'],[updated])
        self.assertFalse(self.client.get(url).json()['categories'][0]['enabled'])
        self.assertEqual(self.client.get('/api/tracks/'+key+'/original').content,GPX)
        other=self.post('import?name=Two.gpx',GPX.replace(b'lon="2"',b'lon="3"')).json()['id']
        with core.db() as c:
            c.execute('INSERT INTO track_waypoints(track_id,waypoint_id) VALUES (?,?)',(other,updated['id']))
        counts=self.client.get('/api/settings').json()['waypoint_categories']['items'][0]
        self.assertEqual((counts['waypoints'],counts['tracks']),(1,2))
        self.assertEqual(write(action='remove',**updated).json()['items'],[])
        with core.db() as c:
            self.assertEqual(waypoints.points(c,other),[updated])
        counts=self.client.get('/api/settings').json()['waypoint_categories']['items'][0]
        self.assertEqual((counts['waypoints'],counts['tracks']),(1,1))
        legacy=Path(os.environ['GPX_DATA'])/'legacy.sqlite'
        legacy.write_bytes(snapshot)
        with sqlite3.connect(legacy) as conn:
            unversion(conn)
            conn.execute('ALTER TABLE waypoints DROP COLUMN active')
            conn.execute('ALTER TABLE waypoint_categories DROP COLUMN enabled')
            conn.execute('ALTER TABLE waypoint_categories DROP COLUMN position')
        restore(legacy.read_bytes())
        self.assertEqual(self.client.get(url).json()['items'],[updated])
        self.assertTrue(all(c['enabled'] for c in self.client.get(url).json()['categories']))
        with sqlite3.connect(legacy) as conn:
            for table in waypoints.TABLES:
                conn.execute('DROP TABLE '+table)
        restore(legacy.read_bytes())
        self.assertEqual(self.client.get(url).json()['items'],[])
        self.assertEqual(len(self.client.get(url).json()['categories']),7)

    def test_visit_is_scoped_to_one_track(self):
        from xml.etree import ElementTree as ET
        from io import BytesIO
        from zipfile import ZipFile
        a=self.load()['id']
        b=self.post('import?name=Two.gpx',GPX+b' ').json()['id']
        def url(key):
            return '/api/tracks/'+key+'/waypoints'
        def write(key,**values):
            return self.client.post(url(key),headers=H,json=values)
        def read(key):
            return self.client.get(url(key)).json()['items'][0]
        stamp='2026-10-25T02:30'
        note='Schöne Fernsicht & Sonne\n<Pause>'
        p=write(a,action='save',name='Turm',description='Aussicht',latitude=0,longitude=1,
                category_id='0',note=note,visited_at=stamp).json()['items'][0]
        write(b,action='link',id=p['id'],version=p['version']).raise_for_status()
        self.assertEqual((read(b)['note'],read(b)['visited_at']),('',None))
        for bad in [dict(visited_at='2026-02-30T09:00'),dict(note='x'*4001),dict(note='a\x00b')]:
            self.assertEqual(write(b,**dict(read(b),action='save',name='Nicht übernehmen',**bad)).status_code,422)
            self.assertEqual(read(a),p)
        write(b,**dict(read(b),action='save',note='Nebel')).raise_for_status()
        self.assertEqual(write(a,**dict(p,action='save')).status_code,409)
        lib=self.client.get('/api/waypoints').json()['items'][0]
        self.assertEqual(lib['visits'][a],dict(note=note,visited_at=stamp))
        self.assertEqual(lib['visits'][b]['note'],'Nebel')
        self.client.post('/api/waypoints',headers=H,json=dict(lib,action='save',previous=lib['tracks'],
                         name='Turm 2',note='Fremde Notiz')).raise_for_status()
        self.assertEqual(read(a)['note'],note)
        self.assertEqual(read(b)['note'],'Nebel')
        for q,key in [('SCHÖNE',a),('nebel',b)]:
            self.assertEqual([r['id'] for r in self.client.get('/api/tracks',params={'q':q}).json()],[key])
        download_url='/api/tracks/'+a+'/with-waypoints'
        raw=self.client.get(download_url).content
        self.assertIn(b'<wpt ',raw)
        self.assertNotIn(b'ns0:',raw)
        self.assertIsNone(ET.fromstring(raw).find('{*}wpt/{*}cmt'))
        self.assertEqual(ET.fromstring(self.client.get(download_url+'?notes=true').content).findtext('{*}wpt/{*}cmt'),note)
        for mode,label in [('waypoints','Alle_mit_Wegpunkten'),('current','Alle_Aktuell'),
                           ('original','Alle_Originale'),('edited','Nur_Bearbeitete')]:
            response=self.client.get('/api/backup/zip?mode='+mode)
            self.assertIn('gpxTracks_'+label+'.zip',response.headers['content-disposition'])
            with ZipFile(BytesIO(response.content)) as z:
                for name in z.namelist():
                    self.assertNotIn(b'<cmt>',z.read(name))
        result=self.client.post('/api/export',headers=H,json=dict(ids=[a,b],mode='visits'))
        self.assertIn('Auswahl_mit_Wegpunkten_und_Besuchsnotizen.zip',result.headers['content-disposition'])
        with ZipFile(BytesIO(result.content)) as z:
            for name in z.namelist():
                point=ET.fromstring(z.read(name)).find('{*}wpt')
                self.assertEqual(point.findtext('{*}desc'),'Aussicht')
                self.assertEqual(point.findtext('{*}cmt'),note if 'Test' in name else 'Nebel')
        write(a,**dict(read(a),action='save',note='',visited_at='')).raise_for_status()
        self.assertEqual((read(a)['note'],read(a)['visited_at']),('',None))
        self.assertEqual(read(b)['note'],'Nebel')
        self.assertEqual(self.client.get('/api/tracks/'+a+'/original').content,GPX)

    def test_correction_and_retired_waypoint(self):
        import math
        from archive import core
        a=self.load()['id']
        b=self.post('import?name=close.gpx',GPX+b' ').json()['id']
        url='/api/tracks/'+a+'/waypoints'
        other='/api/tracks/'+b+'/waypoints'
        def post(path,**values):
            return self.client.post(path,headers=H,json=values)
        def save(p,**values):
            return post(url,**dict(p,action='save',**values))
        meter=math.degrees(1/(core.R*1000))
        p=save({},latitude=0,longitude=1,category_id='0',name='Bank',note='Pause').json()['items'][0]
        self.assertEqual(p['active'],1)
        p=save(p,latitude=10*meter).json()['items'][0]
        self.assertEqual(save(p,latitude=40.01*meter).status_code,422)
        self.assertEqual(post('/api/waypoints',**dict(p,action='save',previous=[a],tracks=[a],latitude=1)).status_code,422)
        prompt=save(p,latitude=40*meter)
        self.assertEqual(prompt.status_code,409)
        token=prompt.json()['detail']['confirm_move']
        self.assertEqual(save(p,latitude=39*meter,confirm_move=token).status_code,409)
        self.assertEqual(self.client.get(url).json()['items'],[p])
        p=save(p,latitude=40*meter,confirm_move=token).json()['items'][0]
        p=save(p,active=0).json()['items'][0]
        self.assertEqual(self.client.get(other).json()['nearby'],[])
        self.assertEqual(self.client.get(other+'/duplicates?lat=0.00036&lon=1').json(),[])
        self.assertEqual(post(other,action='link',id=p['id'],version=p['version']).status_code,409)
        p=save(p,active=1).json()['items'][0]
        self.assertEqual(len(self.client.get(other).json()['nearby']),1)
        post(other,action='link',id=p['id'],version=p['version']).raise_for_status()
        detail=save(p,latitude=41*meter).json()['detail']
        self.assertIn('2 Tracks',detail['message'])
        p=save(p,latitude=41*meter,confirm_move=detail['confirm_move'],active=0).json()['items'][0]
        self.assertEqual(p['note'],'Pause')
        self.assertEqual(self.client.get(other).json()['items'][0]['active'],0)
        self.assertEqual(self.client.get(url).json()['counts'][p['id']],2)
        snapshot=self.client.get('/api/backup').content
        save(p,active=1).raise_for_status()
        token=self.post('backup/check',snapshot).json()['token']
        self.client.post('/api/backup/restore',headers=H,json=dict(token=token,confirm='ERSETZEN')).raise_for_status()
        self.assertEqual(self.client.get(url).json()['items'][0],p)

    def test_move_outside_radius(self):
        a=self.load()['id']
        url='/api/tracks/'+a+'/waypoints'
        p=self.client.post(url,headers=H,json=dict(action='save',latitude=.00089,longitude=1,
                           name='Bank',category_id='0')).json()['items'][0]
        result=self.client.post(url,headers=H,json=dict(p,action='save',latitude=.00091))
        self.assertEqual(result.status_code,409)
        self.assertIn('Test (101',result.json()['detail']['message'])
        self.assertEqual(self.client.get(url).json()['items'],[p])

    def test_waypoint_proximity(self):
        from archive import settings
        a=self.load()['id']
        url='/api/tracks/'+a+'/waypoints'
        def post(url,**data):
            return self.client.post(url,headers=H,json=data)
        def add(lat,lon):
            return post(url,action='save',name=str(lat),description='',latitude=lat,longitude=lon,category_id='0')
        p=add(.00045,1).json()['items'][0]
        add(20,2)  # Only on a fictitious line across the segment break.
        b=self.post('import?name=close.gpx',GPX+b' ').json()['id']
        far=self.post('import?name=far.gpx',GPX.replace(b'lat="0"',b'lat="55"')).json()['id']
        target='/api/tracks/'+b+'/waypoints'
        candidates='/api/waypoints/'+p['id']+'/tracks'
        result=self.client.get(candidates).json()
        self.assertEqual(set(result['distances']),{a,b})
        self.assertAlmostEqual(result['distances'][b],50,delta=1)
        nearby=self.client.get(target).json()['nearby']
        self.assertEqual([x['id'] for x in nearby],[p['id']])
        self.assertEqual(nearby[0]['titles'],['Test'])
        duplicates=target+'/duplicates?lat=0.0005&lon=1'
        self.assertEqual(self.client.get(duplicates).json()[0]['id'],p['id'])
        link=dict(action='link',id=p['id'],version=p['version'])
        self.assertEqual(post('/api/tracks/'+far+'/waypoints',**link).status_code,409)
        self.assertEqual(post('/api/waypoints',**dict(p,action='save',previous=[a],tracks=[a,far])).status_code,409)
        initial=settings.read()
        for field,value in [('waypoint_radius','9'),('waypoint_radius','1001'),('waypoint_duplicate','101')]:
            with self.assertRaises(ValueError):
                settings.save(initial|{field:value})
        settings.save(initial|dict(waypoint_radius='10',waypoint_duplicate='0'))
        self.assertEqual(self.client.get(duplicates).json(),[])
        self.assertEqual(self.client.get(target).json()['nearby'],[])
        self.assertEqual(post(target,**link).status_code,409)
        self.assertEqual(set(self.client.get(candidates).json()['distances']),{a})
        settings.save(initial)
        result=post(target,**link).json()
        self.assertEqual(result['nearby'],[])
        self.assertEqual(result['counts'][p['id']],2)
        self.assertTrue(self.client.get(duplicates).json()[0]['linked'])
        self.assertEqual(post(target,**link).json()['counts'][p['id']],2)

    def test_waypoint_xml_text(self):
        from archive import core
        import xml.etree.ElementTree as ET
        key=self.load()['id']
        base='/api/tracks/'+key
        point=dict(action='save',name='Bank',description='Aussicht',latitude=0,longitude=1,category_id='0')
        for field,label in [('name','Name'),('description','Beschreibung'),('note','Notiz zum Besuch')]:
            response=self.client.post(base+'/waypoints',headers=H,json={**point,field:'a\x01b'})
            self.assertEqual(response.status_code,422)
            self.assertIn(f'„{label}“',response.json()['detail'])
        self.assertEqual(self.client.get(base+'/waypoints').json()['items'],[])
        self.client.post(base+'/waypoints',headers=H,json=point).raise_for_status()
        with core.db() as c:
            c.execute('UPDATE waypoints SET description=?',('a\x01b',))
        root=ET.fromstring(self.client.get(base+'/with-waypoints').content)
        self.assertEqual(root.findtext('{*}wpt/{*}desc'),'a�b')
        old=self.client.get(base+'/waypoints').json()['items'][0]
        self.assertEqual(old['description'],'a\x01b')
        response=self.client.post(base+'/waypoints',headers=H,json=dict(old,action='save',name='Neu'))
        self.assertEqual(response.status_code,422)
        self.assertIn('„Beschreibung“',response.json()['detail'])
        item=self.client.get('/api/waypoints').json()['items'][0]
        response=self.client.post('/api/waypoints',headers=H,json=dict(item,action='save',previous=item['tracks']))
        self.assertEqual(response.status_code,422)
        self.assertIn('„Beschreibung“',response.json()['detail'])
        self.assertEqual(self.client.get(base+'/waypoints').json()['items'][0],old)
        self.client.post(base+'/waypoints',headers=H,json=dict(old,action='save',description='Korrigiert')).raise_for_status()
        self.assertEqual(self.client.get(base+'/waypoints').json()['items'][0]['description'],'Korrigiert')
        settings=self.client.get('/api/settings').json()
        settings['waypoint_categories']['items'][0]['name']='a\x01b'
        response=self.client.put('/api/settings',headers=H,json=settings)
        self.assertEqual(response.status_code,422)
        self.assertIn('„Name der Wegpunktkategorie“',response.json()['detail'])

    def test_library_and_selected_export(self):
        from zipfile import ZipFile
        from io import BytesIO
        from xml.etree import ElementTree as ET
        a=self.load()['id']
        raw=GPX.replace(b'<trk>',b'<wpt lat="3" lon="4"/><trk>')
        b=self.post('import?name=Test.gpx',raw).json()['id']
        self.post('import?name=extra.gpx',GPX+b' ')
        url='/api/tracks/'+a+'/waypoints'
        point=dict(action='save',name='A & B',description='Blick <Tal>',latitude=0,longitude=1,category_id='0')
        self.client.post(url,headers=H,json=point).raise_for_status()
        p=self.client.get('/api/waypoints').json()['items'][0]
        self.assertEqual(p['tracks'],[a])
        def update(p,**changes):
            return self.client.post('/api/waypoints',headers=H,json={**p,'previous':p['tracks'],'action':'save',**changes})
        self.assertEqual(update(p,tracks=[]).status_code,422)
        self.assertEqual(update(p,tracks=[b],latitude=100).status_code,422)
        self.assertEqual(self.client.get('/api/waypoints').json()['items'],[p])
        shared=update(p,tracks=[a,b]).json()['items'][0]
        self.assertEqual(update(p,action='remove').status_code,409)
        self.assertEqual(self.client.get(url).json()['counts'][p['id']],2)
        def export(ids,mode):
            return self.client.post('/api/export',headers=H,json=dict(ids=ids,mode=mode))
        self.assertEqual(export([], 'current').status_code,422)
        self.assertEqual(export([a,'gone'],'original').status_code,409)
        self.assertEqual(self.client.post('/api/export',json={}).status_code,403)
        with ZipFile(BytesIO(export([a,b],'original').content)) as z:
            self.assertEqual({z.read(n) for n in z.namelist()},{GPX,raw})
        with ZipFile(BytesIO(export([a,b],'waypoints').content)) as z:
            self.assertEqual(len(z.namelist()),2)
            roots=[ET.fromstring(z.read(n)) for n in z.namelist()]
            self.assertEqual(sorted(len(r.findall('{*}wpt')) for r in roots),[1,2])
            for root in roots:
                self.assertEqual(root[-2].tag,'{http://www.topografix.com/GPX/1/1}wpt')
                self.assertEqual(root[-2].findtext('{*}desc'),'Blick <Tal>')
                self.assertEqual(root[-2].findtext('{*}name'),'A & B')
                self.assertEqual(root[-2].findtext('{*}type'),'Wegpunkt')
        self.assertEqual(self.client.get('/api/tracks/'+b+'/original').content,raw)
        self.assertTrue(self.client.get('/api/tracks/'+a+'/with-waypoints').is_success)
        self.assertTrue(self.client.post(url,headers=H,json=dict(shared,action='remove')).is_success)
        self.assertEqual(update(shared,action='remove').status_code,409)
        remaining=self.client.get('/api/waypoints').json()['items'][0]
        self.assertEqual(remaining['tracks'],[b])
        self.assertEqual(update(remaining,action='remove').json()['items'],[])

    def test_delete_and_reimport(self):
        from archive import core, waypoints
        import sqlite3
        from pathlib import Path
        key=self.load()['id']
        url='/api/tracks/'+key
        point=dict(action='save',name='Turm',description='',latitude=51,longitude=9,category_id='0')
        shared=self.client.post(url+'/waypoints',headers=H,json=point).json()['items'][0]['id']
        private=self.client.post(url+'/waypoints',headers=H,json=dict(point,name='Bank')).json()['items']
        private=next(p['id'] for p in private if p['id']!=shared)
        other=self.post('import?name=Same.gpx',GPX.replace(b'lon="2"',b'lon="3"')).json()['id']
        with core.db() as c:
            c.execute('INSERT INTO track_waypoints(track_id,waypoint_id) VALUES (?,?)',(other,shared))
        self.client.get('/api/overview')
        self.assertEqual(self.client.delete(url+'?revision=0').status_code,403)
        self.assertEqual(self.client.delete(url+'?revision=99',headers=H).status_code,409)
        # A pre-1.3.0 backup without deletion markers must remain compatible.
        legacy=Path(os.environ['GPX_DATA'])/'pre13.sqlite'
        legacy.write_bytes(self.client.get('/api/backup').content)
        with sqlite3.connect(legacy) as c:
            unversion(c)
            c.execute('DROP TABLE deleted_tracks')
            c.execute("DELETE FROM parameter WHERE name IN ('waypoint_radius','waypoint_duplicate')")
        self.assertTrue(self.post('backup/check',legacy.read_bytes()).json()['token'])
        self.assertEqual(self.client.delete(url+'?revision=0',headers=H).status_code,200)
        self.assertEqual(self.client.delete(url+'?revision=0',headers=H).status_code,404)
        self.assertEqual(self.client.get(url+'/original').status_code,404)
        self.assertEqual(self.client.get(url+'/geometry').status_code,404)
        self.assertNotIn(key,self.client.get('/api/overview').json())
        self.assertEqual([t['id'] for t in self.client.get('/api/tracks').json()],[other])
        with core.db() as c:
            for table,column in core.TRACK_CHILDREN.items():
                self.assertIsNone(c.execute(f'SELECT 1 FROM {table} WHERE {column}=?',(key,)).fetchone(),table)
            self.assertIsNone(c.execute('SELECT 1 FROM waypoints WHERE id=?',(private,)).fetchone())
            self.assertEqual(waypoints.points(c,other)[0]['id'],shared)
            self.assertIsNotNone(c.execute('SELECT 1 FROM deleted_tracks WHERE id=?',(key,)).fetchone())
        self.assertEqual(self.post('import?name=Renamed.gpx',GPX).json(),{'status':'zuvor gelöscht','id':key})
        snapshot=self.client.get('/api/backup').content
        self.assertEqual(self.post('import?name=Renamed.gpx&reimport=true',GPX).json(),{'status':'importiert','id':key})
        self.assertEqual(self.client.get(url+'/waypoints').json()['items'],[])
        with core.db() as c:
            self.assertIsNone(c.execute('SELECT 1 FROM deleted_tracks WHERE id=?',(key,)).fetchone())
        token=self.post('backup/check',snapshot).json()['token']
        self.assertTrue(token)
        self.assertEqual(self.client.post('/api/backup/restore',headers=H,json=dict(token=token,confirm='ERSETZEN')).status_code,200)
        self.assertEqual(self.post('import?name=Renamed.gpx',GPX).json(),{'status':'zuvor gelöscht','id':key})
        # Restoring a legacy backup replaces rather than merges the deletion list.
        token=self.post('backup/check',legacy.read_bytes()).json()['token']
        self.assertTrue(token)
        self.assertEqual(self.client.post('/api/backup/restore',headers=H,json=dict(token=token,confirm='ERSETZEN')).status_code,200)
        self.assertEqual(self.post('import?name=Renamed.gpx',GPX).json(),{'status':'bereits vorhanden','id':key})

    def test_roundtrip(self):
        t=self.load()
        self.assertAlmostEqual(t['km'],222.39,places=1)
        self.assertEqual(self.post('import?name=Other.gpx',GPX).json(),{'status':'bereits vorhanden','id':t['id']})
        self.assertEqual(self.client.get('/api/tracks/'+t['id']+'/original').content,GPX)
        self.assertEqual(len(self.client.get('/api/tracks?lat=0&lon=1&radius=1').json()),1)
        self.assertEqual(self.client.get('/api/tracks?lat=20&lon=2&radius=1').json(),[])
    def test_invalid(self):
        for raw in [b'<gpx/>',GPX.replace(b'lat="0"',b'lat="nan"'),b'<!DOCTYPE gpx>'+GPX]:
            self.assertEqual(self.post('import?name=x.gpx',raw).status_code,422)
        self.assertEqual(self.client.post('/api/import?name=x.gpx',content=GPX).status_code,403)
    def test_place_search(self):
        hits=[dict(name='Grebenstein, Hessen',lat=51.45,lon=9.41)]
        with patch('archive.places.download',return_value=hits) as fetch:
            self.assertEqual(self.post('places?q=Grebenstein',b'').json(),hits)
            self.assertEqual(self.post('places?q=GREBENSTEIN',b'').json(),hits)
            self.assertEqual(self.post('places?q=Kassel',b'').status_code,429)
            fetch.assert_called_once()

    def test_upstream_pause_survives_new_request(self):
        from urllib.error import HTTPError
        from archive import places
        with patch('archive.places.download',side_effect=HTTPError('url',429,'wait',{'Retry-After':'120'},None)) as fetch:
            self.assertEqual(self.post('places?q=Grebenstein',b'').status_code,503)
            core.init()
            self.assertEqual(self.post('places?q=Kassel',b'').status_code,429)
            fetch.assert_called_once()

    def test_settings_migration_validation_and_restart(self):
        import json
        from archive import settings
        from archive.core import db
        url='/api/settings'
        initial=self.client.get(url).json()
        self.assertEqual(initial['geocoder'],'https://example.test/search')
        with db() as c:
            c.execute("DELETE FROM parameter WHERE name IN ('tiles_enabled','basemaps')")
            c.executemany("INSERT INTO parameter VALUES (?,?)", [
                ('tiles','https://tiles.test/{z}/{x}/{y}.png'), ('attribution','Quelle')])
        settings.init()
        migrated=self.client.get(url).json()
        self.assertEqual(migrated['tiles_enabled'],'1')
        sources=json.loads(migrated['basemaps'])
        self.assertEqual([p['id'] for p in sources],['legacy','osm','topo'])
        self.assertEqual(sources[0]['url'],'https://tiles.test/{z}/{x}/{y}.png')
        self.assertEqual(sources[0]['credit'],'Quelle')
        self.assertNotIn('tiles',migrated)
        self.assertNotIn('attribution',migrated)
        with db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM parameter WHERE name IN ('tiles','attribution')").fetchone()[0],0)
        changed=dict(migrated,tiles_enabled='0',geocoder='',radius='25',interval='5')
        self.assertEqual(self.client.put(url,json=changed).status_code,403)
        self.assertEqual(self.client.put(url,json=changed,headers=H).json(),changed)
        settings.init()
        self.assertEqual(self.post('places?q=Kassel',b'').status_code,503)
        for invalid in [dict(tiles_enabled='2'),dict(radius='0'),dict(interval='0.5'),
                        dict(basemaps=''),dict(basemaps=json.dumps([dict(sources[0],url='https://tiles.test/')])),
                        dict(geocoder='file:///abc'),dict(basemaps=json.dumps([dict(sources[0],credit='')])),
                        dict(tiles='https://tiles.test/'),dict(attribution=''),dict(extra='x')]:
            self.assertEqual(self.client.put(url,json=changed|invalid,headers=H).status_code,422)
        self.assertEqual(self.client.get(url).json(),changed)

    def test_legacy_basemap_backup_and_existing_configuration(self):
        import json
        import sqlite3
        from pathlib import Path
        from archive import settings, basemaps
        from archive.core import db
        path=Path(os.environ['GPX_DATA'])/'legacy-maps.sqlite'
        snapshot=self.client.get('/api/backup').content
        cases=[
            (None, 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', 'Alte Quelle', ['osm','topo']),
            ('', 'https://tiles.test/{z}/{x}/{y}.png', 'Quelle', ['legacy','osm','topo']),
            (None, '', '', []),
            (None, 'https://a.tile.opentopomap.org/{z}/{x}/{y}.png', 'Alte Topo-Quelle', ['topo','osm']),
            ('[]', 'invalid obsolete address', '', []),
            (json.dumps([basemaps.LEGACY_PRESETS[1]]), 'invalid obsolete address', '', ['topo'])
        ]
        for raw, tiles, credit, ids in cases:
            with self.subTest(raw=raw,tiles=tiles):
                path.write_bytes(snapshot)
                with sqlite3.connect(path) as old:
                    old.execute("DELETE FROM parameter WHERE name='basemaps'")
                    if raw is not None:
                        old.execute("INSERT INTO parameter VALUES ('basemaps',?)",(raw,))
                    old.execute("UPDATE parameter SET wert='0' WHERE name='tiles_enabled'")
                    old.executemany("INSERT INTO parameter VALUES (?,?)",[('tiles',tiles),('attribution',credit)])
                check=self.post('backup/check',path.read_bytes())
                self.assertEqual(check.status_code,200,check.text)
                res=self.client.post('/api/backup/restore',headers=H,json=dict(token=check.json()['token'],confirm='ERSETZEN'))
                self.assertEqual(res.status_code,200,res.text)
                result=self.client.get('/api/settings').json()
                self.assertEqual(result['tiles_enabled'],'0')
                self.assertEqual([p['id'] for p in json.loads(result['basemaps'])],ids)
                if raw:
                    self.assertEqual(result['basemaps'],raw)
                elif ids:
                    self.assertEqual(json.loads(result['basemaps'])[0]['credit'],credit)
                with db() as c:
                    self.assertEqual(c.execute("SELECT COUNT(*) FROM parameter WHERE name IN ('tiles','attribution')").fetchone()[0],0)
                # An older branch may recreate the obsolete rows. They must never
                # override the migrated list, even if it is explicitly empty.
                with db() as c:
                    c.executemany("INSERT INTO parameter VALUES (?,?)",[('tiles','invalid obsolete address'),('attribution','')])
                settings.init()
                self.assertEqual(self.client.get('/api/settings').json(),result)
                with db() as c:
                    self.assertEqual(c.execute("SELECT COUNT(*) FROM parameter WHERE name IN ('tiles','attribution')").fetchone()[0],0)

    def test_disabled_services_keep_inactive_urls(self):
        from archive import settings
        settings.save(dict(settings.read(),overpass=settings.MAIN))
        settings.save(dict(settings.public(),overpass='',geocoder=''))
        settings.init()
        self.assertEqual(settings.public()['saved_urls']['overpass'],settings.MAIN)
        self.assertEqual(settings.public()['saved_urls']['geocoder'],'https://example.test/search')
        self.assertFalse(settings.read()['overpass'] or settings.read()['geocoder'])
        self.assertNotIn('saved_urls',settings.read())
        with self.assertRaises(ValueError):
            settings.save(dict(settings.read(),saved_urls={'geocoder':'file:///abc'}))

    def test_provider_change_and_limits(self):
        data=self.client.get('/api/settings').json()
        data.update(geocoder='https://other.test/search',interval='10')
        self.client.put('/api/settings',json=data,headers=H)
        with patch('archive.places.download',return_value=[]) as fetch, patch('archive.places.time.time',return_value=100):
            self.assertEqual(self.post('places?q=Kassel',b'').json(),[])
            fetch.assert_called_once_with(data['geocoder'],'Kassel')
            self.assertEqual(self.post('places?q=Berlin',b'').status_code,429)
        with patch('archive.places.socket.getaddrinfo',return_value=[(2,1,6,'',('127.0.0.1',443))]):
            self.assertEqual(self.post('places?q=Berlin',b'').status_code,502)

    def test_overview_keeps_segments_and_detail(self):
        t=self.load()
        pts=b''.join(b'<trkpt lat="3" lon="0.%04d"/>' % i for i in range(1000))
        self.post('import?name=long.gpx',GPX.replace(b'<trkpt lat="40" lon="2"/>',pts))
        previews=self.client.get('/api/overview').json()
        self.assertEqual(previews.pop(t['id']),[[[0,0],[0,2]],[[40,2]]])
        key,segments=previews.popitem()
        self.assertLess(len(segments[1]),250)
        detail=self.client.get('/api/tracks/'+key+'/geometry').json()
        self.assertEqual(len(detail[1]),1000)
        self.assertEqual(segments[1][::len(segments[1])-1],[detail[1][0],detail[1][-1]])
        with patch('archive.overview.simplify',side_effect=AssertionError):
            self.assertEqual(self.client.get('/api/overview').json()[key],segments)

    def test_backup_download_and_isolated_check(self):
        t=self.load()
        route='/api/tracks/'+t['id']
        self.assertEqual(self.client.put(route,headers=H,json={'meta':{'Tags':'Wald'},'revision':0}).status_code,200)
        snapshot=self.client.get('/api/backup')
        self.assertEqual(snapshot.status_code,200)
        self.assertIn('.sqlite',snapshot.headers['content-disposition'])
        self.assertEqual(self.client.put(route,headers=H,json={'meta':{'Tags':'See'},'revision':1}).status_code,200)
        restored=self.post('backup/check',snapshot.content)
        self.assertEqual(restored.status_code,200)
        self.assertEqual(restored.json()['tracks'],1)
        self.assertEqual(restored.json()['examples'][0]['metadata'],{'Tags':'Wald'})
        self.assertEqual(self.client.get('/api/tracks').json()[0]['meta'],{'Tags':'See'})
        self.assertEqual(self.client.get(route+'/original').content,GPX)

    def test_backup_check_rejects_invalid_and_modified_original(self):
        from archive.core import db
        self.assertEqual(self.post('backup/check',b'broken').status_code,422)
        t=self.load()
        with db() as c:
            c.execute('UPDATE tracks SET original=? WHERE id=?',(GPX+b' ',t['id']))
        snapshot=self.client.get('/api/backup')
        self.assertEqual(snapshot.status_code,200) # SQLite structure is sound; application data is not.
        self.assertEqual(self.post('backup/check',snapshot.content).status_code,422)


    def test_elevation_settings_and_original(self):
        points=''.join(f'<trkpt lat="0" lon="{i/100000}"><ele>{v}</ele></trkpt>'
                       for i,v in enumerate([100,110,100,110,100]))
        raw=f'<gpx><trk><trkseg>{points}</trkseg></trk></gpx>'.encode()
        self.post('import?name=noise.gpx',raw)
        url='/api/tracks/'+self.client.get('/api/tracks').json()[0]['id']
        data=self.client.get(url+'/elevation').json()
        self.assertEqual((data['enabled'],data['window'],data['threshold']),(True,50,3))
        self.assertEqual(data['comparison']['up'],20)
        self.assertLess(data['up'],10)
        values=self.client.get('/api/settings').json()
        for field,bad in [('elevation_enabled','2'),('elevation_window','0'),('elevation_threshold','-1')]:
            self.assertEqual(self.client.put('/api/settings',headers=H,json=values|{field:bad}).status_code,422)
        values.update(elevation_enabled='0',elevation_window='70',elevation_threshold='8')
        self.assertEqual(self.client.put('/api/settings',headers=H,json=values).status_code,200)
        result=self.client.get(url+'/elevation').json()
        self.assertEqual((result['up'],result['down'],result['window'],result['threshold']),(20,20,70,8))
        self.assertEqual(self.client.get(url+'/original').content,raw)

    def test_spike_correction_preserves_gpx_download(self):
        points = ''.join(f'<trkpt lat="0" lon="{i/10000}"><ele>{z}</ele></trkpt>'
                         for i,z in enumerate([200,350,200]))
        raw = f'<gpx><trk><trkseg>{points}</trkseg></trk></gpx>'.encode()
        self.post('import?name=spike.gpx',raw)
        url = '/api/tracks/'+self.client.get('/api/tracks').json()[0]['id']
        data = self.client.get(url+'/elevation').json()
        self.assertEqual(data['extrema']['excluded'],1)
        self.assertEqual((data['up'],data['down']),(0,0))
        self.assertEqual(data['comparison']['high'],350)
        self.assertEqual(self.client.get(url+'/original').content,raw)

    def test_elevation_direction_and_spacing(self):
        from archive.elevation import summary,smooth
        run=list(enumerate([100,101,102,103,104,105,104,106,107,108,109,110,107,106]))
        values=summary([run],3)
        self.assertEqual((values['up'],values['down']),(10,4))
        self.assertEqual(summary([run],0)['up'],11)
        # Additional points on a straight slope must not bias the average.
        sparse=[(0,0),(.05,50),(.1,100)]
        dense=[(0,0),(.04,40),(.04,40),(.045,45),(.05,50),(.1,100)]
        self.assertAlmostEqual(smooth(sparse,50)[1][1],smooth(dense,50)[4][1])
        self.assertEqual(smooth([(0,3),(0,5),(0,7)],50),[(0,3),(0,5),(0,7)])

    def test_profile_preserves_gaps(self):
        track=self.load()
        self.assertIsNone(self.client.get('/api/tracks/'+track['id']+'/elevation').json())
        points=''.join(f'<trkpt lat="0" lon="{i}"><ele>{v}</ele></trkpt>'
                       for i,v in enumerate([100,110,'nan',200,190]))
        raw=('<gpx><trk><trkseg>'+points+'</trkseg><trkseg><trkpt lat="30" lon="0">'
             '<ele>500</ele></trkpt></trkseg></trk></gpx>').encode()
        self.post('import?name=hill.gpx',raw)
        t=self.client.get('/api/tracks?q=hill').json()[0]
        data=self.client.get('/api/tracks/'+t['id']+'/elevation').json()
        self.assertAlmostEqual(data['km'],t['km'])
        self.assertEqual([len(s) for s in data['runs']],[2,2,1])
        self.assertEqual((data['up'],data['down'],data['missing']),(10,10,1))

    @patch('archive.places.request_json')
    def test_locality_cache_and_search(self,fetch):
        from archive import locations, settings
        self.load()
        locations.step()
        fetch.assert_not_called()
        with self.assertRaises(ValueError):
            settings.save(settings.read()|{'reverse':'https://nominatim.openstreetmap.org/reverse'})
        settings.save(settings.read()|{'reverse':'https://example.test/reverse'})
        fetch.return_value={'address':{'village':'Dorf','state':'Hessen','country':'Deutschland'}}
        with patch('time.time',return_value=100):
            locations.step()
            locations.step()
            self.assertEqual(self.post('places?q=Kassel',b'').status_code,429)
        self.post('import?name=other.gpx',GPX.replace(b'Test',b'Other'))
        with patch('time.time',return_value=110):
            locations.step()
        with patch('time.time',return_value=120):
            locations.step()
        self.assertEqual(fetch.call_count,2)
        tracks=self.client.get('/api/tracks?q=hessen').json()
        self.assertEqual(len(tracks),2)
        self.assertEqual(tracks[0]['destination'],'Dorf, Hessen, Deutschland')

    @patch('archive.places.request_json')
    def test_reverse_pause(self,fetch):
        from urllib.error import HTTPError
        from archive import locations, settings
        self.load()
        settings.save(settings.read()|{'reverse':'https://example.test/reverse'})
        fetch.side_effect=HTTPError('url',429,'wait',{'Retry-After':'120'},None)
        with patch('time.time',return_value=100):
            locations.step()
            core.init()
        with patch('time.time',return_value=150):
            locations.step()
            self.assertEqual(locations.status()['wait'],70)
        fetch.assert_called_once()

    def configure_maps(self, **changes):
        config=self.client.get('/api/settings').json()
        config.update(provider='maps_co',api_key='test-secret-123',**config['maps_endpoints'])
        config.update(changes)
        return self.client.put('/api/settings',headers=H,json=config)

    def test_key_lifecycle_and_backup(self):
        from archive import providers
        self.assertEqual(self.configure_maps(api_key='').status_code,422)
        self.assertEqual(self.configure_maps(reverse='https://other.test/reverse').status_code,422)
        self.assertFalse(providers.key_path().exists())
        result=self.configure_maps()
        self.assertTrue(result.json()['key_saved'])
        self.assertEqual(providers.key_path().stat().st_mode & 0o777,0o600)
        for response in (result,self.client.get('/api/settings'),self.client.get('/api/backup')):
            self.assertNotIn(b'test-secret-123',response.content)
        self.configure_maps(api_key='',radius='30')
        self.assertEqual(providers.get_key(),'test-secret-123')
        self.configure_maps(api_key='new-key')
        self.assertEqual(providers.get_key(),'new-key')
        self.configure_maps(api_key='',remove_key=True,geocoder='',reverse='')
        self.assertFalse(providers.key_path().exists())

    @patch('archive.places.PublicHTTPS')
    def test_authorization_and_host_binding(self,https):
        from archive import locations, places, settings
        self.configure_maps()
        response=https.return_value.getresponse.return_value.__enter__.return_value
        response.status=200
        response.read.return_value=b'[{"display_name":"Kassel","lat":"51","lon":"9"}]'
        with patch('time.time',return_value=100):
            self.assertEqual(self.post('places?q=Kassel',b'').json()[0]['name'],'Kassel')
        self.load()
        response.read.return_value=b'{"address":{"town":"Kassel"}}'
        with patch('time.time',return_value=110):
            locations.step()
        calls=https.return_value.request.call_args_list
        self.assertEqual([x.args[1].split('?')[0] for x in calls],['/search','/reverse'])
        for call in calls:
            self.assertNotIn('test-secret',call.args[1])
            self.assertEqual(call.kwargs['headers']['Authorization'],'Bearer test-secret-123')
        places.request_json('https://geocode.maps.co.other.test/search',{})
        self.assertNotIn('Authorization',calls[-1].kwargs['headers'])
        settings.save(settings.read()|{'provider':'custom'})
        places.request_json('https://geocode.maps.co/search',{})
        self.assertNotIn('Authorization',calls[-1].kwargs['headers'])

    @patch('archive.places.PublicHTTPS')
    def test_invalid_key_pauses_background(self,https):
        from archive import locations
        self.configure_maps()
        self.load()
        response=https.return_value.getresponse.return_value.__enter__.return_value
        response.status=401
        with patch('time.time',return_value=100):
            locations.step()
        with patch('time.time',return_value=200):
            locations.step()
        self.assertEqual(https.call_count,1)
        self.assertTrue(locations.status()['blocked'])
        self.configure_maps(api_key='replacement')
        self.assertFalse(locations.status()['blocked'])

    def test_existing_labels_migrate_without_queries(self):
        from archive import locations, settings, core
        t=self.load()
        provider='https://example.test/reverse'
        settings.save(settings.read()|{'reverse':provider})
        with core.db() as c:
            unversion(c)
            c.execute('DROP TABLE locality')
            c.execute('CREATE TABLE locality(provider TEXT,point TEXT,label TEXT,failures INTEGER DEFAULT 0,PRIMARY KEY(provider,point))')
            c.execute("INSERT INTO track_ends VALUES (?, 'a','b')",(t['id'],))
            c.executemany('INSERT INTO locality(provider,point,label) VALUES (?,?,?)',
                          [(provider,'a','Dorf, Hessen, Deutschland'),(provider,'b','Hessen, Deutschland')])
        core.init()
        core.init()
        with patch('archive.places.request_json') as fetch:
            locations.step()
            data=self.client.get('/api/locations/tracks').json()[t['id']]
            fetch.assert_not_called()
        self.assertEqual(data['origin']['auto'],dict(town='Dorf',region='Hessen',country='Deutschland'))
        self.assertEqual(data['destination']['legacy'],'Hessen, Deutschland')
        self.assertEqual(data['destination']['auto'],{})

    @patch('archive.places.request_json')
    def test_roundtrip_corrections_are_per_track_and_end(self,fetch):
        from archive import settings, locations
        self.load()
        raw=GPX.replace(b'lat="40" lon="2"',b'lat="0" lon="0"')
        self.post('import?name=loop.gpx',raw)
        t=self.client.get('/api/tracks?q=loop').json()[0]
        self.assertEqual(t['locations']['origin']['state'],'Automatik aus')
        settings.save(settings.read()|{'reverse':'https://example.test/reverse'})
        route='/api/tracks/'+t['id']
        self.assertEqual(self.client.get('/api/locations/tracks').json()[t['id']]['origin']['state'],'In Bearbeitung')
        def save(edits,revision):
            return self.client.put(route,headers=H,json=dict(meta={},revision=revision,location_edits=edits))
        self.assertEqual(save({'origin':{'town':'Mein Ort'}},0).status_code,200)
        fetch.return_value={'address':{'town':'Gemeinde','country':'Deutschland'}}
        with patch('time.time',return_value=100):
            locations.step()
        with patch('time.time',return_value=200):
            locations.step()
        hits=self.client.get('/api/tracks?q=Mein%20Ort').json()
        self.assertEqual(len(hits),1)
        self.assertEqual(hits[0]['origin'],'Mein Ort, Deutschland')
        self.assertEqual(hits[0]['destination'],'Gemeinde, Deutschland')
        self.assertEqual(hits[0]['locations']['origin']['auto'],{'town':'Gemeinde','country':'Deutschland'})
        self.assertEqual(save({},0).status_code,409)
        self.assertEqual(save({'origin':{'lat':'23'}},1).status_code,422)
        self.assertEqual(save({},1).status_code,200)
        self.assertEqual(self.client.get('/api/tracks?q=Mein%20Ort').json(),[])
        self.assertEqual(self.client.get('/api/tracks?q=loop').json()[0]['origin'],'Gemeinde, Deutschland')

    def test_description_and_loop_migration(self):
        import threading
        from archive import core, settings
        raw=GPX.replace(b'<trk>', b'<metadata><desc>Fallback</desc></metadata><trk><desc>Tal &amp; Wald</desc>').replace(
            b'lat="40" lon="2"',b'lat="0" lon="0.0007"')
        self.post('import?name=hill.gpx',raw)
        t=self.client.get('/api/tracks?q=Tal').json()[0]
        self.assertNotIn('description',t)
        self.assertEqual(self.client.get('/api/tracks/'+t['id']+'/details').json()['description'],'Tal & Wald')
        self.assertTrue(t['loop'])
        self.assertAlmostEqual(t['gap_m'],77.84,places=1)
        with core.db() as c:
            c.execute('UPDATE tracks SET description=NULL,gap_m=NULL')
        self.assertEqual(core.backfill(threading.Event()),1)
        self.assertEqual(core.backfill(threading.Event()),0)
        settings.save(settings.read()|{'loop_m':'50'})
        updated=self.client.get('/api/tracks?q=Wald').json()[0]
        self.assertFalse(updated['loop'])
        self.assertEqual(updated['id'],t['id'])
        self.assertEqual(self.client.get('/api/tracks/'+t['id']+'/original').content,raw)
        self.post('import?name=valley.gpx',raw.replace(b'<desc>Tal &amp; Wald</desc>',b''))
        self.assertEqual(len(self.client.get('/api/tracks?q=Fallback').json()),1)

    def test_gpx_extra_api_and_legacy_backup(self):
        import sqlite3
        import threading
        from pathlib import Path
        from archive import core
        raw=GPX.replace(b'<trk>', b'<trk xmlns:om="urn:oruxmaps"><extensions><om:oruxmapsextensions>'
            b'<om:ext type="ICON">15</om:ext><om:ext type="TEXTO">Klarer Himmel\nTemperatur: 4 &#176;C</om:ext>'
            b'</om:oruxmapsextensions></extensions>')
        key=self.post('import?name=weather.gpx',raw).json()['id']
        self.assertNotIn('gpx_extra',self.client.get('/api/tracks').json()[0])
        track=self.client.get('/api/tracks/'+key+'/details').json()
        self.assertEqual(track['gpx_extra'],'Klarer Himmel\nTemperatur: 4 °C')
        self.assertEqual(track['description'],'')
        self.assertEqual(self.client.put('/api/tracks/'+key,headers=H,json={
            'meta':{'Wetter':'Regen'},'revision':0}).status_code,200)
        legacy=Path(os.environ['GPX_DATA'])/'pre-extra.sqlite'
        legacy.write_bytes(self.client.get('/api/backup').content)
        with sqlite3.connect(legacy) as c:
            unversion(c)
            c.execute('ALTER TABLE tracks DROP COLUMN gpx_extra')
        check=self.post('backup/check',legacy.read_bytes()).json()
        self.assertTrue(check['token'])
        self.assertEqual(self.client.post('/api/backup/restore',headers=H,json={
            'token':check['token'],'confirm':'ERSETZEN'}).status_code,200)
        core.backfill(threading.Event())
        restored=self.client.get('/api/tracks').json()[0]
        self.assertEqual(self.client.get('/api/tracks/'+key+'/details').json()['gpx_extra'],track['gpx_extra'])
        self.assertEqual(restored['meta']['Wetter'],'Regen')
        self.assertEqual(self.client.get('/api/tracks/'+key+'/original').content,raw)

    def test_gpx_extra_restore_previous_extractor(self):
        import sqlite3
        import threading
        from pathlib import Path
        from archive import core
        raw=GPX.replace(b'<trk>', b'<wpt lat="0" lon="0" xmlns:om="urn:oruxmaps"><extensions>'
            b'<om:oruxmapsextensions><om:ext type="TEXTO">Wetter</om:ext>'
            b'</om:oruxmapsextensions></extensions></wpt><trk>')
        key=self.post('import?name=weather.gpx',raw).json()['id']
        self.assertEqual(self.client.get('/api/tracks/'+key+'/details').json()['gpx_extra'],'Wetter')
        legacy=Path(os.environ['GPX_DATA'])/'previous-extractor.sqlite'
        legacy.write_bytes(self.client.get('/api/backup').content)
        with sqlite3.connect(legacy) as c:
            c.execute("UPDATE tracks SET gpx_extra=''")
            c.execute("DELETE FROM parameter WHERE name='gpx_extra_version'")
        token=self.post('backup/check',legacy.read_bytes()).json()['token']
        self.assertTrue(token)
        self.client.post('/api/backup/restore',headers=H,json={'token':token,'confirm':'ERSETZEN'}).raise_for_status()
        core.backfill(threading.Event())
        self.assertEqual(self.client.get('/api/tracks/'+key+'/details').json()['gpx_extra'],'Wetter')
        self.assertEqual(self.client.get('/api/tracks/'+key+'/original').content,raw)

    def test_minimum_distance_and_order(self):
        self.load()
        self.post('import?name=near.gpx',GPX.replace(b'lat="0"',b'lat="0.009"'))
        hits=self.client.get('/api/tracks?lat=0.01&lon=1&radius=2').json()
        self.assertEqual([x['filename'] for x in hits],['near.gpx','Test.gpx'])
        self.assertAlmostEqual(hits[0]['distance_km'],0.111,places=3)
        self.assertAlmostEqual(hits[1]['distance_km'],1.112,places=3)
        self.assertNotIn('distance_km',self.client.get('/api/tracks').json()[0])
        self.assertEqual(self.client.get('/api/tracks?lat=20&lon=2&radius=10').json(),[])

    def test_event_history(self):
        from archive import events
        self.load()
        self.post('import?name=bad.gpx',b'not gpx')
        self.configure_maps()
        rows=self.client.get('/api/events?level=Fehler&area=Import').json()['items']
        self.assertEqual([e['resolved'] for e in rows],['bad.gpx'])
        self.assertNotIn('test-secret-123',self.client.get('/api/events').text)
        older=events.read(area='Import',before=rows[0]['id'])
        self.assertEqual(older['items'][0]['resolved'],'Test.gpx')
        self.assertEqual(len(events.read(area='Einstellungen')['items']),1)

    def test_bad_original_does_not_stop_migration(self):
        import threading
        from archive import core
        bad=self.load()
        self.post('import?name=good.gpx',GPX.replace(b'Test',b'Good'))
        with core.db() as c:
            c.execute('UPDATE tracks SET description=NULL')
            c.execute('UPDATE tracks SET original=? WHERE id=?',(b'broken',bad['id']))
        errors=[]
        self.assertEqual(core.backfill(threading.Event(),errors.append),1)
        self.assertEqual(errors,[bad['id']])

    @patch('archive.route.download')
    @patch('archive.places.request_json')
    def test_route_index_and_shared_area(self,fetch,download):
        from archive import core, locations, route, settings
        provider='https://example.test/reverse'
        params=settings.read()|dict(reverse=provider,route_places='1',overpass='https://osm.test/api')
        settings.save(params)
        raw=b'<gpx><trk><trkseg><trkpt lat="0.01" lon="0.01"/><trkpt lat="0.01" lon="0.03"/></trkseg></trk></gpx>'
        self.post('import?name=first.gpx',raw)
        self.post('import?name=second.gpx',raw.replace(b'<trk>',b'<trk><name>Test</name>'))
        download.return_value=route.extract({'elements':[
            dict(type='way',id=12,center=dict(lat=.011,lon=.02),tags=dict(name='Schlossberg',historic='castle')),
            dict(type='node',id=13,lat=.02,lon=.02,tags=dict(name='Zu weit',tourism='museum'))]})
        with core.db() as c:
            while route.prepare(c,params):
                pass
        for _ in range(4):
            with core.db() as c:
                route.process(c,params)
        download.assert_called_once()
        locations.fill_queue(provider)
        def mock(url,args):
            name='Mittelort' if args['zoom']==14 else 'Randort'
            return {'address':{'village':name,'country':'Testland'}}
        fetch.side_effect=mock
        for now in range(100,160,10):
            with patch('time.time',return_value=now):
                locations.step()
        self.assertEqual(fetch.call_count,4)
        for q in ['mittelORT','Schlossberg','Burg']:
            self.assertEqual(len(self.client.get('/api/tracks',params={'q':q}).json()),2)
        self.assertEqual(self.client.get('/api/tracks?q=Mittelort&lat=20&lon=2&radius=1').json(),[])
        track=self.client.get('/api/tracks').json()[0]
        data=self.client.get('/api/tracks/'+track['id']+'/route').json()
        self.assertEqual([x['name'] for x in data['towns']],['Randort','Mittelort','Randort'])
        self.assertEqual([x['name'] for x in data['pois']],['Schlossberg'])
        self.assertAlmostEqual(data['pois'][0]['meters'],111,delta=1)
        self.assertEqual(self.client.get('/api/route/status').json()['done'],2)
        options=settings.public()['categories']
        options['castle']['meters']=50
        settings.save(params|dict(categories=options,route_places='0'))
        self.assertEqual(self.client.get('/api/tracks?q=Schlossberg').json(),[])
        self.assertEqual(self.client.get('/api/tracks?q=Mittelort').json(),[])

    def test_category_filters_and_polygon(self):
        from archive import categories, route, settings
        options=settings.public()['categories']
        coords=[(.006,.01),(.006,.02),(.0005,.02),(.0005,.01),(.006,.01)]
        objects=route.extract({'elements':[
            dict(type='way',id=1,geometry=[dict(lat=a,lon=b) for a,b in coords],
                 tags=dict(name='Altes Haus',historic='building')),
            dict(type='node',id=2,lat=0,lon=.01,tags=dict(name='Eiche',denotation='natural_monument')),
            dict(type='node',id=3,lat=0,lon=.02,tags=dict(name='Stein',historic='memorial',memorial='stolperstein'))]})
        hits=route.match([[(0,0),(0,.03)]],objects,1000)
        self.assertEqual({p['code'] for p in categories.visible(hits,options)},
                         {'historic_building','natural_monument'})
        self.assertAlmostEqual(next(p['meters'] for p in hits if p['osm']=='way/1'),56,delta=1)
        options['stolperstein']['enabled']=True
        options['historic_building']['meters']=50
        settings.save(settings.read()|dict(categories=options))
        self.assertEqual({p['code'] for p in categories.visible(hits,settings.public()['categories'])},
                         {'natural_monument','stolperstein'})
        options['historic_building']['meters']=1001
        with self.assertRaises(ValueError):
            settings.save(settings.read()|dict(categories=options))

    @patch('archive.route.download')
    def test_split_area_and_budget(self,download):
        from archive import core, route, settings
        params=settings.read()|dict(overpass='https://osm.test/api')
        settings.save(params)
        self.post('import?name=first.gpx',b'<gpx><trk><trkseg><trkpt lat="0.01" lon="0.01"/><trkpt lat="0.01" lon="0.03"/></trkseg></trk></gpx>')
        download.side_effect=[route.Oversize(),[],[],[],[]]
        with core.db() as c:
            route.prepare(c,params)
        for t in (100,101,111,122,133,144,155):
            with core.db() as c, patch('time.time',return_value=t):
                route.process(c,params)
        key=self.client.get('/api/tracks').json()[0]['id']
        progress=self.client.get('/api/tracks/'+key+'/route').json()
        self.assertEqual((progress['areas_done'],progress['areas_total']),(4,4))
        self.assertEqual([x.args[1] for x in download.call_args_list],['0,0','0,0:0','0,0:1','0,0:2','0,0:3'])
        with core.db() as c:
            self.assertEqual(c.execute('SELECT requests FROM poi_usage').fetchone()[0],5)
            self.assertEqual(c.execute('SELECT complete FROM route_index').fetchone()[0],1)

    def small_track(self,n=0):
        raw=f'<gpx><trk><trkseg><trkpt lat="{n}.01" lon="0.01"/><trkpt lat="{n}.01" lon="0.03"/></trkseg></trk></gpx>'
        self.post(f'import?name=hill{n}.gpx',raw.encode())
        return next(t['id'] for t in self.client.get('/api/tracks').json() if t['filename']==f'hill{n}.gpx')

    @patch('archive.route.download',return_value=[])
    def test_auto_disabled_manual_allowed(self,fetch):
        from archive import core,route,settings,manual
        key=self.small_track()
        params=settings.read()|dict(overpass='https://osm.test/api',poi_auto='0')
        settings.save(params)
        with core.db() as c:
            route.prepare(c,params)
            route.process(c,params)
        fetch.assert_not_called()
        manual.enqueue(key,'pois')
        with core.db() as c:
            route.process(c,params)
        fetch.assert_called_once()
        self.assertEqual(self.client.get('/api/route/status').json()['done'],1)

    @patch('archive.route.download',return_value=[])
    def test_budget_reset_keeps_history_and_cached_work(self,fetch):
        from archive import core,route,settings
        self.small_track()
        self.small_track(1)
        params=settings.read()|dict(overpass='https://osm.test/api')
        settings.save(params)
        with core.db() as c:
            while route.prepare(c,params):
                pass
            c.execute("UPDATE poi_area SET data='[]' WHERE rowid=2")
            c.execute('INSERT INTO poi_usage VALUES (?,0,100)',(params['overpass'],))
        with patch('time.time',return_value=100):
            with core.db() as c:
                route.process(c,params)
            fetch.assert_not_called()
            self.assertEqual(self.client.get('/api/route/status').json()['done'],1)
            self.assertEqual(self.client.post('/api/pause/budget').status_code,403)
            self.assertEqual(self.post('pause/budget',b'').status_code,200)
            self.assertEqual(self.post('pause/budget',b'').status_code,409)
            with core.db() as c:
                route.process(c,params)
            data=self.client.get('/api/route/status').json()
            self.assertEqual((data['requests'],data['used'],data['success']),(101,1,1))

    @patch('archive.route.download')
    def test_timeout_retry_and_subdivision(self,fetch):
        from archive import core,route,settings,events
        self.small_track()
        params=settings.read()|dict(overpass='https://osm.test/api')
        settings.save(params)
        fetch.side_effect=TimeoutError('secret response')
        with core.db() as c:
            route.prepare(c,params)
        for t in (100,200):
            with patch('time.time',return_value=t),core.db() as c:
                route.process(c,params)
        core.init()
        with patch('time.time',return_value=3699),core.db() as c:
            route.process(c,params)
            status=self.client.get('/api/route/status').json()
            self.assertEqual((status['retrying'],status['waiting'],status['errors']),(1,1,1))
        fetch.assert_called_once()
        with patch('time.time',return_value=3701),core.db() as c:
            route.process(c,params)
            self.assertEqual(c.execute("SELECT count(*) FROM poi_area WHERE data IS NULL").fetchone()[0],4)
        self.assertNotIn('secret response',str(events.read(area='Strecke')))

    @patch('archive.route.download')
    def test_reset_respects_provider_deadline(self,fetch):
        from archive import core,route,settings,places
        from urllib.error import HTTPError
        self.small_track()
        params=settings.read()|dict(overpass='https://osm.test/api')
        settings.save(params)
        fetch.side_effect=HTTPError('url',429,'wait',{'Retry-After':'600'},None)
        with patch('time.time',return_value=100),core.db() as c:
            route.prepare(c,params)
            route.process(c,params)
            places.cooldown(params['geocoder'],300,10)
        with patch('time.time',return_value=120),core.db() as c:
            self.assertEqual(self.post('pause/pois',b'').status_code,200)
            self.assertEqual(self.post('pause/places',b'').status_code,200)
            route.process(c,params)
            self.assertEqual(route.budget(c,params['overpass'])['wait'],580)
            self.assertLess(c.execute('SELECT until FROM places_limit WHERE provider=?',(params['geocoder'],)).fetchone()[0],120)
        fetch.assert_called_once()

    def test_old_budget_and_failures_migrate(self):
        from archive import core,route,places,settings
        provider='https://osm.test/api'
        settings.save(settings.read()|dict(overpass=provider))
        with core.db() as c:
            unversion(c)
            c.executescript('''
                DROP TABLE places_limit;
                CREATE TABLE places_limit(provider TEXT PRIMARY KEY,until REAL NOT NULL);
                DROP TABLE poi_area;
                CREATE TABLE poi_area(provider TEXT,cell TEXT,data TEXT,failures INTEGER DEFAULT 0,
                    PRIMARY KEY(provider,cell));
            ''')
            c.execute('INSERT INTO places_limit VALUES (?,86401)',(provider,))
            c.execute('INSERT INTO poi_usage VALUES (?,0,100)',(provider,))
            c.execute("INSERT INTO poi_area VALUES (?,'0,0',NULL,3)",(provider,))
            c.execute("INSERT INTO poi_area VALUES (?,'0,1','[]',0)",(provider,))
        with patch('time.time',return_value=80000),core.db() as c:
            core.init()
            self.assertEqual(route.budget(c,provider)['wait'],6400)
            self.assertEqual(self.post('pause/budget',b'').status_code,200)
            self.assertEqual(route.budget(c,provider)['wait'],0)
            self.assertEqual(c.execute("SELECT retry_at FROM poi_area WHERE data IS NULL").fetchone()[0],80000)
            self.assertEqual(c.execute("SELECT data FROM poi_area WHERE cell='0,1'").fetchone()[0],'[]')

    @patch('archive.route.download')
    def test_partial_cache_search_and_completion(self,fetch):
        import json
        from archive import core,route,settings
        self.post('import?name=two.gpx',b'<gpx><trk><trkseg><trkpt lat="0.01" lon="0.01"/><trkpt lat="0.01" lon="0.13"/></trkseg></trk></gpx>')
        key=self.client.get('/api/tracks').json()[0]['id']
        params=settings.read()|dict(overpass='https://osm.test/api',poi_auto='0')
        settings.save(params)
        hit=dict(osm='node/3',name='Rabenburg',code='castle',category='Burg',lat=.01,lon=.02)
        with core.db() as c:
            route.prepare(c,params)
            c.execute("UPDATE poi_area SET data=? WHERE cell='0,0'",(json.dumps([hit]),))
            route.process(c,params)
        url='/api/tracks/'+key+'/route'
        data=self.client.get(url).json()
        self.assertEqual((data['areas_done'],data['areas_total'],data['state']),(1,2,route.PENDING))
        self.assertEqual(self.client.get('/api/route/status').json()['partial'],1)
        self.assertEqual(data['pois'][0]['name'],'Rabenburg')
        self.assertEqual(len(self.client.get('/api/tracks?q=Rabenburg').json()),1)
        core.init()
        with core.db() as c,patch('archive.route.match') as match:
            route.process(c,params)
            match.assert_not_called()
        fetch.assert_not_called()
        params['poi_auto']='1'
        settings.save(params)
        fetch.return_value=[hit]
        with core.db() as c:
            route.process(c,params)
        data=self.client.get(url).json()
        self.assertEqual((data['areas_done'],data['areas_total'],data['state']),(2,2,route.COMPLETE))
        self.assertEqual(len(data['pois']),1)

    @patch('archive.places.PublicHTTPS')
    def test_area_measurements(self,https):
        from archive import core,route,settings,events
        self.small_track()
        params=settings.read()|dict(overpass='https://osm.test/api',poi_log_all='1')
        settings.save(params)
        response=https.return_value.getresponse.return_value.__enter__.return_value
        response.status=200
        raw=b'{"elements":[],"private":"never log this"}'
        response.read.return_value=raw
        with core.db() as c:
            route.prepare(c,params)
            route.process(c,params)
        message=events.read(area='Strecke')['items'][0]['message']
        self.assertIn(f'{len(raw)} Byte',message)
        self.assertRegex(message,r'Overpass: [0-9]+[.][0-9]{2} s')
        self.assertNotIn('never log this',message)

    @patch('archive.route.download')
    def test_only_notable_successes_logged(self,download):
        from archive import core,route,settings,events
        provider='https://osm.test/api'
        settings.save(settings.read()|dict(overpass=provider))
        key=self.small_track()
        threshold=2*1024*1024
        def respond(url,cell,metrics):
            metrics['bytes']=size
            return []
        download.side_effect=respond
        for now,size,duration in [(100,threshold,10),(120,threshold+1,1),(140,100,11)]:
            with core.db() as c,patch('time.time',return_value=now),patch('archive.route.time.perf_counter',side_effect=[0,duration]):
                route.fetch_area(c,provider,key,'0,0',False)
        messages=[r['message'] for r in events.read(area='Strecke')['items']]
        self.assertEqual(len(messages),2)
        self.assertIn('11.00 s',messages[0])
        self.assertIn(f'{threshold+1} Byte',messages[1])
        with patch('time.time',return_value=150):
            self.assertEqual(self.client.get('/api/route/status').json()['success'],3)

    @patch('archive.places.PublicHTTPS')
    def test_overpass_200_html_keeps_manual_job_and_switches(self,https):
        from archive import core,route,settings,manual,events
        key=self.small_track()
        params=settings.read()|dict(overpass=settings.BACKUP,poi_switch_after='2')
        settings.save(params)
        with core.db() as c:
            route.prepare(c,params)
            c.execute('UPDATE poi_area SET failures=3')
        manual.enqueue(key,'pois')
        response=https.return_value.getresponse.return_value.__enter__.return_value
        response.status=200
        response.getheader.return_value=None
        html=b'<html>runtime error: open64: private-text Unix_Socket::7</html>'.ljust(634)
        response.read.side_effect=[html,html,b'{"elements":[]}']
        for now in (100,161):
            with core.db() as c,patch('time.time',return_value=now):
                route.process(c,params)
                self.assertEqual(tuple(c.execute('SELECT failures,retry_at FROM poi_area').fetchone()),(3,0))
                self.assertEqual(c.execute('SELECT status FROM track_refresh').fetchone()[0],'open')
        logs=str(events.read(area='Strecke'))
        self.assertIn('Datenbank nicht erreichbar',logs)
        self.assertIn('634 Byte',logs)
        self.assertNotIn('private-text',logs)
        with core.db() as c,patch('time.time',return_value=172):
            route.process(c,params)
            self.assertEqual(https.call_args.args[0],'overpass-api.de')
            self.assertEqual(c.execute('SELECT status FROM track_refresh').fetchone()[0],'done')

    @patch('archive.route.download')
    def test_shared_provider_failover_and_return(self,fetch):
        from archive import core,route,settings,manual
        from urllib.error import HTTPError
        key=self.small_track()
        params=settings.read()|dict(overpass=settings.MAIN,poi_daily='5')
        settings.save(params)
        with core.db() as c:
            route.prepare(c,params)
        fetch.side_effect=[HTTPError('url',502,'gateway',{},None) for _ in range(3)]+[
            [dict(osm='node/1',name='Rabenburg',code='castle',category='Burg',lat=.01,lon=.02)],[]]
        for now in (100,161,282):
            with core.db() as c,patch('time.time',return_value=now):
                route.process(c,params)
                self.assertEqual(c.execute('SELECT failures FROM poi_area').fetchone()[0],0)
        core.init()
        with core.db() as c,patch('time.time',return_value=285):
            route.process(c,params)
            self.assertEqual(fetch.call_count,3)
        with core.db() as c,patch('time.time',return_value=293):
            route.process(c,params)
            state=route.budget(c,settings.MAIN)
            self.assertEqual((state['used'],state['success'],state['errors']),(4,1,3))
            self.assertEqual([s['requests'] for s in state['servers']],[3,1])
            self.assertTrue(all(s['average'] is not None for s in state['servers']))
        self.assertEqual(fetch.call_args.args[0],settings.BACKUP)
        self.assertEqual(fetch.call_args.args[2]['timeout'],90)
        params['overpass']=settings.BACKUP
        settings.save(params)
        with core.db() as c:
            self.assertFalse(route.prepare(c,params))
            self.assertEqual(route.details(c,key,params)['pois'][0]['name'],'Rabenburg')
        manual.enqueue(key,'pois')
        params['overpass']=settings.MAIN
        settings.save(params)
        with core.db() as c,patch('time.time',return_value=530):
            route.process(c,params)
            self.assertEqual(fetch.call_args.args[0],settings.MAIN)
        manual.enqueue(key,'pois')
        with core.db() as c,patch('time.time',return_value=600):
            route.process(c,params)
            self.assertEqual(fetch.call_count,5)
            self.assertEqual(self.post('pause/budget',b'').status_code,200)
            state=route.budget(c,settings.MAIN)
            self.assertEqual((state['used'],state['requests']),(0,5))

    @patch('archive.route.download')
    def test_mirror_respects_retry_after_and_manual_selection(self,fetch):
        from archive import core,route,settings
        from urllib.error import HTTPError
        self.small_track()
        params=settings.read()|dict(overpass=settings.MAIN,poi_switch_after='1')
        settings.save(params)
        fetch.side_effect=HTTPError('url',502,'gateway',{'Retry-After':'600'},None)
        with core.db() as c,patch('time.time',return_value=100):
            route.prepare(c,params)
            route.process(c,params)
        params.update(overpass=settings.BACKUP,poi_failover='0')
        settings.save(params)
        with patch('time.time',return_value=200),core.db() as c:
            self.post('pause/pois',b'')
            route.process(c,params)
            self.assertEqual(fetch.call_count,1)
        fetch.side_effect=HTTPError('url',502,'gateway',{},None)
        for t in (701,715):
            with patch('time.time',return_value=t),core.db() as c:
                route.process(c,params)
        self.assertEqual(fetch.call_count,2)
        self.assertEqual(fetch.call_args.args[0],settings.BACKUP)

    def test_overpass_config_and_cache_migration(self):
        from archive import core,route,settings
        params=settings.public()|dict(overpass=settings.BACKUP)
        for key,bad in [('poi_timeout','0'),('poi_interval','9'),('poi_switch_after','8'),
                        ('poi_daily','-1'),('poi_failover','x')]:
            with self.assertRaises(ValueError):
                settings.save(params|{key:bad})
        settings.save(params)
        with core.db() as c:
            c.execute("INSERT INTO poi_area(provider,cell,data) VALUES (?,'0,0','[]')",(settings.MAIN,))
            c.execute("INSERT INTO poi_area(provider,cell,data) VALUES (?,'1,1','[]')",(settings.BACKUP,))
            c.execute('DROP TABLE extraction_errors')
            c.execute('PRAGMA user_version=2')
        core.init()
        core.init()
        with core.db() as c:
            self.assertEqual(dict(c.execute('SELECT cell,provider FROM poi_area')),
                             {'0,0':settings.MAIN,'1,1':settings.MAIN})

    def test_endpoint_after_intermediate(self):
        from archive import core, locations, route, settings
        params=settings.read()|dict(reverse='https://osm.test/api',route_places='1')
        settings.save(params)
        raw=b'<gpx><trk><trkseg><trkpt lat="0.01" lon="0.01"/><trkpt lat="0.01" lon="0.03"/></trkseg></trk></gpx>'
        self.post('import?name=first.gpx',raw)
        with core.db() as c:
            route.prepare(c,params)
            c.execute("UPDATE locality SET label='Dorf' WHERE zoom=14")
        self.post('import?name=second.gpx',raw.replace(b'lon="0.01"',b'lon="0.019"'))
        locations.fill_queue(params['reverse'])
        with core.db() as c:
            rows=c.execute("SELECT zoom,label FROM locality WHERE point='0.010,0.019'")
            self.assertEqual(dict(rows),{10:None,14:'Dorf'})

    def test_route_gaps_and_poi_order(self):
        from archive import route
        segments=[[(0,0),(0,.01)],[(0,.04),(0,.05)]]
        points=[dict(osm=str(i),lat=0,lon=v) for i,v in enumerate([.045,.025,.005,.006])]
        hits=route.match(segments,points+[points[0]],100)
        self.assertEqual([h['osm'] for h in hits],['2','3','0'])
        self.assertAlmostEqual(hits[-1]['km'],1.668,places=2)
        self.assertFalse(any(.01<pt[1]<.04 for _,_,pt in route.samples(segments,250)))
        with self.assertRaises(ValueError):
            route.extract({'remark':'timeout','elements':[]})

    @patch('archive.route.download')
    def test_area_throttling(self,fetch):
        from archive import core, route, settings
        from urllib.error import HTTPError
        self.load()
        params=settings.read()|dict(overpass='https://osm.test/api')
        settings.save(params)
        fetch.side_effect=HTTPError('url',429,'wait',{'Retry-After':'120'},None)
        with core.db() as c:
            route.prepare(c,params)
        for now in (100,200):
            with core.db() as c, patch('time.time',return_value=now):
                route.process(c,params)
        fetch.assert_called_once()
        self.assertEqual(self.client.post('/api/route/retry').status_code,403)

    @patch('archive.route.download')
    def test_area_budget_survives_restart(self,fetch):
        from archive import core, route, settings
        self.load()
        params=settings.read()|dict(overpass='https://osm.test/api')
        settings.save(params)
        with core.db() as c:
            route.prepare(c,params)
            c.execute('INSERT INTO poi_usage VALUES (?,0,100)',(params['overpass'],))
        core.init()
        with core.db() as c, patch('time.time',return_value=80000):
            route.process(c,params)
        fetch.assert_not_called()
        fetch.return_value=[]
        with core.db() as c, patch('time.time',return_value=86402):
            route.process(c,params)
        fetch.assert_called_once()

    @patch('archive.places.request_json')
    def test_reverse_backoff_across_points(self,fetch):
        import socket
        from archive import locations, settings, events
        self.load()
        settings.save(settings.read()|{'reverse':'https://example.test/reverse'})
        fetch.side_effect=[socket.gaierror('private text'),TimeoutError('private text'),
                           {'address':{'city':'Test'}}, {'error':'private text'}]
        for now,delay in [(100,60),(161,120),(220,61),(282,1),(285,60)]:
            with patch('time.time',return_value=now):
                locations.step()
                self.assertEqual(locations.status()['wait'],delay)
                core.init()
        rows=events.read(area='Ortszuordnung')['items']
        self.assertEqual(len(rows),3)
        self.assertIn('DNS',rows[-1]['message'])
        self.assertIn('Zeitüberschreitung',rows[1]['message'])
        self.assertIn('Fehler im JSON',rows[0]['message'])
        self.assertNotIn('private text',str(rows))

    @patch('archive.places.request_json')
    def test_reverse_no_match_is_not_an_outage(self,fetch):
        from archive import locations, settings, events
        t=self.load()
        settings.save(settings.read()|{'reverse':'https://example.test/reverse'})
        fetch.side_effect=[{'error':'Unable to geocode'}, {'address':{'city':'Test'}}]
        for now in [100,102,104]:
            with patch('time.time',return_value=now):
                locations.step()
        self.assertEqual(fetch.call_count,2)
        self.assertEqual(locations.status()['missing'],1)
        self.assertEqual(locations.status()['done'],1)
        self.assertEqual(events.read(area='Ortszuordnung')['items'],[])
        info=self.client.get('/api/locations/tracks').json()[t['id']]
        self.assertIn('Kein Ort gefunden',[e['state'] for e in info.values()])

    @patch('archive.places.request_json')
    def test_manual_places_ignore_cache_but_keep_edits(self,fetch):
        from archive import settings,locations,core
        track=self.load()
        url='/api/tracks/'+track['id']
        start=url+'/refresh/places'
        self.assertEqual(self.client.post(start).status_code,403)
        self.assertEqual(self.client.post(start,headers=H).status_code,422)
        params=settings.read()|dict(reverse='https://example.test/reverse')
        settings.save(params)
        locations.fill_queue(params['reverse'])
        with core.db() as c:
            c.execute("UPDATE locality SET town='Alt',label='Alt'")
        self.client.put(url,headers=H,json={'revision':0,'meta':{},'location_edits':{'origin':{'town':'Eigener Ort'}}})
        self.assertEqual(self.client.post(start,headers=H).json()['total'],2)
        self.assertEqual(self.client.post(start,headers=H).status_code,409)
        fetch.side_effect=[{'address':{'town':'Neu'}},TimeoutError()]
        for now in [100,100,103]:
            with patch('time.time',return_value=now):
                locations.step()
        self.assertEqual(fetch.call_count,2)
        result=self.client.get(url+'/route').json()['refresh']['places']
        self.assertEqual((result['pending'],result['errors']),(0,1))
        refreshed=self.client.get('/api/tracks').json()[0]
        self.assertEqual(refreshed['origin'],'Eigener Ort')
        self.assertEqual(refreshed['locations']['origin']['auto']['town'],'Neu')
        self.assertEqual(refreshed['destination'],'Alt')

    @patch('archive.route.download')
    def test_manual_area_refresh_and_pause(self,fetch):
        from archive import route,settings,core
        raw=b'<gpx><trk><trkseg><trkpt lat="0.01" lon="0.01"/><trkpt lat="0.01" lon="0.03"/></trkseg></trk></gpx>'
        self.post('import?name=hill.gpx',raw)
        key=self.client.get('/api/tracks').json()[0]['id']
        url='/api/tracks/'+key
        params=settings.read()|dict(overpass='https://example.test/api',reverse='https://example.test/reverse',route_places='1')
        settings.save(params)
        self.assertEqual(self.client.post(url+'/refresh/places',headers=H).json()['total'],4)
        with core.db() as c:
            route.prepare(c,params)
            c.execute("UPDATE poi_area SET data='[]'")
            route.process(c,params)
        fetch.side_effect=[[dict(osm='node/1',name='Museum',category='Museum',lat=.01,lon=.02)],TimeoutError()]
        for now in (100,103):
            self.assertEqual(self.client.post(url+'/refresh/pois',headers=H).json()['total'],1)
            with core.db() as c,patch('time.time',return_value=now):
                route.process(c,params)
        self.assertEqual(fetch.call_count,1)
        self.assertEqual(self.client.get(url+'/route').json()['refresh']['pois']['pending'],1)
        self.post('import?name=next.gpx',raw.replace(b'lon="0.03"',b'lon="0.04"'))
        import threading
        stop=threading.Event()
        with patch.object(stop,'wait',side_effect=lambda delay:stop.set()),patch('time.time',return_value=104):
            route.run(stop)
        with core.db() as c:
            self.assertEqual(c.execute('SELECT count(DISTINCT id) FROM route_sample').fetchone()[0],2)
        with core.db() as c,patch('time.time',return_value=112):
            route.process(c,params)
        result=self.client.get(url+'/route').json()
        self.assertEqual(result['refresh']['pois']['errors'],1)
        self.assertEqual(result['pois'][0]['name'],'Museum')
        settings.save(params|dict(overpass=''))
        self.assertNotIn('pois',self.client.get(url+'/route').json()['refresh'])
