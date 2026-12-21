import unittest
from unittest.mock import patch

from app.collectors.public_json import fetch_json
from app.collectors.trudvsem import ImportFailure
from app.services.sources import Source, collect


class PublicSources(unittest.TestCase):
    def setUp(self):
        self.source = Source(
            template="json", name="Example", endpoint="https://example.org/jobs",
            path="results.jobs", fields={"id": "id", "url": "links.0", "title": "job.name"},
        )

    def test_nested_fields(self):
        row = dict(id=19, links=["https://example.org/19"], job={"name": "Developer"})
        with patch("app.services.sources.fetch_json", return_value={"results": {"jobs": [row]}}):
            items, convert = collect(self.source)
        values = convert(None, items[0])
        self.assertEqual(values["title"], "Developer")
        self.assertEqual(values["source_url"], row["links"][0])

    def test_root_array_and_invalid_link(self):
        self.source.path = ""
        row = dict(id=1, links=["javascript:void(0)"], job={"name": "Invalid"})
        with patch("app.services.sources.fetch_json", return_value=[row]):
            items, convert = collect(self.source)
        with self.assertRaises(ValueError):
            convert(None, items[0])

    def test_missing_path(self):
        with patch("app.services.sources.fetch_json", return_value={}), self.assertRaises(ImportFailure):
            collect(self.source)

    def test_private_hosts_and_credentials(self):
        for url in ("http://example.org", "https://127.0.0.1/", "https://10.0.0.1/",
                    "https://user:pass@example.org", "https://example.org/?api_key=SECRET"):
            with self.subTest(url=url), self.assertRaises(ImportFailure):
                fetch_json(url)
