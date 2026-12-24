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
        self.assertEqual({i['id'] for i in r['plan']['sat']},{'sno','deer','curl','kart'})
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
if __name__=='__main__':unittest.main()
