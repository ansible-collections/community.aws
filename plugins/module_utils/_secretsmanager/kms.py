# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

# KMS lookups the secretsmanager code needs: Secrets Manager returns KmsKeyId in whatever form it was
# set (key ID, key ARN or alias), so comparing two forms means resolving them to the key ARN.

from __future__ import annotations

import typing

if typing.TYPE_CHECKING:
    from typing import Callable
    from typing import Optional

from ansible_collections.amazon.aws.plugins.module_utils.botocore import is_boto3_error_code
from ansible_collections.amazon.aws.plugins.module_utils.retries import AWSRetry

from .common import SecretsManagerErrorHandler


class KMSKeyErrorHandler(SecretsManagerErrorHandler):
    @classmethod
    def _is_missing(cls) -> Callable:
        return is_boto3_error_code("NotFoundException")


@KMSKeyErrorHandler.list_error_handler("describe KMS key {key_id}")
@AWSRetry.jittered_backoff()
def get_kms_key_arn(client, key_id: str) -> Optional[str]:
    return client.describe_key(KeyId=key_id)["KeyMetadata"]["Arn"]
