from unittest.mock import patch

import pytest


def test_url_guard_rejects_local_and_credentials():
    from pathlib import Path
    import importlib.util
    source = Path(__file__).resolve().parents[1] / 'plugins/crawlkit-reader/url_guard.py'
    spec = importlib.util.spec_from_file_location('url_guard', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    namespace = vars(module)
    with pytest.raises(ValueError):
        namespace['_validate_http_url']('http://user:pass@example.com')
    for address in ('127.0.0.1', '::1', '169.254.169.254', '10.1.2.3'):
        with patch.object(namespace['socket'], 'getaddrinfo', return_value=[(0, 0, 0, '', (address, 80))]):
            with pytest.raises(ValueError):
                namespace['_public_address']('example.com', 80)
    with patch.object(namespace['socket'], 'getaddrinfo', return_value=[(0, 0, 0, '', ('8.8.8.8', 80))]):
        assert namespace['_public_address']('example.com', 80) == '8.8.8.8'


def test_redirect_to_local_address_is_never_connected():
    from pathlib import Path
    import importlib.util
    source = Path(__file__).resolve().parents[1] / 'plugins/crawlkit-reader/url_guard.py'
    spec = importlib.util.spec_from_file_location('url_guard_redirect', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    class Redirect:
        status = 302

        def getheader(self, key):
            return 'http://127.0.0.1/private'

    with patch.object(module, '_public_address', side_effect=lambda host, port: '8.8.8.8' if host == 'example.com' else (_ for _ in ()).throw(ValueError('local'))), \
         patch.object(module._PinnedHTTPConnection, 'request'), \
         patch.object(module._PinnedHTTPConnection, 'getresponse', return_value=Redirect()):
        with pytest.raises(ValueError, match='local'):
            module._http_get_text('http://example.com')
