#!/usr/bin/python

# Copyright (c) 2022 Ansible Project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: eks_fargate_profile
version_added: 4.0.0
short_description: Manage Amazon EKS Fargate profiles
description:
  - Creates and deletes Amazon Elastic Kubernetes Service (EKS) Fargate profiles, and updates their tags.
  - A Fargate profile cannot be changed after it is created, apart from its tags. Changing
    O(pod_execution_role_arn), O(subnets) or O(selectors) of an existing profile fails. Delete the
    profile and create it again instead.
  - EKS creates or deletes only one Fargate profile of a cluster at a time. Before it creates or deletes
    a profile, the module always waits for the other profiles of the cluster that are being created or
    deleted, whatever O(wait) is set to.
author:
  - Tiago Jarra (@tjarra)
options:
  fargate_profile_name:
    description:
      - Name of the Fargate profile.
      - Prior to release 13.0.0 this option was called O(name), which is kept as an alias.
    required: true
    type: str
    aliases: ["name"]
  cluster_name:
    description:
      - Name of the EKS cluster the Fargate profile belongs to.
    required: true
    type: str
  pod_execution_role_arn:
    description:
      - ARN of the IAM pod execution role that the pods running on the Fargate profile use.
      - Required when O(state=present).
      - Prior to release 13.0.0 this option was called O(role_arn), which is kept as an alias.
    type: str
    aliases: ["role_arn"]
  subnets:
    description:
      - IDs of the subnets to launch the pods in.
      - Only private subnets, with no direct route to an internet gateway, are accepted.
      - Required when O(state=present).
    type: list
    elements: str
  selectors:
    description:
      - The selectors that choose the pods to run on the Fargate profile.
      - A pod runs on the profile when it matches the namespace and all labels of any selector.
      - The order of the selectors does not matter.
      - Required when O(state=present).
    type: list
    elements: dict
    suboptions:
      namespace:
        description:
          - The Kubernetes namespace to select.
        type: str
      labels:
        description:
          - The Kubernetes labels a pod must have, all of them, to be selected.
        type: dict
        default: {}
  state:
    description:
      - Whether the Fargate profile should exist or not.
    choices:
      - absent
      - present
    default: present
    type: str
  wait:
    description:
      - Whether to wait until the Fargate profile is active after it is created, or gone after it is
        deleted.
      - When V(true) and the profile is being created, also waits for it to become active before
        comparing it with the task.
    type: bool
    default: false
  wait_timeout:
    description:
      - How long to wait for the Fargate profile, in seconds.
      - Also limits each wait for another profile of the cluster, see the module description.
    default: 1200
    type: int
attributes:
  check_mode:
    support: full
    description: Can run in check mode and report what would change without changing the target.
  diff_mode:
    support: none
    description: Does not return details on what has changed.
notes:
  - Requires the IAM permissions C(eks:CreateFargateProfile), C(eks:DeleteFargateProfile),
    C(eks:DescribeFargateProfile), C(eks:ListFargateProfiles), C(eks:TagResource), C(eks:UntagResource),
    and C(iam:PassRole) on O(pod_execution_role_arn).
seealso:
  - module: community.aws.eks_cluster
  - module: community.aws.eks_nodegroup
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.boto3
  - amazon.aws.tags
"""

EXAMPLES = r"""
# Note: These examples do not set authentication details, see the AWS Guide for details.

- name: Create an EKS Fargate profile and wait for it to be active
  community.aws.eks_fargate_profile:
    fargate_profile_name: "test-fargate"
    cluster_name: "test-cluster"
    pod_execution_role_arn: "arn:aws:iam::123456789012:role/eks-fargate-pod-execution-role"
    subnets:
      - "subnet-aaaa1111"
    selectors:
      - namespace: "nm-test"
        labels:
          label1: "test"
    tags:
      env: "test"
    state: present
    wait: true

- name: Replace the tags of an EKS Fargate profile
  community.aws.eks_fargate_profile:
    fargate_profile_name: "test-fargate"
    cluster_name: "test-cluster"
    pod_execution_role_arn: "arn:aws:iam::123456789012:role/eks-fargate-pod-execution-role"
    subnets:
      - "subnet-aaaa1111"
    selectors:
      - namespace: "nm-test"
        labels:
          label1: "test"
    tags:
      env: "production"
    purge_tags: true

- name: Delete an EKS Fargate profile and wait for it to be gone
  community.aws.eks_fargate_profile:
    fargate_profile_name: "test-fargate"
    cluster_name: "test-cluster"
    state: absent
    wait: true
"""

RETURN = r"""
fargate_profile:
  description:
    - The Fargate profile.
    - Empty when O(state=absent), and in check mode when the profile would have been created.
  returned: always
  type: dict
  contains:
    fargate_profile_name:
      description: The name of the Fargate profile.
      returned: when the profile exists
      type: str
      sample: "test-profile"
    fargate_profile_arn:
      description: The ARN of the Fargate profile.
      returned: when the profile exists
      type: str
      sample: "arn:aws:eks:us-east-1:123456789012:fargateprofile/test-cluster/test-profile/a1b2c3d4-5678-90ab-cdef-EXAMPLE11111"
    cluster_name:
      description: The name of the EKS cluster the Fargate profile belongs to.
      returned: when the profile exists
      type: str
      sample: "test-cluster"
    created_at:
      description: The date and time the Fargate profile was created.
      returned: when the profile exists
      type: str
      sample: "2022-01-18T20:00:00.111000+00:00"
    pod_execution_role_arn:
      description: The ARN of the IAM pod execution role of the Fargate profile.
      returned: when the profile exists
      type: str
      sample: "arn:aws:iam::123456789012:role/eks-fargate-pod-execution-role"
    subnets:
      description: The IDs of the subnets the pods are launched in.
      returned: when the profile exists
      type: list
      elements: str
      sample: ["subnet-0123456789abcdef0", "subnet-0123456789abcdef1"]
    selectors:
      description: The selectors that choose the pods to run on the Fargate profile.
      returned: when the profile exists
      type: list
      elements: dict
      contains:
        namespace:
          description: The Kubernetes namespace selected.
          returned: always
          type: str
          sample: "nm-test"
        labels:
          description: The Kubernetes labels a pod must have to be selected. The keys are returned as they are.
          returned: always
          type: dict
          sample: {"app": "web"}
    status:
      description:
        - The status of the Fargate profile.
        - One of V(CREATING), V(ACTIVE), V(DELETING), V(CREATE_FAILED) or V(DELETE_FAILED).
      returned: when the profile exists
      type: str
      sample: "ACTIVE"
    tags:
      description: The tags of the Fargate profile. The keys are returned as they are.
      returned: when the profile exists
      type: dict
      sample: {"env": "test", "CostCenter": "1234"}
    health:
      description: The health of the Fargate profile.
      returned: when the profile exists and AWS reports it
      type: dict
      contains:
        issues:
          description: The issues of the Fargate profile, empty when it is healthy.
          returned: always
          type: list
          elements: dict
          contains:
            code:
              description: The issue code.
              returned: always
              type: str
              sample: "PodExecutionRoleAlreadyInUse"
            message:
              description: A description of the issue.
              returned: always
              type: str
              sample: "The pod execution role is already in use."
            resource_ids:
              description: The AWS resources affected by the issue.
              returned: always
              type: list
              elements: str
              sample: ["arn:aws:iam::123456789012:role/eks-fargate-pod-execution-role"]
      sample: {"issues": []}
"""

import uuid
from typing import Any
from typing import Dict
from typing import List
from typing import Optional

try:
    from botocore.exceptions import BotoCoreError
    from botocore.exceptions import ClientError
    from botocore.exceptions import WaiterError
except ImportError:
    pass  # Handled by AnsibleAWSModule

from ansible.module_utils.common.dict_transformations import camel_dict_to_snake_dict
from ansible.module_utils.common.dict_transformations import snake_dict_to_camel_dict

from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError
from ansible_collections.amazon.aws.plugins.module_utils.transformation import scrub_none_parameters
from ansible_collections.amazon.aws.plugins.module_utils.waiter import custom_waiter_config

from ansible_collections.community.aws.plugins.module_utils.eks import create_fargate_profile
from ansible_collections.community.aws.plugins.module_utils.eks import delete_fargate_profile
from ansible_collections.community.aws.plugins.module_utils.eks import describe_fargate_profile
from ansible_collections.community.aws.plugins.module_utils.eks import ensure_eks_tags
from ansible_collections.community.aws.plugins.module_utils.eks import list_fargate_profiles
from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule

_FAILED_STATUSES = ("CREATE_FAILED", "DELETE_FAILED")

# botocore's own waiters fail on CREATE_FAILED and DELETE_FAILED. Their delays are kept.
_ACTIVE_WAITER = "fargate_profile_active"
_DELETED_WAITER = "fargate_profile_deleted"
_WAITER_DELAYS = {_ACTIVE_WAITER: 10, _DELETED_WAITER: 30}
_WAITER_TARGETS = {_ACTIVE_WAITER: "active", _DELETED_WAITER: "deleted"}


def _client(module) -> Any:
    try:
        return module.client("eks")
    except (BotoCoreError, ClientError) as e:
        module.fail_json_aws(e, msg="Failed to connect to AWS.")


def _describe(client, module, name: Optional[str] = None) -> Optional[Dict[str, Any]]:
    return describe_fargate_profile(
        client, module.params["cluster_name"], name or module.params["fargate_profile_name"]
    )


def _format_fargate_profile(profile: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not profile:
        return {}
    result = camel_dict_to_snake_dict(profile, ignore_list=["tags"])
    result["tags"] = profile.get("tags") or {}
    # ignore_list does not reach into lists, so the Kubernetes label keys are copied back unchanged.
    result["selectors"] = [
        dict(namespace=selector.get("namespace"), labels=selector.get("labels") or {})
        for selector in profile.get("selectors") or []
    ]
    return result


def _health_issues(profile: Optional[Dict[str, Any]]) -> str:
    issues = ((profile or {}).get("health") or {}).get("issues") or []
    return "; ".join(f"{issue.get('code')}: {issue.get('message')}" for issue in issues)


def _wait_for_fargate_profile_status(client, module, name: str, waiter_name: str, force: bool = False) -> None:
    if not force and not module.params["wait"]:
        return
    waiter = client.get_waiter(waiter_name)
    config = custom_waiter_config(timeout=module.params["wait_timeout"], default_pause=_WAITER_DELAYS[waiter_name])
    try:
        waiter.wait(clusterName=module.params["cluster_name"], fargateProfileName=name, WaiterConfig=config)
    except WaiterError as e:
        profile = (e.last_response or {}).get("fargateProfile") or {}
        msg = f"Failed waiting for Fargate profile {name} to be {_WAITER_TARGETS[waiter_name]}: {e}"
        if profile.get("status"):
            msg += f" Status: {profile['status']}."
        issues = _health_issues(profile)
        if issues:
            msg += f" Health issues: {issues}."
        module.fail_json(msg=msg)


def _wait_for_other_profiles(client, module) -> None:
    """EKS creates or deletes only one Fargate profile of a cluster at a time (documented for DELETING,
    observed for CREATING), so this always waits, whatever O(wait) is."""
    for name in list_fargate_profiles(client, module.params["cluster_name"]):
        status = (_describe(client, module, name) or {}).get("status")
        if status == "CREATING":
            _wait_for_fargate_profile_status(client, module, name, _ACTIVE_WAITER, force=True)
        elif status == "DELETING":
            _wait_for_fargate_profile_status(client, module, name, _DELETED_WAITER, force=True)


def _fargate_profile_status_check(client, module, profile: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Runs right after the initial describe and returns the profile to act on. For O(state=absent),
    _ensure_absent handles DELETING, _wait_for_other_profiles handles CREATING, and a failed profile is
    deleted again."""
    if not profile or module.params["state"] == "absent":
        return profile

    name = module.params["fargate_profile_name"]
    status = profile["status"]
    if status == "DELETING":
        module.fail_json(
            msg=f"Fargate profile {name} is being deleted. Wait for the deletion to finish and run the task again."
        )
    if status in _FAILED_STATUSES:
        issues = _health_issues(profile)
        module.fail_json(
            msg=(
                f"Fargate profile {name} is in status {status}"
                + (f" ({issues})" if issues else "")
                + ". Delete it and create it again."
            )
        )
    if status == "CREATING" and module.params["wait"]:
        _wait_for_fargate_profile_status(client, module, name, _ACTIVE_WAITER)
        return _describe(client, module)
    return profile


def _normalize_selectors(selectors: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    normalized = [
        dict(namespace=selector.get("namespace"), labels=dict(selector.get("labels") or {}))
        for selector in selectors or []
    ]
    return sorted(normalized, key=lambda selector: (selector["namespace"] or "", sorted(selector["labels"].items())))


def _immutable_properties_to_update(params: Dict[str, Any], profile: Dict[str, Any]) -> List[str]:
    properties_to_update = []
    if params["pod_execution_role_arn"] != profile.get("podExecutionRoleArn"):
        properties_to_update.append("pod_execution_role_arn")
    if set(params["subnets"] or []) != set(profile.get("subnets") or []):
        properties_to_update.append("subnets")
    if _normalize_selectors(params["selectors"]) != _normalize_selectors(profile.get("selectors")):
        properties_to_update.append("selectors")
    return properties_to_update


def _create_params(params: Dict[str, Any]) -> Dict[str, Any]:
    create = snake_dict_to_camel_dict(
        scrub_none_parameters(dict(pod_execution_role_arn=params["pod_execution_role_arn"], subnets=params["subnets"])),
        capitalize_first=False,
    )
    # Selectors and tags are left out of the conversion, so Kubernetes label keys and tag keys are kept.
    create["selectors"] = [scrub_none_parameters(selector) for selector in params["selectors"]]
    if params["tags"]:
        create["tags"] = params["tags"]
    create["clientRequestToken"] = str(uuid.uuid4())
    return create


def _create(client, module) -> Dict[str, Any]:
    params = module.params
    name = params["fargate_profile_name"]
    if module.check_mode:
        return dict(changed=True, msg="Check mode: would have created Fargate profile.", fargate_profile={})

    _wait_for_other_profiles(client, module)
    create_fargate_profile(client, params["cluster_name"], name, **_create_params(params))
    _wait_for_fargate_profile_status(client, module, name, _ACTIVE_WAITER)
    return dict(
        changed=True, msg="Fargate profile created.", fargate_profile=_format_fargate_profile(_describe(client, module))
    )


def _update(client, module, profile: Dict[str, Any]) -> Dict[str, Any]:
    params = module.params
    name = params["fargate_profile_name"]
    properties_to_update = _immutable_properties_to_update(params, profile)
    if properties_to_update:
        module.fail_json(
            msg=(
                f"Cannot update {', '.join(properties_to_update)} of Fargate profile {name}. A Fargate profile "
                "cannot be changed after it is created, delete it and create it again instead."
            )
        )

    tags_changed = ensure_eks_tags(
        client,
        profile["fargateProfileArn"],
        profile.get("tags"),
        params["tags"],
        purge_tags=params["purge_tags"],
        check_mode=module.check_mode,
    )
    if not tags_changed:
        return dict(
            changed=False, msg="Fargate profile is up to date.", fargate_profile=_format_fargate_profile(profile)
        )
    if module.check_mode:
        return dict(
            changed=True,
            msg="Check mode: would have updated the tags of Fargate profile.",
            fargate_profile=_format_fargate_profile(profile),
        )
    return dict(
        changed=True,
        msg="Fargate profile tags updated.",
        fargate_profile=_format_fargate_profile(_describe(client, module)),
    )


def _ensure_present(client, module, profile: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if profile is None:
        return _create(client, module)
    return _update(client, module, profile)


def _ensure_absent(client, module, profile: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    params = module.params
    name = params["fargate_profile_name"]
    if profile is None:
        return dict(changed=False, msg="Fargate profile does not exist.", fargate_profile={})
    if profile["status"] == "DELETING":
        _wait_for_fargate_profile_status(client, module, name, _DELETED_WAITER)
        return dict(changed=False, msg="Fargate profile is already being deleted.", fargate_profile={})
    if module.check_mode:
        return dict(changed=True, msg="Check mode: would have deleted Fargate profile.", fargate_profile={})

    _wait_for_other_profiles(client, module)
    if not delete_fargate_profile(client, params["cluster_name"], name):
        return dict(changed=False, msg="Fargate profile does not exist.", fargate_profile={})
    _wait_for_fargate_profile_status(client, module, name, _DELETED_WAITER)
    return dict(changed=True, msg="Fargate profile deleted.", fargate_profile={})


def main() -> None:
    argument_spec = dict(
        fargate_profile_name=dict(type="str", required=True, aliases=["name"]),
        cluster_name=dict(type="str", required=True),
        pod_execution_role_arn=dict(type="str", aliases=["role_arn"]),
        subnets=dict(type="list", elements="str"),
        selectors=dict(
            type="list",
            elements="dict",
            options=dict(
                namespace=dict(type="str"),
                labels=dict(type="dict", default=dict()),
            ),
        ),
        tags=dict(type="dict", aliases=["resource_tags"]),
        purge_tags=dict(type="bool", default=True),
        state=dict(type="str", choices=["absent", "present"], default="present"),
        wait=dict(type="bool", default=False),
        wait_timeout=dict(type="int", default=1200),
    )

    module = AnsibleAWSModule(
        argument_spec=argument_spec,
        required_if=[["state", "present", ["pod_execution_role_arn", "subnets", "selectors"]]],
        supports_check_mode=True,
    )

    try:
        client = _client(module)
        profile = _fargate_profile_status_check(client, module, _describe(client, module))
        if module.params["state"] == "absent":
            result = _ensure_absent(client, module, profile)
        else:
            result = _ensure_present(client, module, profile)
    except AnsibleAWSError as e:
        module.fail_json_aws_error(e)

    module.exit_json(**result)


if __name__ == "__main__":
    main()
