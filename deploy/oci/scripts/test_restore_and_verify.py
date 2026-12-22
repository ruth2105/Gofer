import importlib.util
import os
from pathlib import Path
import unittest


SCRIPT = Path(__file__).with_name('restore-and-verify.py')
SPEC = importlib.util.spec_from_file_location('restore_and_verify', SCRIPT)
restore = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(restore)
CONNECTION_SPEC = importlib.util.spec_from_file_location(
    'postgres_connection',
    Path(__file__).with_name('postgres_connection.py'),
)
connection = importlib.util.module_from_spec(CONNECTION_SPEC)
CONNECTION_SPEC.loader.exec_module(connection)


class PostgreSQLConnectionTests(unittest.TestCase):
    def test_password_stays_out_of_command_arguments_and_environment(self):
        secret = 'pass:word\\with#symbols'
        encoded_secret = (
            secret.replace(':', '%3A')
            .replace('\\', '%5C')
            .replace('#', '%23')
        )
        url = (
            'postgresql://deploy-user:'
            + encoded_secret
            + '@db.example.test:5432/gofer?sslmode=require'
        )
        args, env, pass_file = connection._connection(url, 'DATABASE_URL')
        self.addCleanup(pass_file.unlink, missing_ok=True)

        self.assertNotIn(secret, ' '.join(args))
        self.assertNotIn(secret, '\n'.join(f'{key}={value}' for key, value in env.items()))
        self.assertIn(r'pass\:word\\with#symbols', pass_file.read_text(encoding='utf-8'))
        if os.name == 'posix':
            self.assertEqual(pass_file.stat().st_mode & 0o777, 0o600)

    def test_database_identity_ignores_url_password_and_ssl_options(self):
        first = 'postgresql://user:first@db.example.test:5432/app?sslmode=require'
        second = 'postgresql://user:second@db.example.test:5432/app?sslmode=verify-full'
        different = 'postgresql://user:second@db.example.test:5432/other?sslmode=require'

        self.assertEqual(
            connection._identity(first, 'source'),
            connection._identity(second, 'target'),
        )
        self.assertNotEqual(
            connection._identity(first, 'source'),
            connection._identity(different, 'target'),
        )


if __name__ == '__main__':
    unittest.main()
