"""Integration checks with per-test transactions and mocked remote payloads."""
import asyncio
import json
from contextlib import contextmanager, nullcontext
from datetime import datetime, timedelta
from unittest import TestCase
from unittest.mock import patch

from fastapi import FastAPI
from sqlalchemy import select, func
from app.api import imports as api
from app.collectors.trudvsem import ImportFailure
from app.database.connection import engine
from app.database.models import (
    collection_jobs as jobs, collection_runs as runs, parsable_job as sources,
    raw_vacancies as raw, vacancy_publications as pub, vacancies as v,
)
from app.repositories.vacancies import cards
from app.services import collection
from app.services.sources import Source, collect


class Collection(TestCase):
    def setUp(self):
        self.c = engine.connect()
        self.addCleanup(self.c.close)
        self.c.begin()
        self.c.execute(sources.update().values(active=False))
        self.c.execute(jobs.update().values(pending_key=None, scheduled=False))
        self.c.execute(sources.update().where(sources.c.url == 'https://opendata.trudvsem.ru').values(active=True))
        self.a = self.c.scalar(select(sources.c.id).where(sources.c.active))
        self.enterContext(patch.object(api, 'engine', self))
        self.enterContext(patch.object(collection, 'engine', self))
        self.fetch = self.enterContext(patch('app.services.sources.fetch_json'))
        self.source = Source(name='Fixture', endpoint='https://example.org/fixture', template='json',
            fields={k:k for k in ['id','title','url','company','employer_ref']})
        self.b = api.create(self.source)['id']
        self.one = {'id':'qa321', 'job-name':'  Developer  ', 'company':{'name':'QA'},
            'vac_url':'https://trudvsem.ru/jobs/qa321', 'employer_ref':'job-42', 'salary_min':100}
        self.two = dict(id='qa999', title='Developer', company='QA', employer_ref='job-42',
                        url='https://example.org/qa999')
        self.payload = {'status':200,'results':{'vacancies':[{'vacancy': self.one}]}}
        self.fetch.return_value = self.payload

    def connect(self):
        return nullcontext(self.c)

    @contextmanager
    def begin(self):
        with self.c.begin_nested():
            yield self.c

    def call(self, method, path, status, data=None):
        # Exercise the actual router with an isolated admin identity and no network.
        app = FastAPI()
        app.include_router(api.router, prefix="/api")
        app.dependency_overrides[api.current_user] = lambda: {"role": "admin"}
        messages = []

        async def receive():
            return dict(type='http.request', body=json.dumps(data).encode(), more_body=False)

        async def send(message):
            messages.append(message)

        scope = dict(type="http", path="/api/admin/"+path, method=method, query_string=b"",
                     headers=[(b"content-type", b"application/json")], scheme="http")
        asyncio.run(app(scope, receive, send))
        self.assertEqual(messages[0]['status'], status, messages)
        return json.loads(messages[-1]['body']) if messages[-1]['body'] else None

    def test_A12_A14_M07_M08_I08_I12_I20(self):
        self.assertEqual(self.call('POST','imports/trudvsem',200,{'query':'Python'}),dict(created=1,updated=0,skipped=0))
        self.one['salary_min'] = 250
        self.assertEqual(self.call('POST','imports/trudvsem',200,{'query':'Python'}),dict(created=0,updated=1,skipped=0))
        vid = self.c.scalar(select(v.c.id).where(v.c.source_url == self.one['vac_url']))
        record = self.c.execute(select(v).where(v.c.id==vid)).first()
        self.assertEqual((record.title,record.salary_min,record.salary_currency),('Developer',250,'RUB'))
        for status, expected in [('hidden','hidden'),('expired','active')]:
            self.c.execute(v.update().where(v.c.id==vid).values(status=status))
            collection.import_source(self.a)
            self.assertEqual(self.c.scalar(select(v.c.status).where(v.c.id==vid)),expected)
        self.fetch.return_value=[self.two]
        self.assertEqual(collection.import_source(self.b)['updated'],1)
        self.assertEqual(self.c.scalar(select(func.count()).select_from(pub).where(pub.c.vacancy_id==vid)),2)
        card = cards.where(v.c.id==vid)
        self.assertEqual(self.c.execute(card).first().source_url,self.one['vac_url'])
        self.c.execute(pub.update().where(pub.c.vacancy_id==vid,pub.c.source_id==self.a).values(active=False))
        selected = self.c.execute(card).first()
        self.assertEqual((selected.source_name,selected.source_url),('Fixture',self.two['url']))
        self.fetch.return_value=[dict(self.two,id='new',url='https://example.org/new',employer_ref=None)]
        self.assertEqual(collection.import_source(self.b)['created'],1)

    def test_A13_I11(self):
        self.fetch.return_value=[self.two]
        with patch('app.services.publications.bind_publication',side_effect=RuntimeError()), self.assertRaises(ImportFailure):
            collection.import_source(self.b)
        self.assertIsNone(self.c.scalar(select(v.c.id).where(v.c.source_url==self.two['url'])))
        self.assertTrue(self.c.scalar(select(raw.c.error).join(runs).where(runs.c.source_id==self.b)))
        self.fetch.return_value += [dict(self.two,title=''),dict(self.two,url='')]
        self.assertEqual(collection.import_source(self.b),dict(created=1,updated=0,skipped=2))
        reasons=self.c.scalar(select(runs.c.message).where(runs.c.source_id==self.b).order_by(runs.c.id.desc()))
        for key in ('название','ссылка'):
            self.assertIn(key,reasons)
        self.assertIsNone(self.c.scalar(select(v.c.salary_min).where(v.c.source_url==self.two['url'])))

    def test_A10_A11_M05_M06_I10(self):
        now=datetime(2026,1,1)
        html='<script type="application/ld+json">[{"@type":"JobPosting","title":"QA","url":"/1"},{"@type":"JobPosting","title":"IT","url":"/2"}]</script>'
        extra=api.create(Source(name='Disabled',endpoint='https://example.org/disabled',template='html'))['id']
        api.toggle(extra,api.State(active=False))
        self.c.execute(sources.update().where(sources.c.id==self.b).values(config=dict(self.source.config(),template="html")))
        for value in ([self.two],[],{}):
            self.fetch.return_value=value
            if isinstance(value,list):
                self.assertEqual(len(collect(self.source)[0]),len(value))
            else:
                with self.assertRaises(ImportFailure): collect(self.source)
        ident=self.call('POST','collection-runs',202,dict(source_ids=[self.b,self.a]))['id']
        self.assertEqual(ident,self.call('POST','collection-runs',202,dict(source_ids=[self.a,self.b]))['id'])
        api.run(api.Run(source_id=self.a))
        self.fetch.side_effect=[self.payload,html]
        self.assertEqual(collection.tick(now),ident)
        self.assertEqual(self.fetch.call_count,5)
        self.assertEqual(self.c.scalar(select(func.count()).select_from(runs).where(runs.c.job_id==ident)),2)
        self.assertEqual(self.c.scalar(select(func.sum(runs.c.created)).where(runs.c.job_id==ident)),3)
        self.fetch.side_effect=[self.payload,html]
        second=collection.tick(now+timedelta(days=1))
        self.assertNotEqual(second,ident)
        self.assertEqual(set(self.c.scalars(select(runs.c.source_id).where(runs.c.job_id==second))), {self.a,self.b})
        for day,error in enumerate(['timeout','HTTP 503'],2):
            expect=self.call('POST','collection-runs',202,dict(source_ids=[self.b,self.a]))['id']
            self.assertEqual(expect,self.call('POST','collection-runs',202,dict(source_ids=[self.a,self.b]))['id'])
            self.fetch.side_effect=[ImportFailure(error), html.replace('QA','Updated')]
            next_id=collection.tick(now+timedelta(days=day))
            self.assertEqual(next_id,expect)
            self.assertEqual(self.call('GET',f'collection-runs/{next_id}/errors',200)['items'][0]['message'],error)
            self.assertTrue(self.c.scalar(select(v.c.id).where(v.c.source_url==self.one['vac_url'])))
            self.assertEqual(self.c.scalar(select(runs.c.updated).where(runs.c.job_id==next_id,runs.c.source_id==self.b)),2)
            self.assertTrue(any(x['id']==next_id and x['status']=='partial' for x in self.call('GET','collection-runs',200)))

    def test_A10_poll_boundary(self):
        # Original sequence: polls 1s before the deadline and 4s after it.
        self.fetch.side_effect = lambda url: self.payload if 'trudvsem' in url else [self.two]
        start = datetime(2026, 12, 22, 14, 35, 57)
        first = collection.tick(start)
        self.assertIsNotNone(first)
        self.assertIsNone(collection.tick(start + timedelta(days=1, seconds=-7)))
        second = collection.tick(start + timedelta(days=1, seconds=-1))
        self.assertIsNotNone(second)
        self.assertNotEqual(first, second)
        self.assertIsNone(collection.tick(start + timedelta(days=1, seconds=4)))
        # Next cycle on the exact threshold, with no duplicate immediately after.
        last = self.c.scalar(select(jobs.c.queued_at).where(jobs.c.id == second))
        self.assertIsNotNone(collection.tick(last + collection.SCHEDULE_INTERVAL))
        self.assertIsNone(collection.tick(last + timedelta(days=1)))
        dates = self.c.scalars(select(jobs.c.queued_at).where(jobs.c.scheduled).order_by(jobs.c.id)).all()
        self.assertEqual(len(dates), 3)
        for previous, current in zip(dates, dates[1:]):
            self.assertLessEqual(current - previous, timedelta(days=1))
        self.assertEqual(self.fetch.call_count, 6)

    def test_I09(self):
        path = f'sources/{self.b}'
        self.call('PATCH',path,200,{'name':'Renamed'})
        self.fetch.return_value=[self.two]
        self.assertTrue(self.call('POST',path+'/check',200)['is_available'])
        self.assertTrue(any(r['name']=='Renamed' for r in self.call('GET','sources',200)))
        self.call('DELETE',path,204)
        sid = self.call('POST','sources',201,self.source.model_dump())['id']
        collection.import_source(sid)
        self.call('DELETE',f'sources/{sid}',409)
