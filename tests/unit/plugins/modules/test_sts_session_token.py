# -*- coding: utf-8 -*-

# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

try:
    from botocore.exceptions import BotoCoreError
    from botocore.exceptions import ClientError
    from botocore.exceptions import ParamValidationError
except ImportError:
    pass  # Handled by testing framework

from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError

from ansible_collections.community.aws.plugins.modules import sts_session_token

module_name = "ansible_collections.community.aws.plugins.modules.sts_session_token"

RESPONSE = {
    "Credentials": {
        "AccessKeyId": "ASIAEXAMPLE",
        "SecretAccessKey": "secret",
        "SessionToken": "token",
        "Expiration": "2026-01-01T00:00:00+00:00",
    }
}
CREDS = {
    "access_key": "ASIAEXAMPLE",
    "secret_key": "secret",
    "session_token": "token",
    "expiration": "2026-01-01T00:00:00+00:00",
}


@pytest.fixture(name="ansible_module")
def fixture_ansible_module():
    module = MagicMock()
    module.params = {"duration_seconds": None, "mfa_serial_number": None, "mfa_token": None}
    module.check_mode = False
    return module


def test_normalize_credentials():
    assert sts_session_token._normalize_credentials(RESPONSE["Credentials"]) == CREDS


def test_normalize_credentials_empty():
    assert sts_session_token._normalize_credentials({}) == {
        "access_key": None,
        "secret_key": None,
        "session_token": None,
        "expiration": None,
    }


def test_get_session_token_without_options(ansible_module):
    client = MagicMock()
    client.get_session_token.return_value = RESPONSE

    sts_session_token._obtain_session_token(client, ansible_module)

    client.get_session_token.assert_called_once_with()
    ansible_module.exit_json.assert_called_once_with(changed=True, msg="Obtained a session token", sts_creds=CREDS)


def test_get_session_token_with_options(ansible_module):
    ansible_module.params = {
        "duration_seconds": 3600,
        "mfa_serial_number": "arn:aws:iam::123456789012:mfa/user",
        "mfa_token": "123456",
    }
    client = MagicMock()
    client.get_session_token.return_value = RESPONSE

    sts_session_token._obtain_session_token(client, ansible_module)

    client.get_session_token.assert_called_once_with(
        DurationSeconds=3600, SerialNumber="arn:aws:iam::123456789012:mfa/user", TokenCode="123456"
    )
    ansible_module.exit_json.assert_called_once_with(changed=True, msg="Obtained a session token", sts_creds=CREDS)


def test_get_session_token_missing_credentials(ansible_module):
    client = MagicMock()
    client.get_session_token.return_value = {}

    sts_session_token._obtain_session_token(client, ansible_module)

    kwargs = ansible_module.exit_json.call_args.kwargs
    assert kwargs["sts_creds"] == dict.fromkeys(CREDS)


def test_get_session_token_check_mode(ansible_module):
    ansible_module.check_mode = True
    ansible_module.exit_json.side_effect = SystemExit(0)
    client = MagicMock()

    with pytest.raises(SystemExit):
        sts_session_token._obtain_session_token(client, ansible_module)

    client.get_session_token.assert_not_called()
    ansible_module.exit_json.assert_called_once_with(
        changed=True, msg="Check mode: would have obtained a session token", sts_creds={}
    )


@pytest.mark.parametrize(
    "error",
    [
        ClientError({"Error": {"Code": "AccessDenied", "Message": "denied"}}, "GetSessionToken"),
        ParamValidationError(report="bad"),
        BotoCoreError(),
    ],
)
def test_get_session_token_wraps_errors(error):
    client = MagicMock()
    client.get_session_token.side_effect = error

    with pytest.raises(AnsibleAWSError) as exc_info:
        sts_session_token._get_session_token(client)

    assert exc_info.value.message == "Failed to obtain a session token"
    assert exc_info.value.exception is error


@patch(f"{module_name}.AnsibleAWSModule")
def test_main(m_module_cls):
    module = m_module_cls.return_value
    module.params = {"duration_seconds": None, "mfa_serial_number": None, "mfa_token": None}
    module.check_mode = False
    module.client.return_value.get_session_token.return_value = RESPONSE

    sts_session_token.main()

    kwargs = m_module_cls.call_args.kwargs
    assert kwargs["supports_check_mode"] is True
    assert kwargs["argument_spec"]["mfa_token"]["no_log"] is True
    module.exit_json.assert_called_once_with(changed=True, msg="Obtained a session token", sts_creds=CREDS)
    module.fail_json_aws.assert_not_called()


@patch(f"{module_name}.AnsibleAWSModule")
def test_main_connection_failure(m_module_cls):
    module = m_module_cls.return_value
    error = BotoCoreError()
    module.client.side_effect = error

    sts_session_token.main()

    module.fail_json_aws.assert_called_once_with(error, msg="Failed to connect to AWS.", changed=False, sts_creds={})
    module.exit_json.assert_not_called()


@patch(f"{module_name}.AnsibleAWSModule")
def test_main_api_failure(m_module_cls):
    module = m_module_cls.return_value
    module.params = {"duration_seconds": 3600, "mfa_serial_number": None, "mfa_token": None}
    module.check_mode = False
    error = ClientError({"Error": {"Code": "AccessDenied", "Message": "denied"}}, "GetSessionToken")
    module.client.return_value.get_session_token.side_effect = error

    sts_session_token.main()

    module.fail_json_aws.assert_called_once_with(
        error, msg="Failed to obtain a session token", changed=False, sts_creds={}
    )
    module.exit_json.assert_not_called()
