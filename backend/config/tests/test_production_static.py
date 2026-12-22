from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.test import Client, SimpleTestCase, override_settings


class ProductionStaticFilesTests(SimpleTestCase):
    def test_whitenoise_serves_collected_static_files(self):
        with TemporaryDirectory() as static_root:
            asset = Path(static_root) / 'admin-probe.css'
            asset.write_text('body { color: black; }', encoding='utf-8')
            middleware = [
                settings.MIDDLEWARE[0],
                'whitenoise.middleware.WhiteNoiseMiddleware',
                *settings.MIDDLEWARE[1:],
            ]

            with override_settings(
                DEBUG=False,
                MIDDLEWARE=middleware,
                STATIC_ROOT=static_root,
                STATIC_URL='/static/',
            ):
                response = Client().get('/static/admin-probe.css')
                try:
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(
                        b''.join(response.streaming_content),
                        b'body { color: black; }',
                    )
                finally:
                    response.close()
