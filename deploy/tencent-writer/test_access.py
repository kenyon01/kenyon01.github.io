import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import writer
import gates
import views


class AccessTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        policy=Path(tmp.name)/'locks.json'
        self.policy=policy
        fake=patch.object(gates,'STATE',policy)
        fake.start()
        self.addCleanup(fake.stop)
        self.password='test access only'
        self.records={'quant':gates.record(self.password),'llm':gates.record('different password')}
        policy.write_text(json.dumps(self.records))
        gates.grants.clear()
        gates.attempts.clear()
        fake=patch.object(writer,'reader_snapshot',return_value={
            k:dict(title=k,posts={k:dict(file=k,body='SECRET',title='Title',section=k)})
            for k in ['quant','llm']})
        fake.start()
        self.addCleanup(fake.stop)

    def test_password_policy(self):
        for value in ('123456','abc123','x'*128):
            self.assertEqual(writer.check_password(value),value)
        for value in ('12345','x'*129,' 123456','123456 ',None):
            with self.assertRaises(writer.Problem):
                writer.check_password(value)
        with patch.object(writer,'snapshot',return_value=(None,None,{'topics':[{'id':'quant'}]})), \
             patch.object(writer,'owner','unused',create=True), \
             patch.object(views,'rebuild',side_effect=lambda change:change(self.records)):
            writer.route('access',dict(topic='quant',password='123456'))
            self.policy.write_text(json.dumps(self.records))
            _,sid=writer.reader('unlock',dict(topic='quant',password='123456'),'')
            self.assertTrue(sid)

    def test_gate(self):
        for action in ('list','article','image'):
            with self.assertRaises(writer.Problem):
                writer.reader(action,dict(topic='llm',file='llm'),'')
        with self.assertRaises(writer.Problem):
            writer.reader('unlock',dict(topic='quant',password='incorrect'),'')
        _,sid=writer.reader('unlock',dict(topic='quant',password=self.password),'')
        result,_=writer.reader('article',dict(topic='quant',file='quant'),sid)
        self.assertEqual(result['body'],'SECRET')
        with self.assertRaises(writer.Problem):
            writer.reader('article',dict(topic='llm',file='llm'),sid)
        with self.assertRaises(writer.Problem):
            writer.reader('article',dict(topic='quant',file='llm'),sid)
        self.records['quant']=gates.record('changed password')
        self.policy.write_text(json.dumps(self.records))
        with self.assertRaises(writer.Problem):
            writer.reader('list',dict(topic='quant'),sid)
        self.policy.write_text('{}')
        for action in ('list','article','image'):
            for cookie in ('',sid):
                with self.assertRaises(writer.Problem):
                    writer.reader(action,dict(topic='quant',file='quant'),cookie)

    def test_quant_cannot_be_unlocked_permanently(self):
        with patch.object(writer,'snapshot',return_value=(None,None,{'topics':[{'id':'quant'}]})):
            with self.assertRaises(writer.Problem):
                writer.route('access',dict(topic='quant',remove=True))

    @unittest.skipUnless(views.SOURCE.is_dir(),'Tencent host test')
    def test_filtered_release(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            with patch.object(views,'ROOT',root),patch.object(views,'CURRENT',root/'current'):
                inventory={'quant':{'title':'量化','posts':{'test.md':dict(
                    file='test.md',title='TEST-QUANT-ONLY',deck='test',path='/blog/2026/12/18/test/',date='2026-12-18')}}}
                views.rebuild(fetch=lambda:inventory)
                site=root/'current/site'
                self.assertNotIn('TEST-QUANT-ONLY',(site/'press/index.json').read_text())
                self.assertNotIn('TEST-QUANT-ONLY',(site/'blog/index.html').read_text())
                path=site/'blog/2026/12/08/llm-model-precision-fp16-int8-int4/index.html'
                self.assertIn('data-article',path.read_text())
                views.rebuild(lambda records:records.update(self.records,robotics=gates.record(self.password)))
                self.assertNotIn('data-article',path.read_text())
                self.assertIn('nlearn.net/read/#llm',path.read_text())
                for file in ('press/index.json','blog/index.html','index.html','sitemap.xml','topics/llm/index.html'):
                    self.assertNotIn('llm-model-precision', (site/file).read_text())
                    self.assertNotIn('TEST-QUANT-ONLY',(site/file).read_text())
                with patch.object(views,'SOURCE',views.SOURCE.resolve()):
                    (root/'current/source').write_text('previous-commit')
                    views.rebuild(fetch=lambda:inventory)
                    self.assertNotIn('TEST-QUANT-ONLY',(site/'press/index.json').read_text())
                    self.assertNotIn('data-article',path.read_text())
                self.assertFalse((site/'article-media/foc-dq-rotating-frame.png').exists())
                self.assertIn('🔒',(site/'index.html').read_text())
                views.rebuild(lambda records:records.clear())
                self.assertIn('data-article',path.read_text())
                self.assertTrue((site/'article-media/foc-dq-rotating-frame.png').exists())
                self.assertIn('nlearn.net/read/#quant',(site/'quant/index.html').read_text())


if __name__=='__main__':
    unittest.main()
