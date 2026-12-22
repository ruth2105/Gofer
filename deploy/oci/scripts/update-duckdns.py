#!/usr/bin/env python3
"""Update a DuckDNS record without exposing its token in arguments or logs."""

import os
import re
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def update(domain: str, token: str) -> None:
    if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', domain):
        raise ValueError('DUCKDNS_DOMAIN must be one subdomain label.')
    if not token or any(character in token for character in '\r\n'):
        raise ValueError('DUCKDNS_TOKEN must be set in the protected service environment.')

    query = urlencode({
        'domains': domain,
        'token': token,
        'ip': '',
    })
    request = Request(f'https://www.duckdns.org/update?{query}')
    try:
        with urlopen(request, timeout=15) as response:
            result = response.read(16).decode('ascii', errors='replace').strip()
    except (URLError, TimeoutError) as error:
        raise RuntimeError(
            f'DuckDNS HTTPS update failed ({type(error).__name__}).'
        ) from None

    if result != 'OK':
        raise RuntimeError(
            'DuckDNS rejected the update; check the protected domain and token.'
        )
    print('DuckDNS update succeeded.')


def main() -> None:
    update(
        os.environ.get('DUCKDNS_DOMAIN', ''),
        os.environ.get('DUCKDNS_TOKEN', ''),
    )


if __name__ == '__main__':
    main()
