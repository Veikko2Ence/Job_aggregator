"""One controlled worker tick for the disposable Playwright sources stack."""
import json
import os
import sys
from datetime import datetime, timedelta
from unittest.mock import patch

from sqlalchemy import select

from app.collectors.trudvsem import ImportFailure
from app.database.connection import engine
from app.database.models import vacancy_publications, vacancies
from app.services.collection import tick

if os.getenv('JOBAGG_QA') != '1':
    raise RuntimeError('Only run in a disposable QA database')

case = sys.argv[1]
start = datetime(2026, 12, 22, 14, 35, 57)
post = {'id': 'qa1', 'job-name': 'Разработчик Б1', 'vac_url': 'https://trudvsem.ru/jobs/qa1',
        'company': {'name':'Студия'}, 'salary_min': 100000 if case == 'initial' else 150000,
        'employer_ref': 'common'}
calls = []


def fetch(url, html=False):
    calls.append(url)
    if html:
        entry = {'@type': 'JobPosting', 'identifier':case, 'title':'Редактор ' + case, 'url':'/'+case}
        if case == 'repeat':
            entry.update(identifier='common', title=post['job-name'], hiringOrganization=post['company'])
        return '<script type="application/ld+json">' + json.dumps(entry) + '</script>'
    if case in ('таймаут', 'HTTP 503'):
        raise ImportFailure(case)
    items = [post]
    if case == 'incomplete':
        items = [dict(post, id='no-url', vac_url=''), dict(post, id='no-title', **{'job-name':''}),
                 {'id':'qa4', 'job-name':'Без оклада', 'vac_url':'https://trudvsem.ru/jobs/qa4'}]
    if case == 'distinct':
        items = [dict(post, id='qa5', employer_ref=None, vac_url='https://trudvsem.ru/jobs/qa5')]
    return {'status':200, 'results':{'vacancies':[{'vacancy':item} for item in items]}}


with patch('app.services.sources.fetch_json', fetch):
    if case == 'initial':
        assert tick(start)
        assert tick(start + timedelta(seconds=86393)) is None
    elif case == 'repeat':
        assert tick(start + timedelta(seconds=86399))
        assert tick(start + timedelta(seconds=86404)) is None
    else:
        assert tick(schedule=False)
    assert len(calls) == 2 and 'https://example.org/b' in calls
    assert all(url != 'https://example.org/c' for url in calls)
if case == 'repeat':
    with engine.connect() as conn:
        vid = conn.execute(select(vacancies.c.id).where(vacancies.c.title == post['job-name'])).scalar_one()
        links = conn.scalars(select(vacancy_publications.c.original_url)
                             .where(vacancy_publications.c.vacancy_id == vid))
        assert set(links) == {post['vac_url'], 'https://example.org/repeat'}
