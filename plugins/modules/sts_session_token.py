#!/usr/bin/python

# Copyright: Ansible Project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: sts_session_token
version_added: 1.0.0
short_description: Obtain a session token from the AWS Security Token Service
description:
  - Obtains a session token from the AWS Security Token Service.
author:
  - Victor Costan (@pwnall)
options:
  duration_seconds:
    description:
      - The duration, in seconds, of the session token.
        See U(https://docs.aws.amazon.com/STS/latest/APIReference/API_GetSessionToken.html#API_GetSessionToken_RequestParameters)
        for acceptable and default values.
    type: int
  mfa_serial_number:
    description:
      - The identification number of the MFA device that is associated with the user who is making the GetSessionToken call.
    type: str
  mfa_token:
    description:
      - The value provided by the MFA device, if the trust policy of the user requires MFA.
      - Used together with O(mfa_serial_number).
    type: str
attributes:
  check_mode:
    support: full
    description:
      - Can run in check mode. No credentials are requested and RV(sts_creds) is empty.
  diff_mode:
    support: none
    description:
      - Does not return details on what has changed.
notes:
  - In order to use the session token in a following playbook task you must pass the O(access_key),
    O(secret_key) and O(session_token) parameters to modules that should use the session credentials.
  - Requires the long-term credentials of an IAM user. Temporary credentials, such as those of an assumed role, cannot be used.
  - AWS also accepts the long-term credentials of the account root user, but strongly discourages their use.
  - Requires no IAM permissions. Access to C(sts:GetSessionToken) cannot be controlled with an IAM policy.
  - Obtaining a session token does not change any resource, but it is always reported as V(changed=true).
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.boto3
"""

EXAMPLES = r"""
# Note: These examples do not set authentication details, see the AWS Guide for details.

# (more details: https://docs.aws.amazon.com/STS/latest/APIReference/API_GetSessionToken.html)
- name: Get a session token
  community.aws.sts_session_token:
    access_key: "AKIA1EXAMPLE1EXAMPLE"
    secret_key: "123456789abcdefghijklmnopqrstuvwxyzABCDE"
    duration_seconds: 3600
  register: session_credentials

- name: Use the session token obtained above to tag an instance in account 123456789012
  amazon.aws.ec2_tag:
    access_key: "{{ session_credentials.sts_creds.access_key }}"
    secret_key: "{{ session_credentials.sts_creds.secret_key }}"
    session_token: "{{ session_credentials.sts_creds.session_token }}"
    resource: "i-xyzxyz01"
    state: present
    tags:
      MyNewTag: "value"

- name: Get a session token using an MFA device
  community.aws.sts_session_token:
    mfa_serial_number: "arn:aws:iam::123456789012:mfa/example-user"
    mfa_token: "123456"
  register: mfa_session_credentials
"""

RETURN = r"""
msg:
    description: A message describing the outcome.
    returned: always
    type: str
    sample: "Obtained a session token"
sts_creds:
    description:
      - The credentials returned by the AWS Security Token Service.
      - Empty in check mode and when obtaining the session token fails.
    returned: always
    type: dict
    sample:
      access_key: "ASIAXXXXXXXXXXXXXXXX"
      expiration: "2016-04-08T11:59:47+00:00"
      secret_key: "XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"
      session_token: "XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"
    contains:
        access_key:
            description: The access key ID that identifies the temporary security credentials.
            type: str
            returned: on success outside check mode
            sample: "ASIAXXXXXXXXXXXXXXXX"
        secret_key:
            description: The secret access key that can be used to sign requests.
            type: str
            returned: on success outside check mode
            sample: "XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"
        session_token:
            description: The token that users must pass to the service API to use the temporary credentials.
            type: str
            returned: on success outside check mode
            sample: "XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"
        expiration:
            description: The date and time, in ISO 8601 format, when the temporary credentials expire.
            type: str
            returned: on success outside check mode
            sample: "2016-04-08T11:59:47+00:00"
"""

from typing import Any
from typing import Dict
from typing import Optional

try:
    from botocore.exceptions import BotoCoreError
    from botocore.exceptions import ClientError
except ImportError:
    pass  # Handled by AnsibleAWSModule

from ansible_collections.amazon.aws.plugins.module_utils.errors import AWSErrorHandler
from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError
from ansible_collections.amazon.aws.plugins.module_utils.transformation import scrub_none_parameters

from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule


class _AnsibleSTSError(AnsibleAWSError):
    pass


class _STSErrorHandler(AWSErrorHandler):
    _CUSTOM_EXCEPTION = _AnsibleSTSError


def _normalize_credentials(credentials: Dict[str, Any]) -> Dict[str, Optional[Any]]:
    return {
        "access_key": credentials.get("AccessKeyId"),
        "secret_key": credentials.get("SecretAccessKey"),
        "session_token": credentials.get("SessionToken"),
        "expiration": credentials.get("Expiration"),
    }


@_STSErrorHandler.common_error_handler("obtain a session token")
def _get_session_token(client, **params: Any) -> Dict[str, Any]:
    return client.get_session_token(**params)


def _obtain_session_token(client, module: AnsibleAWSModule) -> None:
    # The MFA options are kept under their historical names, so the API members are mapped explicitly.
    params = scrub_none_parameters(
        {
            "DurationSeconds": module.params.get("duration_seconds"),
            "SerialNumber": module.params.get("mfa_serial_number"),
            "TokenCode": module.params.get("mfa_token"),
        }
    )

    if module.check_mode:
        module.exit_json(changed=True, msg="Check mode: would have obtained a session token", sts_creds={})

    response = _get_session_token(client, **params)
    credentials = _normalize_credentials(response.get("Credentials", {}))
    module.exit_json(changed=True, msg="Obtained a session token", sts_creds=credentials)


def main() -> None:
    argument_spec = dict(
        duration_seconds=dict(type="int"),
        mfa_serial_number=dict(type="str"),
        mfa_token=dict(type="str", no_log=True),
    )

    module = AnsibleAWSModule(argument_spec=argument_spec, supports_check_mode=True)

    try:
        try:
            client = module.client("sts")
        except (BotoCoreError, ClientError) as e:
            raise _AnsibleSTSError(message="Failed to connect to AWS.", exception=e) from e

        _obtain_session_token(client, module)
    except AnsibleAWSError as e:
        # fail_json_aws_error() cannot add the result keys, which every exit path returns.
        module.fail_json_aws(e.exception, msg=e.message, changed=False, sts_creds={})


if __name__ == "__main__":
    main()
