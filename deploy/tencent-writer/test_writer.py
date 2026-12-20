"""Test the write payload against an in-memory repository, never GitHub."""
import base64
import json
import unittest
from unittest.mock import patch
import writer


class OwnerTest(unittest.TestCase):
    def setUp(self):
        self.posts={}
        self.catalog={'selection':[],'topics':[{'id':'llm'},{'id':'quant'}],
                      'chapters':[{'id':'first','topic':'llm'}], 'drafts':{}}
        self.data=dict(topic='llm',chapter='first',headline='术语：精度',deck='测试摘要',
                       body='## 正文\n\n中文内容',file='2026-12-18-note-'+'a'*24+'.md')
        fake=patch.object(writer,'snapshot',return_value=('test-head',self.posts,self.catalog))
        fake.start()
        self.addCleanup(fake.stop)
        graph=patch.object(writer,'graphql',side_effect=self.commit)
        graph.start()
        self.addCleanup(graph.stop)

    def commit(self,query,variables):
        self.assertEqual(query,writer.mutation)
        obj=variables['input']
        self.assertEqual(obj['expectedHeadOid'],'test-head')
        self.assertEqual(obj['branch'],dict(repositoryNameWithOwner='kenyon01/blog-private',branchName='main'))
        changes=obj['fileChanges']['additions']
        self.assertEqual(len(changes),1)
        name=self.data['file']
        self.assertEqual(changes[0]['path'],'_posts/'+name)
        self.posts[name]={'object':dict(text=base64.b64decode(changes[0]['contents']).decode(),isTruncated=False)}
        self.meta,self.body=writer.parse(self.posts[name]['object'])
        return {'createCommitOnBranch':{'commit':{'oid':'mock-commit'}}}

    def test_distribution(self):
        name=self.data['file']
        self.posts[name]={'oid':'current'}
        data=dict(file=name,revision='test-head',github=True,confirmPublic=True)
        self.catalog.update(published=[dict(file=name,topic='quant',github=False)],selection=['keep.md'])
        with patch.object(writer,'reader_snapshot',return_value={}),self.assertRaises(writer.Problem):
            writer.route('distribution',data)
        with patch.object(writer,'reader_snapshot',return_value={'quant':{'posts':{name:{'sha':'current'}}}}), \
             patch.object(writer,'graphql') as submit:
            for bad in (dict(revision='old'),dict(file='unknown'),dict(confirmPublic=False),dict(github='true')):
                with self.assertRaises(writer.Problem):
                    writer.route('distribution',{**data,**bad})
            submit.assert_not_called()
            writer.route('distribution',data)
            change=submit.call_args.args[1]['input']['fileChanges']['additions'][0]
            self.assertEqual(change['path'],'github-pages.json')
            self.assertEqual(json.loads(base64.b64decode(change['contents'])),[name,'keep.md'])
            self.catalog['selection'].append(name)
            self.catalog['published'][0]['github']=True
            writer.route('distribution',dict(data,github=False))
            change=submit.call_args.args[1]['input']['fileChanges']['additions'][0]
            self.assertEqual(json.loads(base64.b64decode(change['contents'])),['keep.md'])

    def test_draft_publish_conflict(self):
        saved=writer.write(self.data,False)
        self.assertFalse(self.meta['published'])
        self.assertEqual(self.meta['visibility'],'private')
        self.assertEqual(self.body,self.data['body'])
        self.catalog['drafts'][saved['file']]=saved
        with self.assertRaises(writer.Problem):writer.write(self.data,True)
        with self.assertRaises(writer.Problem):writer.write(dict(self.data,sha='stale'),True)
        result=writer.write(dict(self.data,sha=saved['sha']),True)
        self.assertTrue(self.meta['published'])
        self.assertEqual(self.meta['visibility'],'public')
        self.assertEqual(result['file'],saved['file'])
        self.assertEqual(self.meta['chapter'],'first')

    def test_quant(self):
        with self.assertRaises(writer.Problem):writer.write(dict(self.data,topic='quant'),True)
        writer.write(dict(self.data,topic='quant',chapter=''),True)
        self.assertEqual(self.meta['topic'],'quant')
        self.assertNotIn('chapter',self.meta)

    def test_invalid(self):
        for override in (dict(file='../file.md'),dict(topic='missing'),dict(body=''),dict(deck='')):
            with self.assertRaises(writer.Problem):writer.write(dict(self.data,**override),True)
        self.assertEqual(self.posts,{})


if __name__=='__main__': unittest.main()
