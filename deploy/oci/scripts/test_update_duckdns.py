import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.error import URLError


SCRIPT = Path(__file__).with_name('update-duckdns.py')
SPEC = importlib.util.spec_from_file_location('update_duckdns', SCRIPT)
duckdns = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(duckdns)


class DuckDnsUpdaterTests(unittest.TestCase):
    def test_update_uses_https_and_does_not_log_token(self):
        token = 'secret-token-for-test'

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, size):
                return b'OK'

        with (
            patch.object(duckdns, 'urlopen', return_value=Response()) as urlopen,
            patch('builtins.print') as print_output,
        ):
            duckdns.update('goferscholar', token)

        request = urlopen.call_args.args[0]
        self.assertTrue(request.full_url.startswith('https://www.duckdns.org/update?'))
        self.assertIn('goferscholar', request.full_url)
        self.assertNotIn(token, str(print_output.call_args))

    def test_rejected_update_does_not_echo_token(self):
        token = 'secret-token-for-test'
        with patch.object(duckdns, 'urlopen', side_effect=URLError(token)):
            with self.assertRaisesRegex(RuntimeError, 'DuckDNS HTTPS update failed'):
                duckdns.update('goferscholar', token)

    def test_invalid_domain_is_rejected_before_network_request(self):
        with patch.object(duckdns, 'urlopen') as urlopen:
            with self.assertRaisesRegex(ValueError, 'one subdomain label'):
                duckdns.update('goferscholar.duckdns.org', 'test-token')
        urlopen.assert_not_called()


if __name__ == '__main__':
    unittest.main()
