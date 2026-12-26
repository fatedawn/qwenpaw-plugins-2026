import importlib
from unittest.mock import patch

import pytest


def test_url_guard_rejects_local_and_credentials():
    module = importlib.import_module('plugins.crawlkit-reader.main')
    namespace = vars(module)
    with pytest.raises(ValueError):
        namespace['_validate_http_url']('http://user:pass@example.com')
    for address in ('127.0.0.1', '::1', '169.254.169.254', '10.1.2.3'):
        with patch.object(namespace['socket'], 'getaddrinfo', return_value=[(0, 0, 0, '', (address, 80))]):
            with pytest.raises(ValueError):
                namespace['_public_address']('example.com', 80)
    with patch.object(namespace['socket'], 'getaddrinfo', return_value=[(0, 0, 0, '', ('8.8.8.8', 80))]):
        assert namespace['_public_address']('example.com', 80) == '8.8.8.8'
