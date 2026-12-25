import os, tempfile, unittest, copy
from pathlib import Path
import server
class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        server.DB=str(Path(self.temp.name)/'test.sqlite3')
        self.db=server.connect()
    def tearDown(self):
        self.db.close();self.temp.cleanup()
    def update(self,rev,p):return server.update(self.db,{"revision":rev,"plan":p})
    def test_merge_and_conflict(self):
        p=copy.deepcopy(server.DEFAULT);q=copy.deepcopy(p)
        p['sat'].append({'id':'curl','dur':75})
        q['sat'].append({'id':'kart','dur':60})
        self.assertEqual(self.update(0,p)[0],200)
        s,r=self.update(0,q);self.assertEqual(s,200)
        self.assertEqual({i['id'] for i in r['plan']['sat']},{'sno','davfood','deer','curl','kart'})
        p=copy.deepcopy(r['plan']);q=copy.deepcopy(p)
        p['sat'][0]['dur']=90;q['sat'][0]['dur']=120
        self.assertEqual(self.update(r['revision'],p)[0],200)
        self.assertEqual(self.update(r['revision'],q)[0],409)
        self.assertEqual(server.get(self.db)['plan']['sat'][0]['dur'],90)
    def test_delete_edit_conflict(self):
        p=copy.deepcopy(server.DEFAULT);q=copy.deepcopy(p)
        p['sat'].pop(0);q['sat'][0]['dur']=120
        self.assertEqual(self.update(0,p)[0],200)
        self.assertEqual(self.update(0,q)[0],409)
    def test_reject_unknown_fields(self):
        p=copy.deepcopy(server.DEFAULT);p['private']='x'
        self.assertEqual(self.update(0,p)[0],400)
    def test_restart(self):
        p=copy.deepcopy(server.DEFAULT);p['sun']=[]
        self.assertEqual(self.update(0,p)[0],200)
        with server.connect() as b:self.assertEqual(server.get(b)['plan'],p)
    def test_sunday_single_and_lunch(self):
        p=copy.deepcopy(server.DEFAULT);q=copy.deepcopy(p)
        p['sun']=[{'id':'curl','dur':75}];q['sun']=[{'id':'bowl','dur':60}]
        self.assertEqual(self.update(0,p)[0],200)
        self.assertEqual(self.update(0,q)[0],409)
        r=server.get(self.db);p=copy.deepcopy(r['plan']);p['times']['sun']['end']='15:00'
        self.assertEqual(self.update(r['revision'],p)[0],200)
        p['sun'].append({'id':'bowl','dur':60})
        self.assertEqual(self.update(r['revision']+1,p)[0],400)
    def test_generated_durations(self):
        p=copy.deepcopy(server.DEFAULT);q=copy.deepcopy(p)
        p['durations']={'sat:checkin':45};q['durations']={'sun:sauna':75}
        self.assertEqual(self.update(0,p)[0],200)
        s,r=self.update(0,q);self.assertEqual(s,200)
        self.assertEqual(r['plan']['durations'],{'sat:checkin':45,'sun:sauna':75})
        p=copy.deepcopy(r['plan']);q=copy.deepcopy(p)
        p['durations']['sat:checkin']=90;q['durations']['sat:checkin']=30
        self.assertEqual(self.update(r['revision'],p)[0],200)
        self.assertEqual(self.update(r['revision'],q)[0],409)
        old=copy.deepcopy(server.DEFAULT)
        old['sat'][0]['dur']=75
        s,r=self.update(0,old);self.assertEqual(s,200)
        self.assertEqual(r['plan']['durations']['sat:checkin'],90)
    def test_exact_checkin(self):
        p=copy.deepcopy(server.DEFAULT);p['times']['sat']['end']='18:00'
        self.assertEqual(self.update(0,p)[0],400)
if __name__=='__main__':unittest.main()
