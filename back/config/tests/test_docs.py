import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase


class DocumentationTests(TestCase):
    def test_schema_is_complete_and_valid(self):
        with tempfile.TemporaryDirectory() as folder:
            file = str(Path(folder, 'schema.yml'))
            call_command('spectacular', file=file, validate=True, fail_on_warn=True)

    def test_documentation_pages_are_public(self):
        for url in ('/api/docs/', '/api/redoc/', '/api/schema/'):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
