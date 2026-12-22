"""Read schema.org JobPosting records embedded as JSON-LD in an HTML response."""
import json
from html.parser import HTMLParser
from urllib.parse import urljoin

from app.collectors.trudvsem import ImportFailure


class JobParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.records = []
        self.chunk = None

    def handle_starttag(self, tag, attrs):
        if tag == 'script' and dict(attrs).get('type') == 'application/ld+json':
            self.chunk = ''

    def handle_data(self, data):
        if self.chunk is not None:
            self.chunk += data

    def handle_endtag(self, tag):
        if tag == 'script' and self.chunk is not None:
            try:
                self.extract(json.loads(self.chunk))
            except (ValueError, RecursionError):
                pass
            self.chunk = None

    def extract(self, node):
        if isinstance(node, list):
            for value in node:
                self.extract(value)
        elif isinstance(node, dict):
            if node.get('@type') == 'JobPosting':
                self.records.append(node)
            for key in ('@graph', 'itemListElement', 'item'):
                if key in node:
                    self.extract(node[key])


def postings(html, base):
    parser = JobParser()
    parser.feed(html)
    if not parser.records:
        raise ImportFailure("В HTML не найдены вакансии JobPosting (JSON-LD).")
    result = []
    for row in parser.records[:100]:
        link = urljoin(base, row['url']) if row.get('url') else None
        ref = row.get('identifier')
        if isinstance(ref, dict):
            ref = ref.get('value')
        result.append(dict(id=ref or link, employer_ref=ref, url=link, title=row.get('title'),
                           company=(row.get('hiringOrganization') or {}).get('name'),
                           description=row.get('description'), date=row.get('datePosted'),
                           valid_until=row.get('validThrough'), _payload=row))
    return result
