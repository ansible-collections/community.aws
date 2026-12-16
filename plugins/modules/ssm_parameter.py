#!/usr/bin/python

# Copyright: (c) 2017, Ansible Project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: ssm_parameter
version_added: 1.0.0
short_description: Manage key-value pairs in AWS Systems Manager Parameter Store
description:
  - Creates, updates and deletes parameters in AWS Systems Manager (SSM) Parameter Store.
  - Prior to release 5.0.0 this module was called C(community.aws.aws_ssm_parameter_store).
    The usage did not change.
options:
  name:
    description:
      - Name of the parameter.
    required: true
    type: str
  description:
    description:
      - Description of the parameter.
      - When not set, the description of an existing parameter is left unchanged.
      - Set to an empty string to remove the description of an existing parameter.
    required: false
    type: str
  value:
    description:
      - Value of the parameter.
      - Required to create a parameter. When not set, the value of an existing parameter is left unchanged.
      - The value is treated as a secret unless O(mask_value=false), see O(mask_value).
    required: false
    type: str
  mask_value:
    description:
      - Whether to treat O(value) as a secret.
      - Since ansible-core 2.22, the value of a secret option is masked wherever it appears in the
        output of the rest of the run, also inside longer words and numbers.
      - Set to V(false) when O(value) is not a secret, so that it does not mask unrelated output.
      - Ignored when O(string_type=SecureString). The value of a V(SecureString) parameter is always
        treated as a secret.
    type: bool
    default: true
    version_added: 13.0.0
  state:
    description:
      - Whether the parameter should exist or not.
    required: false
    choices: ['present', 'absent']
    default: present
    type: str
  string_type:
    description:
      - Type of the parameter.
    required: false
    choices: ['String', 'StringList', 'SecureString']
    default: String
    type: str
    aliases: ['type']
  decryption:
    description:
      - This option has no effect. The value of an existing parameter is always decrypted, to compare
        it with O(value).
      - This option is deprecated and will be removed in release 14.0.0.
    type: bool
    required: false
  key_id:
    description:
      - The AWS KMS key to encrypt a V(SecureString) parameter with, as a key ID, key ARN, alias name or
        alias ARN.
      - Only used when O(string_type=SecureString).
      - When not set, a new parameter is encrypted with the AWS managed key V(alias/aws/ssm), and the key
        of an existing parameter is left unchanged.
      - Prior to release 13.0.0 this option defaulted to V(alias/aws/ssm).
    required: false
    type: str
  overwrite_value:
    description:
      - When to update an existing parameter.
      - V(never) leaves an existing parameter unchanged. O(tags) are still applied.
      - V(changed) updates the parameter when O(value), O(string_type), O(description), O(tier) or
        O(key_id) differ from the existing parameter.
      - V(always) updates the parameter on every run, which creates a new version of it.
    required: false
    choices: ['never', 'changed', 'always']
    default: changed
    type: str
  tier:
    description:
      - Parameter Store tier of the parameter.
      - When not set, a new parameter is created in the V(Standard) tier, and the tier of an existing
        parameter is left unchanged.
      - A parameter cannot be moved from the V(Advanced) tier back to the V(Standard) tier.
      - With V(Intelligent-Tiering), AWS chooses the tier. The tier of an existing parameter is then
        not compared.
      - Prior to release 13.0.0 this option defaulted to V(Standard).
    required: false
    choices: ['Standard', 'Advanced', 'Intelligent-Tiering']
    type: str
    version_added: 1.5.0
attributes:
  check_mode:
    support: full
    description: Can run in check mode and report what would change without changing the target.
  diff_mode:
    support: none
    description: Does not return details on what has changed.
seealso:
  - plugin: amazon.aws.ssm_parameter
    plugin_type: lookup
    description: Look up the value of a parameter.
author:
  - "Davinder Pal (@116davinder) <dpsangwal@gmail.com>"
  - "Nathan Webster (@nathanwebsterdotme)"
  - "Bill Wang (@ozbillwang) <ozbillwang@gmail.com>"
  - "Michael De La Rue (@mikedlr)"
notes:
  - Support for O(tags) and O(purge_tags) was added in release 5.3.0.
  - Requires the IAM permissions C(ssm:DescribeParameters), C(ssm:GetParameter), C(ssm:PutParameter),
    C(ssm:DeleteParameter), C(ssm:ListTagsForResource), C(ssm:AddTagsToResource) and
    C(ssm:RemoveTagsFromResource).
  - A V(SecureString) parameter also requires C(kms:Decrypt), and C(kms:Encrypt) (V(Standard) tier) or
    C(kms:GenerateDataKey) (V(Advanced) tier), on its key. Comparing two different forms of the same
    O(key_id) requires C(kms:DescribeKey).
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.boto3
  - amazon.aws.tags
"""

EXAMPLES = r"""
- name: Create or update key/value pair in AWS SSM parameter store
  community.aws.ssm_parameter:
    name: "Hello"
    description: "This is your first key"
    value: "World"

- name: Create or update a non-secret value, without masking it in later output
  community.aws.ssm_parameter:
    name: "/example/instance-count"
    value: "3"
    mask_value: false

- name: Delete the key
  community.aws.ssm_parameter:
    name: "Hello"
    state: absent

- name: Create or update secure key/value pair with default KMS key (aws/ssm)
  community.aws.ssm_parameter:
    name: "Hello"
    description: "This is your first key"
    string_type: "SecureString"
    value: "World"

- name: Create or update secure key/value pair with nominated KMS key
  community.aws.ssm_parameter:
    name: "Hello"
    description: "This is your first key"
    string_type: "SecureString"
    key_id: "alias/demo"
    value: "World"

- name: Always update a parameter store value and create a new version
  community.aws.ssm_parameter:
    name: "overwrite_example"
    description: "This example will always overwrite the value"
    string_type: "String"
    value: "Test1234"
    overwrite_value: "always"

- name: Create or update key/value pair in AWS SSM parameter store with tier
  community.aws.ssm_parameter:
    name: "Hello"
    description: "This is your first key"
    value: "World"
    tier: "Advanced"

- name: Read the value with the amazon.aws.ssm_parameter lookup plugin
  ansible.builtin.debug:
    msg: "{{ lookup('amazon.aws.ssm_parameter', 'Hello') }}"

- name: Create or update key/value pair in AWS SSM parameter store with tags
  community.aws.ssm_parameter:
    name: "Hello"
    description: "This is your first key"
    value: "World"
    tags:
      Environment: "dev"
      Version: "1.0"
      Confidentiality: "low"
      Tag With Space: "foo bar"

- name: Add or update a tag on an existing parameter without removing existing tags
  community.aws.ssm_parameter:
    name: "Hello"
    purge_tags: false
    tags:
      Contact: "person1"

- name: Delete all tags on an existing parameter
  community.aws.ssm_parameter:
    name: "Hello"
    tags: {}
"""

RETURN = r"""
msg:
  description: A message describing what the module did, or would have done in check mode.
  type: str
  returned: always
  sample: "Parameter updated (value, description)."
parameter_metadata:
  description:
    - Information about the parameter.
    - Does not include the value of the parameter, as this can be sensitive information.
    - Empty when the parameter does not exist, after it was deleted, and in check mode when it would
      have been created.
  type: dict
  returned: always
  contains:
    allowed_pattern:
      description: The regular expression the value of the parameter must match.
      type: str
      returned: when the parameter has an allowed pattern
      sample: "^\\d+$"
    arn:
      description: The ARN of the parameter.
      type: str
      returned: when the parameter exists
      sample: "arn:aws:ssm:us-east-1:123456789012:parameter/Hello"
      version_added: 13.0.0
    data_type:
      description: The data type of the parameter.
      type: str
      returned: when the parameter exists
      sample: "text"
    description:
      description: The description of the parameter.
      type: str
      returned: when the parameter has a description
      sample: "This is your first key"
    key_id:
      description: The alias or ID of the KMS key used to encrypt the parameter.
      type: str
      returned: when the parameter is a V(SecureString)
      sample: "alias/aws/ssm"
      version_added: 13.0.0
    last_modified_date:
      description: The date and time the parameter was last modified.
      type: str
      returned: when the parameter exists
      sample: "2022-06-20T09:56:58.573000+00:00"
    last_modified_user:
      description: The ARN of the user who last modified the parameter.
      type: str
      returned: when the parameter exists
      sample: "arn:aws:sts::123456789012:assumed-role/example-role/session=example"
    name:
      description: The name of the parameter.
      type: str
      returned: when the parameter exists
      sample: "Hello"
    policies:
      description: The policies attached to the parameter.
      type: list
      elements: dict
      returned: when the parameter exists
      contains:
        policy_text:
          description: The JSON text of the policy.
          type: str
          returned: always
          sample: '{"Type":"Expiration","Version":"1.0","Attributes":{"Timestamp":"2030-12-02T21:34:33.000Z"}}'
        policy_type:
          description: The type of the policy.
          type: str
          returned: always
          sample: "Expiration"
        policy_status:
          description: The status of the policy.
          type: str
          returned: always
          sample: "Pending"
    tier:
      description: The tier of the parameter.
      type: str
      returned: when the parameter exists
      sample: "Standard"
    type:
      description: The type of the parameter.
      type: str
      returned: when the parameter exists
      sample: "String"
    version:
      description: The version number of the parameter.
      type: int
      returned: when the parameter exists
      sample: 3
    tags:
      description: The tags of the parameter, as a dictionary.
      type: dict
      returned: when the parameter exists
      sample: {"MyTagName": "Some Value"}
      version_added: 5.3.0
"""

from typing import Any
from typing import Dict
from typing import List
from typing import Optional
from typing import Tuple

try:
    from botocore.exceptions import BotoCoreError
    from botocore.exceptions import ClientError
except ImportError:
    pass  # Handled by AnsibleAWSModule

from ansible.module_utils import basic
from ansible.module_utils.common.dict_transformations import camel_dict_to_snake_dict
from ansible.module_utils.parsing.convert_bool import boolean

from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError
from ansible_collections.amazon.aws.plugins.module_utils.tagging import ansible_dict_to_boto3_tag_list
from ansible_collections.amazon.aws.plugins.module_utils.tagging import compare_aws_tags

from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule
from ansible_collections.community.aws.plugins.module_utils.ssm import create_parameter
from ansible_collections.community.aws.plugins.module_utils.ssm import create_parameter_tags
from ansible_collections.community.aws.plugins.module_utils.ssm import delete_parameter
from ansible_collections.community.aws.plugins.module_utils.ssm import delete_parameter_tags
from ansible_collections.community.aws.plugins.module_utils.ssm import describe_parameter
from ansible_collections.community.aws.plugins.module_utils.ssm import get_kms_key_arn
from ansible_collections.community.aws.plugins.module_utils.ssm import get_parameter
from ansible_collections.community.aws.plugins.module_utils.ssm import list_parameter_tags
from ansible_collections.community.aws.plugins.module_utils.ssm import update_parameter
from ansible_collections.community.aws.plugins.module_utils.ssm import wait_for_parameter_deleted
from ansible_collections.community.aws.plugins.module_utils.ssm import wait_for_parameter_exists
from ansible_collections.community.aws.plugins.module_utils.ssm import wait_for_parameter_version

_AWS_MANAGED_KMS_KEY = "alias/aws/ssm"
_DEFAULT_TIER = "Standard"
_INTELLIGENT_TIERING = "Intelligent-Tiering"


def _value_is_secret(raw_params: Optional[Dict[str, Any]]) -> bool:
    """Decides whether O(value) is no_log. no_log is part of the argument spec, so this runs on the raw
    task arguments, before AnsibleModule validates them. Anything unexpected keeps the value masked."""
    params = raw_params or {}
    if params.get("string_type", params.get("type")) == "SecureString":
        return True
    try:
        return boolean(params.get("mask_value", True), strict=True)
    except TypeError:
        return True


def _argument_spec(raw_params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    return dict(
        name=dict(required=True),
        description=dict(),
        value=dict(required=False, no_log=_value_is_secret(raw_params)),
        mask_value=dict(type="bool", default=True),
        state=dict(default="present", choices=["present", "absent"]),
        string_type=dict(default="String", choices=["String", "StringList", "SecureString"], aliases=["type"]),
        decryption=dict(type="bool", removed_in_version="14.0.0", removed_from_collection="community.aws"),
        key_id=dict(),
        overwrite_value=dict(default="changed", choices=["never", "changed", "always"]),
        tier=dict(choices=["Standard", "Advanced", _INTELLIGENT_TIERING]),
        tags=dict(type="dict", aliases=["resource_tags"]),
        purge_tags=dict(type="bool", default=True),
    )


def _client(module, service: str = "ssm") -> Any:
    try:
        return module.client(service)
    except (BotoCoreError, ClientError) as e:
        module.fail_json_aws(e, msg="Failed to connect to AWS.")


def _format_parameter(parameter: Optional[Dict[str, Any]], tags: Dict[str, str]) -> Dict[str, Any]:
    if not parameter:
        return {}
    result = camel_dict_to_snake_dict(parameter)
    result["tags"] = tags
    return result


def _describe(client, name: str) -> Dict[str, Any]:
    parameter = describe_parameter(client, name)
    if parameter is None:
        return {}
    return _format_parameter(parameter, list_parameter_tags(client, name))


def _same_kms_key(desired: str, current: Optional[str]) -> bool:
    """Compares two KeyId strings, without resolving them."""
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
        desired_arn = get_kms_key_arn(kms_client, desired)
        current_arn = get_kms_key_arn(kms_client, current or _AWS_MANAGED_KMS_KEY)
    except AnsibleAWSError as e:
        module.warn(f"Unable to compare KMS keys {desired!r} and {current!r}, assuming they differ: {e}")
        return True
    return desired_arn is None or desired_arn != current_arn


def _create_params(params: Dict[str, Any]) -> Dict[str, Any]:
    create = dict(Value=params["value"], Type=params["string_type"], Tier=params["tier"] or _DEFAULT_TIER)
    if params["description"]:
        create["Description"] = params["description"]
    if params["string_type"] == "SecureString":
        create["KeyId"] = params["key_id"] or _AWS_MANAGED_KMS_KEY
    if params["tags"]:
        create["Tags"] = ansible_dict_to_boto3_tag_list(params["tags"])
    return create


def _properties_to_update(module, current: Dict[str, Any], stored: Optional[Dict[str, Any]]) -> List[str]:
    """Lists the properties of an existing parameter that differ from the task. `stored` is the
    get_parameter response, only needed when O(value) is set."""
    params = module.params
    overwrite_value = params["overwrite_value"]
    if overwrite_value == "never":
        return []

    properties_to_update = []
    if params["value"] is not None and (stored is None or stored.get("Value") != params["value"]):
        properties_to_update.append("value")
    if current.get("Type") != params["string_type"]:
        properties_to_update.append("type")
    if params["description"] is not None and params["description"] != current.get("Description", ""):
        properties_to_update.append("description")

    desired_tier = params["tier"]
    current_tier = current.get("Tier")
    if desired_tier == _DEFAULT_TIER and current_tier == "Advanced":
        module.fail_json(
            msg=(
                f"Parameter {params['name']} is in the Advanced tier and cannot be moved back to the "
                "Standard tier. Delete and recreate it instead."
            )
        )
    if desired_tier not in (None, _INTELLIGENT_TIERING) and desired_tier != current_tier:
        properties_to_update.append("tier")

    if params["string_type"] == "SecureString" and current.get("Type") == "SecureString":
        if _kms_key_needs_update(module, params["key_id"], current.get("KeyId")):
            properties_to_update.append("key_id")

    if overwrite_value == "always" and not properties_to_update:
        properties_to_update.append("overwrite_value=always")
    return properties_to_update


def _update_params(params: Dict[str, Any], current: Dict[str, Any], stored: Dict[str, Any]) -> Dict[str, Any]:
    """PutParameter replaces the whole parameter, so what the task leaves unset is copied from the
    existing parameter instead of being reset to the API defaults."""
    update = dict(
        Value=params["value"] if params["value"] is not None else stored["Value"],
        Type=params["string_type"],
        Tier=params["tier"] or current.get("Tier") or _DEFAULT_TIER,
    )
    description = params["description"] if params["description"] is not None else current.get("Description")
    if description is not None:
        update["Description"] = description
    if params["string_type"] == "SecureString":
        update["KeyId"] = params["key_id"] or current.get("KeyId") or _AWS_MANAGED_KMS_KEY
    for key in ("AllowedPattern", "DataType"):
        if current.get(key):
            update[key] = current[key]
    return update


def _tags_to_update(params: Dict[str, Any], current_tags: Dict[str, str]) -> Tuple[Dict[str, str], List[str]]:
    if params["tags"] is None:
        return {}, []
    return compare_aws_tags(current_tags, params["tags"], params["purge_tags"])


def _create(client, module) -> Dict[str, Any]:
    params = module.params
    name = params["name"]
    if params["value"] is None:
        module.fail_json(msg=f"Parameter {name} does not exist, value is required to create it.")
    if module.check_mode:
        return dict(changed=True, msg="Check mode: would have created parameter.", parameter_metadata={})

    create_parameter(client, name, **_create_params(params))
    wait_for_parameter_exists(client, name)
    return dict(changed=True, msg="Parameter created.", parameter_metadata=_describe(client, name))


def _update(client, module, current: Dict[str, Any]) -> Dict[str, Any]:
    params = module.params
    name = params["name"]
    current_tags = list_parameter_tags(client, name)

    stored = None
    if params["overwrite_value"] != "never" and params["value"] is not None:
        stored = get_parameter(client, name)
    properties_to_update = _properties_to_update(module, current, stored)
    tags_to_add, tags_to_remove = _tags_to_update(params, current_tags)

    changes = list(properties_to_update)
    if tags_to_add or tags_to_remove:
        changes.append("tags")
    if not changes:
        return dict(
            changed=False,
            msg="Parameter is up to date.",
            parameter_metadata=_format_parameter(current, current_tags),
        )
    if module.check_mode:
        return dict(
            changed=True,
            msg=f"Check mode: would have updated parameter ({', '.join(changes)}).",
            parameter_metadata=_format_parameter(current, current_tags),
        )

    if properties_to_update:
        if stored is None:
            stored = get_parameter(client, name)
        if stored is None:
            module.fail_json(msg=f"Parameter {name} was deleted while it was being updated.")
        response = update_parameter(client, name, **_update_params(params, current, stored))
        wait_for_parameter_version(client, name, response["Version"])
    if tags_to_add:
        create_parameter_tags(client, name, tags_to_add)
    if tags_to_remove:
        delete_parameter_tags(client, name, tags_to_remove)

    return dict(
        changed=True,
        msg=f"Parameter updated ({', '.join(changes)}).",
        parameter_metadata=_describe(client, name),
    )


def _ensure_present(client, module, current: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if current is None:
        return _create(client, module)
    return _update(client, module, current)


def _ensure_absent(client, module, current: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    name = module.params["name"]
    if current is None:
        return dict(changed=False, msg="Parameter does not exist.", parameter_metadata={})
    if module.check_mode:
        return dict(changed=True, msg="Check mode: would have deleted parameter.", parameter_metadata={})

    if not delete_parameter(client, name):
        return dict(changed=False, msg="Parameter does not exist.", parameter_metadata={})
    wait_for_parameter_deleted(client, name)
    return dict(changed=True, msg="Parameter deleted.", parameter_metadata={})


def main() -> None:
    module = AnsibleAWSModule(
        argument_spec=_argument_spec(basic._load_params()),
        supports_check_mode=True,
    )

    try:
        client = _client(module)
        current = describe_parameter(client, module.params["name"])
        if module.params["state"] == "absent":
            result = _ensure_absent(client, module, current)
        else:
            result = _ensure_present(client, module, current)
    except AnsibleAWSError as e:
        module.fail_json_aws_error(e)

    module.exit_json(**result)


if __name__ == "__main__":
    main()
