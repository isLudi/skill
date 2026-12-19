import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sync_plan


COUNT = '/api/sync/tables/srcTest/count'
REFRESH = '/api/oauth/access_token'
ENDPOINT = 'https://test-os.baijia.com'
OK = {'code': 200, 'data': {'count': 1048, 'limit': 1000000, 'exceedsLimit': False}}
NEW = {'access_token': 'new', 'refresh_token': 'next-refresh'}


def rejected(status, body=b'Unauthorized'):
    return HTTPError(ENDPOINT + COUNT, status, 'Rejected', {'x-request-id': 'request-id'}, io.BytesIO(body))


class CountOAuthTests(unittest.TestCase):
    def setUp(self):
        home = self.enterContext(tempfile.TemporaryDirectory())
        env = {'HOME': home, 'USERPROFILE': home, 'TEABLE_TRAFFIC_ENV': 'test-gtbg-dev-2'}
        self.enterContext(patch.dict(os.environ, env, clear=True))
        self.config_path = Path(home) / '.teable' / 'cli' / 'config.json'
        self.config_path.parent.mkdir(parents=True)
        self.config = {'endpoint': ENDPOINT, 'oauth': {
            'accessToken': 'old', 'refreshToken': 'refresh', 'clientId': 'client',
        }}
        self.config_path.write_text(json.dumps(self.config), encoding='utf-8')
        self.open = self.enterContext(patch('urllib.request.build_opener')).return_value.open

    def run_count(self, *responses, path=COUNT):
        self.open.reset_mock()
        self.open.side_effect = [item if isinstance(item, Exception) else io.BytesIO(json.dumps(item).encode())
                                 for item in responses]
        return sync_plan._teable_request(path, {'metaType': 'dataSet', 'filter': {'conditions': []}}, method='POST')

    def requests(self):
        return [call.args[0] for call in self.open.call_args_list]

    def test_401_refreshes_once_and_retries_identical_count_with_new_bearer(self):
        for body in (b'Unauthorized', b'{"code":"unauthorized"}'):
            with self.subTest(body=body):
                self.config_path.write_text(json.dumps(self.config), encoding='utf-8')
                self.assertEqual(self.run_count(rejected(401, body), NEW, OK), OK)
                count, refresh, retry = self.requests()
                self.assertEqual([req.full_url for req in (count, refresh, retry)],
                                 [ENDPOINT + COUNT, ENDPOINT + REFRESH, ENDPOINT + COUNT])
                self.assertEqual(retry.get_method(), 'POST')
                self.assertEqual(count.data, retry.data)
                self.assertEqual(count.get_header('Authorization'), 'Bearer old')
                self.assertEqual(retry.get_header('Authorization'), 'Bearer new')
                self.assertEqual([req.get_header('Traffic-env') for req in (count, refresh, retry)],
                                 ['test-gtbg-dev-2'] * 3)
                self.assertEqual(parse_qs(refresh.data.decode()), {
                    'grant_type': ['refresh_token'], 'refresh_token': ['refresh'], 'client_id': ['client'],
                })

    def test_refresh_failure_or_unchanged_token_does_not_replay_count(self):
        for response in ({'error': 'invalid_grant'}, {'access_token': 'old'}):
            with self.subTest(response=response):
                result = self.run_count(rejected(401), response)
                self.assertEqual(result, {'_httpStatus': 401, '_requestId': 'request-id'})
                self.assertEqual(len(self.requests()), 2)

    def test_second_401_does_not_refresh_again(self):
        result = self.run_count(rejected(401), NEW, rejected(401))
        self.assertEqual(result['_httpStatus'], 401)
        self.assertEqual(len(self.requests()), 3)

    def test_platform_token_is_not_replaced_by_cli_identity(self):
        os.environ.update(TEABLE_ENDPOINT=ENDPOINT, TEABLE_TOKEN='platform')
        self.assertEqual(self.run_count(rejected(401))['_httpStatus'], 401)
        self.assertEqual([req.get_header('Authorization') for req in self.requests()], ['Bearer platform'])

    def test_cross_environment_401_does_not_refresh_or_retry(self):
        os.environ['TEABLE_ENDPOINT'] = 'https://os.baijia.com'
        self.assertEqual(self.run_count(rejected(401))['_httpStatus'], 401)
        self.assertEqual(len(self.requests()), 1)

    def test_cli_login_changed_after_request_is_not_used_for_retry(self):
        def reject_after_login_change(req, timeout):
            self.config['oauth']['accessToken'] = 'other-login'
            self.config_path.write_text(json.dumps(self.config), encoding='utf-8')
            raise rejected(401)

        self.open.side_effect = reject_after_login_change
        self.assertEqual(sync_plan._teable_request(COUNT, method='POST')['_httpStatus'], 401)
        self.open.assert_called_once()

    def test_success_permission_denials_and_preview_do_not_refresh(self):
        for response, path, expected in (
            (OK, COUNT, OK),
            ({'code': 403}, COUNT, {'code': 403}),
            (rejected(403), COUNT, {'status': 403, '_httpStatus': 403, '_requestId': 'request-id'}),
            (rejected(401), COUNT.replace('/count', '/preview'), {'_httpStatus': 401, '_requestId': 'request-id'}),
        ):
            with self.subTest(path=path, expected=expected):
                self.assertEqual(self.run_count(response, path=path), expected)
                self.assertEqual(len(self.requests()), 1)
