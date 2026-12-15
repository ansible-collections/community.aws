#!/usr/bin/python

# Copyright: (c) 2018, REY Remi
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: secretsmanager_secret
version_added: 1.0.0
short_description: Manage secrets stored in AWS Secrets Manager
description:
  - Creates, updates, and deletes secrets stored in AWS Secrets Manager.
  - Manages the replicas of a secret in other regions.
  - Prior to release 5.0.0 this module was called C(community.aws.aws_secret).
    The usage did not change.
author:
  - "REY Remi (@rrey)"
options:
  name:
    description:
      - Friendly name for the secret you are creating.
    required: true
    type: str
  state:
    description:
      - Whether the secret should exist or not.
      - With O(state=present), a secret that is scheduled for deletion is restored.
    default: 'present'
    choices: ['present', 'absent']
    type: str
  overwrite:
    description:
      - Whether to overwrite an existing secret with the same name.
      - If set to V(true), an existing secret with the same O(name) will be overwritten.
      - If set to V(false), a secret with the given O(name) will only be created if none exists.
        O(description), O(kms_key_id), O(secret) and O(json_secret) of an existing secret are left unchanged.
    type: bool
    default: true
    version_added: 5.3.0
  recovery_window:
    description:
      - Only used when O(state=absent).
      - Specifies the number of days that Secrets Manager waits before it can delete the secret.
      - If set to V(0), the deletion is forced without recovery, and the module waits up to
        O(wait_timeout) seconds for the secret to be deleted.
    default: 30
    type: int
  description:
    description:
      - Specifies a user-provided description of the secret.
      - When not set, the description of an existing secret is left unchanged.
      - Set to an empty string to remove the description of an existing secret.
      - Prior to release 13.0.0 this option defaulted to an empty string.
    type: str
  replica:
    description:
      - Specifies a list of regions and KMS key IDs to replicate the secret to.
      - Replicas in regions that are not listed are removed.
      - When not set, the replicas of an existing secret are left unchanged.
      - Mutually exclusive with O(replication_action).
    type: list
    elements: dict
    version_added: 5.3.0
    suboptions:
      region:
        description:
          - Region to replicate the secret to.
        type: str
        required: true
      kms_key_id:
        description:
          - Specifies the ARN or alias of the AWS KMS customer master key (CMK) in the
            destination region to be used.
          - C(alias/aws/secretsmanager) is assumed if not specified.
        type: str
        required: false
  replication_action:
    description:
      - Manage the lifecycle of secret replicas.
      - Mutually exclusive with O(replica) and with O(state=absent).
      - V(promote_replica) stops replication to the replica in O(target_region), converting it to an independent secret.
      - V(remove_regions) removes replication from the regions specified in O(remove_replica_regions).
      - The secret must already exist, and the task must target the secret's primary region.
    type: str
    choices: ['promote_replica', 'remove_regions']
    version_added: 12.1.0
  target_region:
    description:
      - The AWS region containing the replica to promote.
      - Required when O(replication_action=promote_replica).
      - After promotion, the secret in this region is no longer synchronized with the primary.
    type: str
    version_added: 12.1.0
  remove_replica_regions:
    description:
      - List of AWS regions from which to remove replication.
      - Required when O(replication_action=remove_regions).
      - Only regions that currently have replicas will be affected.
      - Regions without replicas are silently ignored (idempotent).
    type: list
    elements: str
    version_added: 12.1.0
  wait_timeout:
    description:
      - How long to wait, in seconds, for a O(replication_action) change, a description update, a tag update
        or a forced deletion (O(recovery_window=0)) to propagate before failing.
    type: int
    default: 60
    version_added: 12.1.0
  kms_key_id:
    description:
      - Specifies the ARN or alias of the AWS KMS customer master key (CMK) to be
        used to encrypt the O(secret) values in the versions stored in this secret.
      - When not set, the key of an existing secret is left unchanged.
      - The key can be given as a key ID, key ARN or alias. Naming the key of an existing secret in another form
        is not a change.
    type: str
  secret_type:
    description:
      - Specifies the type of data that you want to encrypt.
    choices: ['binary', 'string']
    default: 'string'
    type: str
  secret:
    description:
      - Specifies string or binary data that you want to encrypt and store in the new version of the secret.
      - Mutually exclusive with the O(json_secret) option.
      - When neither O(secret) nor O(json_secret) is set, the value of an existing secret is left unchanged.
    default: ""
    type: str
  json_secret:
    description:
      - Specifies JSON-formatted data that you want to encrypt and store in the new version of the
        secret.
      - Mutually exclusive with the O(secret) option.
    type: json
    version_added: 4.1.0
  resource_policy:
    description:
      - Specifies JSON-formatted resource policy to attach to the secret. Useful when granting cross-account access
        to secrets.
      - When not set, the resource policy of an existing secret is removed.
    type: json
    version_added: 3.1.0
  rotation_lambda:
    description:
      - Specifies the ARN of the Lambda function that can rotate the secret.
      - When not set, rotation of an existing secret is disabled.
      - Enabling rotation, or changing the function, rotates the secret immediately.
    type: str
  rotation_interval:
    description:
      - Specifies the number of days between automatic scheduled rotations of the secret.
      - Only used when O(rotation_lambda) is set.
      - Changing only the interval of a secret that already rotates doesn't rotate it immediately.
    default: 30
    type: int
attributes:
  check_mode:
    support: full
    description: Can run in check mode and report what would change without changing the target.
  diff_mode:
    support: none
    description: Does not return details on what has changed.
notes:
  - Replica lifecycle management (O(replication_action)) was added in release 12.1.0.
  - Requires the C(secretsmanager:DescribeSecret), C(secretsmanager:GetSecretValue), C(secretsmanager:GetResourcePolicy),
    C(secretsmanager:CreateSecret), C(secretsmanager:UpdateSecret), C(secretsmanager:DeleteSecret) and
    C(secretsmanager:ListSecrets) IAM permissions.
  - Depending on the options used, also requires the C(secretsmanager:RestoreSecret), C(secretsmanager:PutResourcePolicy),
    C(secretsmanager:DeleteResourcePolicy), C(secretsmanager:RotateSecret), C(secretsmanager:CancelRotateSecret),
    C(secretsmanager:TagResource), C(secretsmanager:UntagResource), C(secretsmanager:ReplicateSecretToRegions),
    C(secretsmanager:RemoveRegionsFromReplication) and C(secretsmanager:StopReplicationToReplica) IAM permissions.
  - When O(kms_key_id) names an existing secret's key in a different form (key ID, key ARN or alias), C(kms:DescribeKey)
    is used to compare the two. Without that permission the keys are assumed to differ, and the secret is re-encrypted.
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.boto3
  - amazon.aws.tags
"""

EXAMPLES = r"""
- name: Add string to AWS Secrets Manager
  community.aws.secretsmanager_secret:
    name: "test_secret_string"
    state: "present"
    secret_type: "string"
    secret: "{{ super_secret_string }}"

- name: Add a secret with resource policy attached
  community.aws.secretsmanager_secret:
    name: "test_secret_string"
    state: "present"
    secret_type: "string"
    secret: "{{ super_secret_string }}"
    resource_policy: "{{ lookup('template', 'templates/resource_policy.json.j2', convert_data=False) | string }}"

- name: Remove string from AWS Secrets Manager
  community.aws.secretsmanager_secret:
    name: "test_secret_string"
    state: "absent"

- name: Delete a secret immediately, without a recovery window
  community.aws.secretsmanager_secret:
    name: "test_secret_string"
    state: "absent"
    recovery_window: 0

- name: Only create a new secret, but do not update it if it already exists
  community.aws.secretsmanager_secret:
    name: "random_string"
    state: "present"
    secret_type: "string"
    secret: "{{ lookup('community.general.random_string', length=16, special=false) }}"
    overwrite: false

- name: Stop replication to a replica secret
  community.aws.secretsmanager_secret:
    name: "my-replicated-secret"
    replication_action: "promote_replica"
    target_region: "us-west-2"
  # The replica in us-west-2 becomes an independent secret
  # Idempotent: returns changed=false if us-west-2 has no replica

- name: Remove replication from multiple regions
  community.aws.secretsmanager_secret:
    name: "my-replicated-secret"
    replication_action: "remove_regions"
    remove_replica_regions:
      - "us-east-2"
      - "eu-west-1"
  # Removes replicas from specified regions
  # Idempotent: only removes regions that currently have replicas
"""

RETURN = r"""
msg:
  description: A message describing what the module did, or would have done in check mode.
  returned: always
  type: str
  sample: "Secret created."
  version_added: 13.0.0
secret:
  description:
    - The secret information.
    - An empty dictionary when the secret does not exist, when it is deleted with O(recovery_window=0),
      and when it would be created in check mode.
    - With O(state=absent), a secret that is scheduled for deletion is returned with RV(secret.deleted_date) set.
    - Prior to release 13.0.0, with O(state=absent) this was a string such as V(secret does not exist), or the
      response of the delete call.
  returned: always
  type: complex
  contains:
    arn:
      description: The ARN of the secret.
      returned: when the secret exists
      type: str
      sample: "arn:aws:secretsmanager:eu-west-1:123456789012:secret:my_secret-AbCdEf"
    name:
      description: The secret name.
      returned: when the secret exists
      type: str
      sample: "my_secret"
    description:
      description: A description of the secret.
      returned: when the secret has a description
      type: str
      sample: "An example description"
    kms_key_id:
      description: The ARN or alias of the KMS key used to encrypt the secret.
      returned: when the secret is encrypted with a key other than C(aws/secretsmanager)
      type: str
      sample: "arn:aws:kms:eu-west-1:123456789012:key/1234abcd-12ab-34cd-56ef-1234567890ab"
    created_date:
      description: The date the secret was created.
      returned: when the secret exists
      type: str
      sample: "2018-11-20T01:00:00+01:00"
    last_accessed_date:
      description: The date the secret was last accessed, rounded down to the day.
      returned: when the secret has been retrieved
      type: str
      sample: "2018-11-20T01:00:00+01:00"
    last_changed_date:
      description: The date the secret was last modified.
      returned: when the secret exists
      type: str
      sample: "2018-11-20T12:16:38.433000+01:00"
    last_rotated_date:
      description: The date the secret was last rotated.
      returned: when the secret has been rotated
      type: str
      sample: "2018-11-20T12:16:38.433000+01:00"
    next_rotation_date:
      description: The date the secret is next scheduled to rotate.
      returned: when rotation is enabled
      type: str
      sample: "2018-12-20T00:00:00+01:00"
    deleted_date:
      description: The date the secret is scheduled for deletion.
      returned: when the secret is scheduled for deletion
      type: str
      sample: "2018-12-20T12:16:38.433000+01:00"
    rotation_enabled:
      description: Whether automatic rotation is enabled for the secret.
      returned: when rotation has been configured for the secret
      type: bool
      sample: false
    rotation_lambda_arn:
      description: The ARN of the Lambda function that rotates the secret.
      returned: when a rotation function has been configured
      type: str
      sample: "arn:aws:lambda:eu-west-1:123456789012:function:my-rotation-function"
    rotation_rules:
      description: The rotation schedule of the secret.
      returned: when rotation has been configured for the secret
      type: dict
      contains:
        automatically_after_days:
          description: The number of days between rotations.
          returned: when the schedule is set in days
          type: int
          sample: 30
        duration:
          description: The length of the rotation window in hours.
          returned: when a rotation window is set
          type: str
          sample: "3h"
        schedule_expression:
          description: A C(cron()) or C(rate()) expression that defines the schedule.
          returned: when the schedule is set as an expression
          type: str
          sample: "rate(30 days)"
    owning_service:
      description: The ID of the service that created the secret.
      returned: when the secret is managed by another AWS service
      type: str
      sample: "rds"
    primary_region:
      description: The region where the primary secret is stored.
      returned: when available
      type: str
      sample: "eu-west-1"
    replication_status:
      description:
        - Replication status for each replica region.
        - After promoting a replica with O(replication_action=promote_replica), the promoted
          region no longer appears in this list (it is now an independent secret).
      returned: when the secret has replicas
      type: list
      elements: dict
      version_added: 12.1.0
      contains:
        region:
          description: The region of the replica.
          returned: always
          type: str
          sample: "us-east-2"
        kms_key_id:
          description: The ARN or alias of the KMS key used to encrypt the replica.
          returned: always
          type: str
          sample: "alias/aws/secretsmanager"
        status:
          description: The replication status of the replica.
          returned: always
          type: str
          sample: "InSync"
        status_message:
          description: A message describing the replication status.
          returned: when available
          type: str
          sample: "Replication succeeded"
        last_accessed_date:
          description: The date the replica was last accessed.
          returned: when the replica has been retrieved
          type: str
          sample: "2018-11-20T01:00:00+01:00"
    version_ids_to_stages:
      description: The secret version IDs and the staging labels attached to each.
      returned: when the secret has versions
      type: dict
      sample: {"dc1ed59b-6d8e-4450-8b41-536dfe4600a9": ["AWSCURRENT"]}
    tags:
      description:
        - A list of dictionaries representing the tags associated with the secret in the standard boto3 format.
      returned: when the secret has tags
      type: list
      elements: dict
      contains:
        key:
          description: The name or key of the tag.
          type: str
          sample: "MyTag"
          returned: always
        value:
          description: The value of the tag.
          type: str
          sample: "Some value."
          returned: always
    tags_dict:
      description: A dictionary representing the tags associated with the secret.
      type: dict
      returned: when the secret has tags
      sample: {"MyTagName": "Some Value"}
      version_added: 4.0.0
    type:
      description: The type of a managed external secret.
      returned: when the secret is a managed external secret
      type: str
      sample: "SecretsManagerExternalSecret"
    external_secret_rotation_metadata:
      description: Rotation metadata of a managed external secret.
      returned: when the secret is a managed external secret
      type: list
      elements: dict
      sample: [{"key": "MetadataKey", "value": "MetadataValue"}]
    external_secret_rotation_role_arn:
      description: The ARN of the role used to rotate a managed external secret.
      returned: when the secret is a managed external secret
      type: str
      sample: "arn:aws:iam::123456789012:role/my-rotation-role"
"""

import json
import time
from typing import Any
from typing import Callable
from typing import Dict
from typing import List
from typing import Optional
from typing import Tuple

try:
    from botocore.exceptions import BotoCoreError
    from botocore.exceptions import ClientError
except ImportError:
    pass  # handled by AnsibleAWSModule

from ansible.module_utils.common.dict_transformations import camel_dict_to_snake_dict
from ansible.module_utils.common.text.converters import to_bytes

from ansible_collections.amazon.aws.plugins.module_utils.arn import parse_aws_arn
from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError
from ansible_collections.amazon.aws.plugins.module_utils.policy import compare_policies
from ansible_collections.amazon.aws.plugins.module_utils.tagging import ansible_dict_to_boto3_tag_list
from ansible_collections.amazon.aws.plugins.module_utils.tagging import boto3_tag_list_to_ansible_dict
from ansible_collections.amazon.aws.plugins.module_utils.tagging import compare_aws_tags

from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import cancel_rotate_secret
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import create_secret
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import delete_resource_policy
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import delete_secret
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import describe_secret
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import get_kms_key_arn
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import get_resource_policy
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import get_restored_resource_policy
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import get_restored_secret_value
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import get_secret_value
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import put_resource_policy
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import remove_regions_from_replication
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import replicate_secret_to_regions
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import restore_secret
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import rotate_secret
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import stop_replication_to_replica
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import tag_secret
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import untag_secret
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import update_secret
from ansible_collections.community.aws.plugins.module_utils.secretsmanager import wait_for_secret_deleted

_POLL_DELAY = 2
_AWS_MANAGED_KMS_KEY = "alias/aws/secretsmanager"


def _same_kms_key(desired: str, current: Optional[str]) -> bool:
    """Compares two KmsKeyId strings, without resolving them."""
    # describe_secret returns KmsKeyId as it was set, and leaves it out when the secret was created
    # without one (the AWS managed key). An empty KmsKeyId also means the AWS managed key.
    if desired == current:
        return True
    aws_managed = (None, "", _AWS_MANAGED_KMS_KEY)
    return desired in aws_managed and current in aws_managed


def _kms_key_needs_update(module, desired: Optional[str], current: Optional[str]) -> bool:
    """The same key can be named by key ID, key ARN or alias, so differing strings are resolved to the
    key ARN before they count as a change."""
    if desired is None or _same_kms_key(desired, current):
        return False
    try:
        kms_client = _client(module, "kms")
        desired_arn = get_kms_key_arn(kms_client, desired or _AWS_MANAGED_KMS_KEY)
        current_arn = get_kms_key_arn(kms_client, current or _AWS_MANAGED_KMS_KEY)
    except AnsibleAWSError as e:
        module.warn(f"Unable to compare KMS keys {desired!r} and {current!r}, assuming they differ: {e}")
        return True
    return desired_arn is None or desired_arn != current_arn


def _client(module, service: str = "secretsmanager", region: Optional[str] = None) -> Any:
    try:
        if region:
            return module.client(service, region=region)
        return module.client(service)
    except (BotoCoreError, ClientError) as e:
        module.fail_json_aws(e, msg="Failed to connect to AWS.")


def _format_secret(secret: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not secret:
        return {}
    result = camel_dict_to_snake_dict(secret)
    result.pop("response_metadata", None)
    if secret.get("Tags") is not None:
        result["tags_dict"] = boto3_tag_list_to_ansible_dict(secret["Tags"])
    return result


def _desired_secret_value(params: Dict[str, Any]) -> Tuple[str, Optional[str]]:
    value_key = "SecretBinary" if params.get("secret_type") == "binary" else "SecretString"
    return value_key, params.get("secret") or params.get("json_secret")


def _replica_to_boto(replica: Dict[str, Any]) -> Dict[str, str]:
    boto_replica = {"Region": replica["region"]}
    if replica.get("kms_key_id"):
        boto_replica["KmsKeyId"] = replica["kms_key_id"]
    return boto_replica


def _create_params(params: Dict[str, Any]) -> Dict[str, Any]:
    create_params = {}
    if params.get("description"):
        create_params["Description"] = params["description"]
    if params.get("kms_key_id"):
        create_params["KmsKeyId"] = params["kms_key_id"]
    if params.get("replica"):
        create_params["AddReplicaRegions"] = [_replica_to_boto(replica) for replica in params["replica"]]
    if params.get("tags"):
        create_params["Tags"] = ansible_dict_to_boto3_tag_list(params["tags"])
    value_key, value = _desired_secret_value(params)
    if value is not None:
        create_params[value_key] = value
    return create_params


def _secret_params_to_update(
    params: Dict[str, Any],
    current: Dict[str, Any],
    current_value: Optional[Dict[str, Any]],
    kms_key_needs_update: bool = False,
) -> Dict[str, Any]:
    """UpdateSecret parameters for the fields that differ. Unset options are not managed."""
    if not params.get("overwrite"):
        return {}

    params_to_update = {}
    description = params.get("description")
    if description is not None and description != current.get("Description", ""):
        params_to_update["Description"] = description

    if kms_key_needs_update:
        params_to_update["KmsKeyId"] = params["kms_key_id"]

    value_key, value = _desired_secret_value(params)
    if value is not None:
        desired_value = to_bytes(value) if value_key == "SecretBinary" else value
        if desired_value != (current_value or {}).get(value_key):
            params_to_update[value_key] = value

    return params_to_update


def _rotation_needs_update(params: Dict[str, Any], current: Dict[str, Any]) -> bool:
    lambda_arn = params.get("rotation_lambda")
    if not lambda_arn:
        return bool(current.get("RotationEnabled"))
    if not current.get("RotationEnabled"):
        return True
    if current.get("RotationLambdaARN") != lambda_arn:
        return True
    return current.get("RotationRules", {}).get("AutomaticallyAfterDays") != params.get("rotation_interval")


def _rotation_visible(params: Dict[str, Any], secret: Dict[str, Any]) -> bool:
    """Whether describe_secret shows the rotation state the options ask for."""
    lambda_arn = params.get("rotation_lambda")
    if not lambda_arn:
        return not secret.get("RotationEnabled")
    return bool(secret.get("RotationEnabled")) and secret.get("RotationLambdaARN") == lambda_arn


def _apply_rotation(client, params: Dict[str, Any], current: Optional[Dict[str, Any]] = None) -> None:
    lambda_arn = params.get("rotation_lambda")
    if not lambda_arn:
        cancel_rotate_secret(client, params["name"])
        return
    rotation_rules = {"AutomaticallyAfterDays": params.get("rotation_interval")}
    # Enabling rotation or changing the function rotates straight away; a schedule change alone doesn't.
    schedule_only = bool(current and current.get("RotationEnabled") and current.get("RotationLambdaARN") == lambda_arn)
    rotate_secret(client, params["name"], lambda_arn, rotation_rules, rotate_immediately=not schedule_only)


def _resource_policy_action(desired: Optional[str], current: Optional[str]) -> Optional[str]:
    """Returns "put", "delete" or None."""
    if desired is None:
        return "delete" if current else None
    if not current:
        return "put"
    if compare_policies(json.loads(current), json.loads(desired)):
        return "put"
    return None


def _tags_to_update(params: Dict[str, Any], current: Dict[str, Any]) -> Tuple[Dict[str, str], List[str]]:
    if params.get("tags") is None:
        return {}, []
    current_tags = boto3_tag_list_to_ansible_dict(current.get("Tags", []))
    return compare_aws_tags(current_tags, params["tags"], params.get("purge_tags"))


def _expected_tags(current: Dict[str, Any], tags_to_add: Dict[str, str], tags_to_remove: List[str]) -> Dict[str, str]:
    expected_tags = boto3_tag_list_to_ansible_dict(current.get("Tags", []))
    expected_tags.update(tags_to_add)
    for tag_key in tags_to_remove:
        expected_tags.pop(tag_key, None)
    # Round-trip through the boto3 format so the values match what describe_secret returns.
    return boto3_tag_list_to_ansible_dict(ansible_dict_to_boto3_tag_list(expected_tags))


def _replica_regions_to_update(
    desired: Optional[List[Dict[str, Any]]], current: Dict[str, Any]
) -> Tuple[List[Dict[str, str]], List[str]]:
    if desired is None:
        return [], []
    current_regions = {replica["Region"] for replica in current.get("ReplicationStatus", [])}
    desired_regions = {replica["region"] for replica in desired}
    regions_to_add = [_replica_to_boto(replica) for replica in desired if replica["region"] not in current_regions]
    regions_to_remove = sorted(current_regions - desired_regions)
    return regions_to_add, regions_to_remove


def _replicas_visible(desired: Optional[List[Dict[str, Any]]], secret: Dict[str, Any]) -> bool:
    """Whether describe_secret shows exactly the replica regions asked for (always true when not managed)."""
    if desired is None:
        return True
    current_regions = {replica.get("Region") for replica in secret.get("ReplicationStatus", [])}
    return current_regions == {replica["region"] for replica in desired}


def _wait_for_secret(
    client, secret_id: str, check: Callable[[Dict[str, Any]], bool], timeout: int
) -> Optional[Dict[str, Any]]:
    """Polls describe_secret until check() passes, and returns the response that passed it.

    A polling loop instead of a waiter: Secrets Manager reads are eventually consistent and can flip
    between old and new data after a write, so the module must return the very response that showed
    the change. A waiter can't hand that response back, and a follow-up describe can be stale.
    """
    deadline = time.time() + timeout
    while True:
        secret = describe_secret(client, secret_id)
        if secret is not None and check(secret):
            return secret
        if time.time() >= deadline:
            return None
        time.sleep(_POLL_DELAY)


def _is_replica_in_region(current: Dict[str, Any], region: str) -> bool:
    return any(replica.get("Region") == region for replica in current.get("ReplicationStatus", []))


def _wait_for_replicas_removed(client, module, regions: List[str]) -> Dict[str, Any]:
    wait_timeout = module.params.get("wait_timeout")
    updated = _wait_for_secret(
        client,
        module.params["name"],
        lambda secret: not any(_is_replica_in_region(secret, region) for region in regions),
        wait_timeout,
    )
    if updated is None:
        module.fail_json(
            msg=f"Timeout waiting for replica removal in {', '.join(regions)} to propagate after {wait_timeout} seconds"
        )
    return updated


def _is_primary_secret(current: Dict[str, Any]) -> bool:
    """describe_secret returns PrimaryRegion for both primaries and replicas; on a replica it differs
    from the region in the secret's own ARN."""
    primary_region = current.get("PrimaryRegion")
    if not primary_region:
        return True
    arn = parse_aws_arn(current.get("ARN") or "") or {}
    return arn.get("region") == primary_region


def _create(client, module) -> Dict[str, Any]:
    params = module.params
    if module.check_mode:
        return dict(changed=True, msg="Check mode: would have created secret.", secret={})

    name = params["name"]
    create_secret(client, name, **_create_params(params))
    if params.get("resource_policy"):
        put_resource_policy(client, name, params["resource_policy"])
    if params.get("rotation_lambda"):
        _apply_rotation(client, params)

    # describe_secret may not see the new secret, its rotation or its replicas straight away.
    wait_timeout = params.get("wait_timeout")
    created = _wait_for_secret(
        client,
        name,
        lambda secret: _rotation_visible(params, secret) and _replicas_visible(params.get("replica"), secret),
        wait_timeout,
    )
    if created is None:
        module.fail_json(msg=f"Timeout waiting for the new secret to become visible after {wait_timeout} seconds")
    return dict(changed=True, msg="Secret created.", secret=_format_secret(created))


def _update(client, module, current: Dict[str, Any]) -> Dict[str, Any]:
    params = module.params
    name = params["name"]
    changes = []

    restored = False
    if current.get("DeletedDate"):
        # The value and the resource policy of a secret scheduled for deletion can't be read.
        if module.check_mode:
            return dict(changed=True, msg="Check mode: would have restored secret.", secret=_format_secret(current))
        restore_secret(client, name)
        restored = True
        changes.append("restored")
        wait_timeout = params.get("wait_timeout")
        current = _wait_for_secret(client, name, lambda secret: not secret.get("DeletedDate"), wait_timeout)
        if current is None:
            module.fail_json(msg=f"Timeout waiting for secret restore to propagate after {wait_timeout} seconds")

    read_value = get_restored_secret_value if restored else get_secret_value
    read_policy = get_restored_resource_policy if restored else get_resource_policy

    value_key, value = _desired_secret_value(params)
    current_value = None
    if params.get("overwrite") and value is not None:
        current_value = read_value(client, name)

    kms_key_needs_update = params.get("overwrite") and _kms_key_needs_update(
        module, params.get("kms_key_id"), current.get("KmsKeyId")
    )
    secret_params_to_update = _secret_params_to_update(params, current, current_value, kms_key_needs_update)
    rotation_needs_update = _rotation_needs_update(params, current)
    policy_action = _resource_policy_action(params.get("resource_policy"), read_policy(client, name))
    tags_to_add, tags_to_remove = _tags_to_update(params, current)
    regions_to_add, regions_to_remove = _replica_regions_to_update(params.get("replica"), current)

    if "Description" in secret_params_to_update:
        changes.append("description")
    if "KmsKeyId" in secret_params_to_update:
        changes.append("KMS key")
    if value_key in secret_params_to_update:
        changes.append("value")
    if rotation_needs_update:
        changes.append("rotation")
    if policy_action:
        changes.append("resource policy")
    if tags_to_add or tags_to_remove:
        changes.append("tags")
    if regions_to_add or regions_to_remove:
        changes.append("replicas")

    if not changes:
        return dict(changed=False, msg="Secret already matches the desired state.", secret=_format_secret(current))
    if module.check_mode:
        return dict(
            changed=True,
            msg=f"Check mode: would have updated secret ({', '.join(changes)}).",
            secret=_format_secret(current),
        )

    if secret_params_to_update:
        update_secret(client, name, **secret_params_to_update)
    if rotation_needs_update:
        _apply_rotation(client, params, current)
    if policy_action == "put":
        put_resource_policy(client, name, params["resource_policy"])
    elif policy_action == "delete":
        delete_resource_policy(client, name)
    if tags_to_add:
        tag_secret(client, name, tags_to_add)
    if tags_to_remove:
        untag_secret(client, name, tags_to_remove)
    if regions_to_add:
        replicate_secret_to_regions(client, name, regions_to_add)
    if regions_to_remove:
        remove_regions_from_replication(client, name, regions_to_remove)

    # Secrets Manager is eventually consistent: wait for the changes to show in describe_secret.
    wait_timeout = params.get("wait_timeout")
    expected_description = secret_params_to_update.get("Description")
    expected_kms_key_id = secret_params_to_update.get("KmsKeyId")
    expected_tags = _expected_tags(current, tags_to_add, tags_to_remove) if tags_to_add or tags_to_remove else None

    replicas_changed = bool(regions_to_add or regions_to_remove)
    if (
        expected_description is None
        and expected_kms_key_id is None
        and expected_tags is None
        and not rotation_needs_update
        and not replicas_changed
        and not restored
    ):
        updated = describe_secret(client, name)
    else:

        def _changes_visible(secret: Dict[str, Any]) -> bool:
            if restored and secret.get("DeletedDate"):
                return False
            if expected_description is not None and secret.get("Description", "") != expected_description:
                return False
            if expected_kms_key_id is not None and not _same_kms_key(expected_kms_key_id, secret.get("KmsKeyId")):
                return False
            if expected_tags is not None and boto3_tag_list_to_ansible_dict(secret.get("Tags", [])) != expected_tags:
                return False
            if rotation_needs_update and not _rotation_visible(params, secret):
                return False
            if replicas_changed and not _replicas_visible(params.get("replica"), secret):
                return False
            return True

        updated = _wait_for_secret(client, name, _changes_visible, wait_timeout)
        if updated is None:
            module.fail_json(msg=f"Timeout waiting for secret updates to propagate after {wait_timeout} seconds")

    return dict(changed=True, msg=f"Secret updated ({', '.join(changes)}).", secret=_format_secret(updated))


def _ensure_present(client, module, current: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if current is None:
        return _create(client, module)
    return _update(client, module, current)


def _ensure_absent(client, module, current: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    name = module.params["name"]
    recovery_window = module.params.get("recovery_window")

    if current is None:
        return dict(changed=False, msg="Secret does not exist.", secret={})
    if current.get("DeletedDate") and recovery_window != 0:
        return dict(changed=False, msg="Secret is already scheduled for deletion.", secret=_format_secret(current))
    if module.check_mode:
        return dict(changed=True, msg="Check mode: would have deleted secret.", secret=_format_secret(current))

    response = delete_secret(client, name, recovery_window)
    if not response:
        return dict(changed=False, msg="Secret does not exist.", secret={})
    if recovery_window == 0:
        wait_for_secret_deleted(client, name, module.params.get("wait_timeout"))
        return dict(changed=True, msg="Secret deleted.", secret={})

    scheduled = dict(current, DeletedDate=response.get("DeletionDate"))
    return dict(
        changed=True,
        msg=f"Secret scheduled for deletion in {recovery_window} days.",
        secret=_format_secret(scheduled),
    )


def _promote_replica(client, module, current: Dict[str, Any]) -> Dict[str, Any]:
    name = module.params["name"]
    region = module.params["target_region"]

    if not _is_replica_in_region(current, region):
        return dict(changed=False, msg=f"No replica exists in region {region}.", secret=_format_secret(current))
    if module.check_mode:
        return dict(
            changed=True,
            msg=f"Check mode: would have promoted the replica in region {region}.",
            secret=_format_secret(current),
        )

    stop_replication_to_replica(_client(module, region=region), name)
    updated = _wait_for_replicas_removed(client, module, [region])
    return dict(
        changed=True,
        msg=f"Promoted the replica in region {region} to a standalone secret.",
        secret=_format_secret(updated),
    )


def _remove_replica_regions(client, module, current: Dict[str, Any]) -> Dict[str, Any]:
    name = module.params["name"]
    current_regions = {replica.get("Region") for replica in current.get("ReplicationStatus", [])}
    regions_to_remove = [region for region in module.params["remove_replica_regions"] if region in current_regions]

    if not regions_to_remove:
        return dict(changed=False, msg="No replicas exist in the specified regions.", secret=_format_secret(current))
    if module.check_mode:
        return dict(
            changed=True,
            msg=f"Check mode: would have removed replication to {', '.join(regions_to_remove)}.",
            secret=_format_secret(current),
        )

    remove_regions_from_replication(client, name, regions_to_remove)
    updated = _wait_for_replicas_removed(client, module, regions_to_remove)
    return dict(
        changed=True,
        msg=f"Removed replication to {', '.join(regions_to_remove)}.",
        secret=_format_secret(updated),
    )


def _ensure_replication_action(client, module, current: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    name = module.params["name"]
    if current is None:
        module.fail_json(
            msg=f"Secret '{name}' does not exist. Replication actions can only be performed on existing secrets."
        )
    if not _is_primary_secret(current):
        module.fail_json(
            msg="Replication actions must be performed from the primary region. "
            f"This secret is a replica with primary in region {current.get('PrimaryRegion')}."
        )
    if module.params["replication_action"] == "promote_replica":
        return _promote_replica(client, module, current)
    return _remove_replica_regions(client, module, current)


def _validate_params(module) -> None:
    params = module.params
    replication_action = params.get("replication_action")

    if params.get("state") == "absent" and replication_action:
        module.fail_json(
            msg="state=absent and replication_action are mutually exclusive. "
            "Use replication_action to manage replicas, or state=absent to delete the secret."
        )
    if params.get("target_region") is not None and replication_action != "promote_replica":
        module.fail_json(msg="target_region can only be used with replication_action=promote_replica")
    if params.get("remove_replica_regions") is not None and replication_action != "remove_regions":
        module.fail_json(msg="remove_replica_regions can only be used with replication_action=remove_regions")

    resource_policy = params.get("resource_policy")
    if params.get("state") == "present" and resource_policy is not None:
        try:
            json.loads(resource_policy)
        except (TypeError, ValueError) as e:
            module.fail_json(msg=f"Failed to parse resource policy as JSON: {e}")


def main() -> None:
    replica_args = dict(
        region=dict(type="str", required=True),
        kms_key_id=dict(type="str", required=False),
    )
    argument_spec = dict(
        name=dict(required=True),
        state=dict(choices=["present", "absent"], default="present"),
        overwrite=dict(type="bool", default=True),
        description=dict(type="str"),
        replica=dict(type="list", elements="dict", options=replica_args),
        kms_key_id=dict(),
        secret_type=dict(choices=["binary", "string"], default="string"),
        secret=dict(default="", no_log=True),
        json_secret=dict(type="json", no_log=True),
        resource_policy=dict(type="json", default=None),
        tags=dict(type="dict", default=None, aliases=["resource_tags"]),
        purge_tags=dict(type="bool", default=True),
        rotation_lambda=dict(),
        rotation_interval=dict(type="int", default=30),
        recovery_window=dict(type="int", default=30),
        replication_action=dict(type="str", choices=["promote_replica", "remove_regions"]),
        target_region=dict(type="str"),
        remove_replica_regions=dict(type="list", elements="str"),
        wait_timeout=dict(type="int", default=60),
    )

    module = AnsibleAWSModule(
        argument_spec=argument_spec,
        mutually_exclusive=[["secret", "json_secret"], ["replica", "replication_action"]],
        required_if=[
            ("replication_action", "promote_replica", ["target_region"]),
            ("replication_action", "remove_regions", ["remove_replica_regions"]),
        ],
        supports_check_mode=True,
    )
    _validate_params(module)

    try:
        client = _client(module)
        current = describe_secret(client, module.params["name"])
        if module.params.get("replication_action"):
            result = _ensure_replication_action(client, module, current)
        elif module.params.get("state") == "absent":
            result = _ensure_absent(client, module, current)
        else:
            result = _ensure_present(client, module, current)
    except AnsibleAWSError as e:
        module.fail_json_aws_error(e)

    module.exit_json(**result)


if __name__ == "__main__":
    main()
