#!/usr/bin/python

# Copyright: Ansible Project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: ecs_attribute
version_added: 1.0.0
short_description: Manage Amazon ECS container instance attributes
description:
  - Creates, updates, and deletes custom attributes of an Amazon ECS container instance.
  - Task placement constraints and strategies can use the attributes, for example V(attribute:flavor == test).
author:
  - Andrej Svenke (@anryko)
options:
  cluster:
    description:
      - The short name or full Amazon Resource Name (ARN) of the cluster that contains the container instance.
    required: true
    type: str
  state:
    description:
      - The desired state of the attributes.
      - With V(present), the attributes are created, and the value of the ones that exist is replaced when it differs.
      - With V(absent), the attributes are deleted by name. The value is not compared.
    default: present
    choices: ["present", "absent"]
    type: str
  attributes:
    description:
      - The attributes to manage.
      - Each item is one of
        a dictionary with the keys C(name) and C(value),
        a dictionary with a single key, which is the name of the attribute, and its value,
        or a string, which is the name of an attribute without a value.
      - A dictionary with only the key C(name) is not a name and value dictionary. It is the attribute called V(name),
        with the given value. To set an attribute without a value, give C(value) as well, as V(null), or use a string. The module warns about it.
      - The name has up to 128 letters, numbers, hyphens, underscores, periods and forward slashes.
      - The value has up to 128 letters, numbers, hyphens, underscores, periods, at signs, forward slashes, backslashes,
        colons and spaces, and it cannot start or end with a space.
      - With O(state=present), at most 10 attributes can be given, because a container instance has at most 10 custom
        attributes. With O(state=absent), any number of names can be given.
    required: true
    type: list
    elements: raw
  ec2_instance_id:
    description:
      - The ID of the EC2 instance that is registered as the container instance of the cluster.
    required: true
    type: str
notes:
  - Requires the C(ecs:ListContainerInstances), C(ecs:DescribeContainerInstances), C(ecs:PutAttributes) and
    C(ecs:DeleteAttributes) IAM permissions.
  - With O(state=absent), the module reports no change, and a warning, when the cluster does not exist or the EC2 instance
    is not registered in it. With O(state=present), the module fails.
attributes:
  check_mode:
    support: full
    description: Can run in check mode and report what would change without changing the target.
  diff_mode:
    support: none
    description: Does not return details on what has changed.
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.boto3
"""

EXAMPLES = r"""
# Note: These examples do not set authentication details, see the AWS Guide for details.

- name: Set attributes
  community.aws.ecs_attribute:
    state: present
    cluster: "test-cluster"
    ec2_instance_id: "{{ ec2_id }}"
    attributes:
      - flavor: "test"
      - migrated

- name: Set an attribute with the name and value keys
  community.aws.ecs_attribute:
    cluster: "test-cluster"
    ec2_instance_id: "{{ ec2_id }}"
    attributes:
      - name: "flavor"
        value: "production"

- name: Delete attributes
  community.aws.ecs_attribute:
    state: absent
    cluster: "test-cluster"
    ec2_instance_id: "{{ ec2_id }}"
    attributes:
      - flavor: "test"
      - migrated
"""

RETURN = r"""
msg:
  description: A message describing the changes made, or the changes that would have been made in check mode.
  returned: always
  type: str
  sample: "Updated attributes flavor, migrated of EC2 instance i-0123456789abcdef0 in cluster test-cluster."
attributes:
  description:
    - The requested attributes as they are on the container instance after the module ran.
    - Empty when the container instance was not found.
  returned: always
  type: list
  elements: dict
  contains:
    cluster:
      description: The value of O(cluster).
      returned: when the container instance was found
      type: str
      sample: "test-cluster"
    ec2_instance_id:
      description: The value of O(ec2_instance_id).
      returned: when the container instance was found
      type: str
      sample: "i-0123456789abcdef0"
    attributes:
      description:
        - The attributes named in O(attributes) that exist on the container instance.
        - Always empty with O(state=absent).
      returned: when the container instance was found
      type: list
      elements: dict
      contains:
        name:
          description: The name of the attribute.
          type: str
          sample: "flavor"
        value:
          description: The value of the attribute, or V(null) when it has none.
          type: str
          sample: "test"
"""

from typing import Any
from typing import Dict
from typing import List
from typing import NoReturn
from typing import Optional

try:
    import botocore
except ImportError:
    pass  # Handled by AnsibleAWSModule

from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError

from ansible_collections.community.aws.plugins.module_utils.ecs import delete_attributes
from ansible_collections.community.aws.plugins.module_utils.ecs import describe_container_instances
from ansible_collections.community.aws.plugins.module_utils.ecs import find_container_instance
from ansible_collections.community.aws.plugins.module_utils.ecs import update_attributes
from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule

# PutAttributes accepts at most 10 attributes per call, and an instance holds at most 10 custom ones, so a larger
# request can never succeed. It is rejected before any call, rather than applied in part. Nothing is rejected for
# state=absent, which only deletes the attributes that exist on the instance.
MAX_ATTRIBUTES = 10
TARGET_TYPE = "container-instance"
# A container instance in one of these statuses is on its way out, or never made it in.
UNUSABLE_STATUSES = ("DEREGISTERING", "REGISTRATION_FAILED")


def _parse_attributes(attributes: List[Any]) -> List[Dict[str, Optional[str]]]:
    """Normalise the accepted forms into name/value dicts, the last of duplicated names winning.

    Raises ValueError for anything that is not a name, a single-key dict or a name/value dict of strings.
    """
    parsed: Dict[str, Optional[str]] = {}
    for item in attributes:
        if isinstance(item, str):
            name, value = item, None
        elif isinstance(item, dict) and set(item) == {"name", "value"}:
            name, value = item["name"], item["value"]
        elif isinstance(item, dict) and len(item) == 1:
            ((name, value),) = item.items()
        else:
            raise ValueError(f"Incorrect attribute format - {item}")
        if not isinstance(name, str) or not (value is None or isinstance(value, str)):
            raise ValueError(f"The name and the value of an attribute must be strings - {item}")
        parsed[name] = value
    return [dict(name=name, value=value) for name, value in parsed.items()]


def _lone_name_warnings(attributes: List[Any]) -> List[str]:
    """A warning for each dict whose only key is name: it is the attribute called name, not a name and value dict."""
    return [
        f"The attribute {item} is the attribute called 'name' with the value '{item['name']}', not a name and value "
        f"dictionary. To set the attribute called '{item['name']}' without a value, add 'value' set to null, or use "
        f"'{item['name']}' as a string."
        for item in attributes
        if isinstance(item, dict) and set(item) == {"name"} and isinstance(item["name"], str)
    ]


def _attribute_objects(
    instance_arn: str, attributes: List[Dict[str, Optional[str]]], with_value: bool
) -> List[Dict[str, str]]:
    """The attributes in the API shape. DeleteAttributes ignores the value, so it is left out."""
    objects = []
    for attribute in attributes:
        item = dict(targetType=TARGET_TYPE, targetId=instance_arn, name=attribute["name"])
        if with_value and attribute["value"] is not None:
            item["value"] = attribute["value"]
        objects.append(item)
    return objects


def _existing_attributes(instance: Dict[str, Any], desired: List[Dict[str, Optional[str]]]) -> Dict[str, Optional[str]]:
    """The attributes of the instance whose names are in desired, as {name: value}."""
    names = {attribute["name"] for attribute in desired}
    return {item["name"]: item.get("value") for item in instance.get("attributes", []) if item["name"] in names}


def _result(module, attributes: List[Dict[str, Optional[str]]]) -> List[Dict[str, Any]]:
    return [
        dict(
            cluster=module.params["cluster"],
            ec2_instance_id=module.params["ec2_instance_id"],
            attributes=attributes,
        )
    ]


def _exit(module, changed: bool, msg: str, attributes: List[Dict[str, Optional[str]]]) -> NoReturn:
    module.exit_json(changed=changed, msg=msg, attributes=_result(module, attributes))


def _describe(module) -> str:
    return f"EC2 instance {module.params['ec2_instance_id']} in cluster {module.params['cluster']}"


def _names(attributes: List[Dict[str, Optional[str]]]) -> str:
    return ", ".join(attribute["name"] for attribute in attributes)


def _check_attribute_limit(module, desired: List[Dict[str, Optional[str]]]) -> None:
    """Fail before any call when more attributes are to be set than a container instance can hold."""
    if module.params["state"] == "present" and len(desired) > MAX_ATTRIBUTES:
        module.fail_json(
            changed=False,
            msg=f"At most {MAX_ATTRIBUTES} attributes can be set on a container instance, {len(desired)} were given.",
            attributes=[],
        )


def _instance_not_found(module) -> NoReturn:
    msg = f"{_describe(module)} was not found: the instance is not registered in the cluster, or the cluster does not exist."
    if module.params["state"] == "absent":
        module.warn(msg)
        module.exit_json(changed=False, msg=msg, attributes=[])
    module.fail_json(changed=False, msg=msg, attributes=[])


def _container_instance_status_check(module, instance: Dict[str, Any]) -> None:
    """A container instance that is being deregistered, or failed to register, cannot take attributes."""
    status = instance.get("status")
    if status not in UNUSABLE_STATUSES:
        return
    msg = f"The container instance of {_describe(module)} has status {status}."
    if module.params["state"] == "absent":
        module.exit_json(changed=False, msg=f"{msg} Its attributes are not touched.", attributes=[])
    module.fail_json(changed=False, msg=msg, attributes=[])


def ensure_present(client, module, instance: Dict[str, Any], desired: List[Dict[str, Optional[str]]]) -> NoReturn:
    cluster = module.params["cluster"]
    existing = _existing_attributes(instance, desired)
    attributes_to_put = [
        attribute
        for attribute in desired
        if attribute["name"] not in existing or existing[attribute["name"]] != attribute["value"]
    ]
    if not attributes_to_put:
        _exit(module, False, f"No changes needed for the attributes of {_describe(module)}.", desired)

    summary = f"attributes {_names(attributes_to_put)} of {_describe(module)}"
    if module.check_mode:
        _exit(module, True, f"Check mode: would have updated {summary}.", desired)

    update_attributes(client, cluster, _attribute_objects(instance["containerInstanceArn"], attributes_to_put, True))

    # Read the instance back, so that the result is what AWS holds.
    current = describe_container_instances(client, cluster, [instance["containerInstanceArn"]])
    after = _existing_attributes(current[0], desired) if current else {}
    # In the order of the request, as when nothing changes, whatever the order AWS returns them in.
    attributes = [
        dict(name=attribute["name"], value=after[attribute["name"]])
        for attribute in desired
        if attribute["name"] in after
    ]
    _exit(module, True, f"Updated {summary}.", attributes)


def ensure_absent(client, module, instance: Dict[str, Any], desired: List[Dict[str, Optional[str]]]) -> NoReturn:
    cluster = module.params["cluster"]
    existing = _existing_attributes(instance, desired)
    attributes_to_delete = [attribute for attribute in desired if attribute["name"] in existing]
    if not attributes_to_delete:
        _exit(module, False, f"No changes needed for the attributes of {_describe(module)}.", [])

    summary = f"attributes {_names(attributes_to_delete)} of {_describe(module)}"
    if module.check_mode:
        _exit(module, True, f"Check mode: would have deleted {summary}.", [])

    delete_attributes(
        client, cluster, _attribute_objects(instance["containerInstanceArn"], attributes_to_delete, False)
    )
    _exit(module, True, f"Deleted {summary}.", [])


def main() -> None:
    argument_spec = dict(
        state=dict(default="present", choices=["present", "absent"]),
        cluster=dict(required=True, type="str"),
        ec2_instance_id=dict(required=True, type="str"),
        attributes=dict(required=True, type="list", elements="raw"),
    )

    module = AnsibleAWSModule(argument_spec=argument_spec, supports_check_mode=True)

    try:
        desired = _parse_attributes(module.params["attributes"])
    except ValueError as e:
        module.fail_json(changed=False, msg=str(e), attributes=[])
    _check_attribute_limit(module, desired)
    for warning in _lone_name_warnings(module.params["attributes"]):
        module.warn(warning)

    try:
        client = module.client("ecs")
        instance = find_container_instance(client, module.params["cluster"], module.params["ec2_instance_id"])
        if instance is None:
            _instance_not_found(module)
        _container_instance_status_check(module, instance)
        if module.params["state"] == "present":
            ensure_present(client, module, instance, desired)
        else:
            ensure_absent(client, module, instance, desired)
    except (botocore.exceptions.ClientError, botocore.exceptions.BotoCoreError) as e:
        module.fail_json_aws(e, msg="Failed to connect to AWS.")
    except AnsibleAWSError as e:
        module.fail_json_aws_error(e)


if __name__ == "__main__":
    main()
