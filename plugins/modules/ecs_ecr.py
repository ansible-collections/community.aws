#!/usr/bin/python

# Copyright: Ansible Project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: ecs_ecr
version_added: 1.0.0
short_description: Manage Elastic Container Registry repositories
description:
  - Create, update and delete Amazon Elastic Container Registry (ECR) repositories.
  - Manage the repository policy, lifecycle policy, image tag mutability and image scanning configuration of a repository.
options:
  name:
    description:
      - The name of the repository.
    required: true
    type: str
  registry_id:
    description:
      - AWS account ID associated with the registry.
      - If not specified, the default registry is assumed.
      - A repository can only be created in the registry of the account used to run the module.
    required: false
    type: str
  policy:
    description:
      - The repository policy, as a JSON string or a dictionary.
      - Mutually exclusive with O(purge_policy).
    required: false
    type: json
  force_absent:
    description:
      - If O(force_absent=true), the repository is deleted even if it contains images.
    required: false
    default: false
    type: bool
    version_added: 4.1.0
  force_set_policy:
    description:
      - If O(force_set_policy=true), the policy is set even if it would prevent you from setting another policy in the future.
    required: false
    default: false
    type: bool
  purge_policy:
    description:
      - If V(true), remove the repository policy.
      - Mutually exclusive with O(policy).
      - Defaults to V(false).
    required: false
    type: bool
  image_tag_mutability:
    description:
      - Whether an existing image tag can be overwritten (V(mutable)) or not (V(immutable)).
      - When omitted, the repository is set to V(mutable).
    required: false
    choices: [mutable, immutable]
    default: 'mutable'
    type: str
  lifecycle_policy:
    description:
      - The lifecycle policy, as a JSON string or a dictionary.
      - Mutually exclusive with O(purge_lifecycle_policy).
    required: false
    type: json
  purge_lifecycle_policy:
    description:
      - If V(true), remove the lifecycle policy.
      - Mutually exclusive with O(lifecycle_policy).
      - Defaults to V(false).
    required: false
    type: bool
  state:
    description:
      - Create or delete the repository.
    required: false
    choices: [present, absent]
    default: 'present'
    type: str
  scan_on_push:
    description:
      - If V(true), images are scanned for known vulnerabilities after being pushed to the repository.
      - When omitted, scanning on push is disabled.
      - AWS has deprecated repository-level scanning configuration in favour of registry-level scanning configuration.
    required: false
    default: false
    type: bool
    version_added: 1.3.0
  encryption_configuration:
    description:
      - The encryption configuration for the repository.
      - The encryption configuration of an existing repository cannot be changed.
    required: false
    suboptions:
      encryption_type:
        description:
          - The encryption type to use.
        choices: [AES256, KMS]
        default: 'AES256'
        type: str
      kms_key:
        description:
          - The KMS key to use for encryption.
          - Required when O(encryption_configuration.encryption_type=KMS).
          - The alias (V(alias/my-key)), key ID, or full ARN of the KMS key can be specified.
        type: str
    type: dict
    version_added: 5.2.0
notes:
  - This module requires the C(ecr:DescribeRepositories), C(ecr:CreateRepository), C(ecr:DeleteRepository),
    C(ecr:GetRepositoryPolicy), C(ecr:SetRepositoryPolicy), C(ecr:DeleteRepositoryPolicy),
    C(ecr:GetLifecyclePolicy), C(ecr:PutLifecyclePolicy), C(ecr:DeleteLifecyclePolicy),
    C(ecr:PutImageTagMutability) and C(ecr:PutImageScanningConfiguration) IAM permissions.
  - Using O(encryption_configuration.kms_key) also requires C(kms:DescribeKey), C(kms:CreateGrant) and C(kms:RetireGrant).
  - Using O(tags) also requires C(ecr:ListTagsForResource), C(ecr:TagResource) and C(ecr:UntagResource).
    C(ecr:TagResource) is needed as well when creating a repository with O(tags).
  - A repository can have at most 50 tags. Tag keys are 1 to 128 characters and values 0 to 256 characters.
  - Support for O(tags) and O(purge_tags) was added in release 12.1.0.
author:
  - David M. Lee (@leedm777)
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.tags
  - amazon.aws.boto3
"""

EXAMPLES = r"""
# If the repository does not exist, it is created. If it does exist, would not
# affect any policies already on it.
- name: Create a repository
  community.aws.ecs_ecr:
    name: "super/cool"

- name: Delete a repository
  community.aws.ecs_ecr:
    name: "old/busted"
    state: absent

- name: Manage a repository in another account's registry
  community.aws.ecs_ecr:
    registry_id: "123456789012"
    name: "cross/account"

- name: Set the repository policy as a dictionary
  community.aws.ecs_ecr:
    name: "needs-policy-object"
    policy:
      Version: "2008-10-17"
      Statement:
        - Sid: "read-only"
          Effect: "Allow"
          Principal:
            AWS: "{{ read_only_arn }}"
          Action:
            - "ecr:GetDownloadUrlForLayer"
            - "ecr:BatchGetImage"
            - "ecr:BatchCheckLayerAvailability"

- name: Set the repository policy as a string
  community.aws.ecs_ecr:
    name: "needs-policy-string"
    policy: "{{ lookup('template', 'policy.json.j2') }}"

- name: Delete the repository policy
  community.aws.ecs_ecr:
    name: "needs-no-policy"
    purge_policy: true

- name: Create an immutable repository
  community.aws.ecs_ecr:
    name: "super/cool"
    image_tag_mutability: immutable

- name: Set the lifecycle policy and enable scan on push
  community.aws.ecs_ecr:
    name: "needs-lifecycle-policy"
    scan_on_push: true
    lifecycle_policy:
      rules:
        - rulePriority: 1
          description: "new policy"
          selection:
            tagStatus: "untagged"
            countType: "sinceImagePushed"
            countUnit: "days"
            countNumber: 365
          action:
            type: "expire"

- name: Delete the lifecycle policy
  community.aws.ecs_ecr:
    name: "needs-no-lifecycle-policy"
    purge_lifecycle_policy: true

- name: Create a repository encrypted with a customer managed KMS key
  community.aws.ecs_ecr:
    name: "uses-custom-kms-key"
    encryption_configuration:
      encryption_type: KMS
      kms_key: "alias/custom-kms-key"

- name: Create a tagged repository
  community.aws.ecs_ecr:
    name: "tagged-repo"
    tags:
      Environment: "production"
      Team: "platform"

- name: Add a tag without removing the existing ones
  community.aws.ecs_ecr:
    name: "tagged-repo"
    tags:
      CostCenter: "1234"
    purge_tags: false
"""

RETURN = r"""
state:
  description: The requested state of the repository, V(present) or V(absent).
  returned: always
  type: str
  sample: "present"
created:
  description: Whether the repository was created.
  returned: always
  type: bool
  sample: false
name:
  description: The name of the repository.
  returned: when O(state=absent)
  type: str
  sample: "ecr-test-1484664090"
msg:
  description: A summary of the changes made, or that would have been made in check mode.
  returned: always
  type: str
  sample: "Created repository ecr-test-1484664090, set the repository policy."
skipped:
  description:
    - Set to V(true) in check mode when changes would have been made.
    - Kept for backwards compatibility.
  returned: in check mode, when changes would have been made
  type: bool
  sample: true
policy:
  description:
    - The repository policy that was set, or the existing policy when O(policy) was not given.
    - V(null) when O(purge_policy=true).
  returned: when O(state=present) and the repository has a policy, O(policy) is set, or O(purge_policy=true)
  type: dict
  sample:
    Version: "2008-10-17"
    Statement:
      - Sid: "read-only"
        Effect: "Allow"
        Principal: "*"
        Action:
          - "ecr:BatchGetImage"
  version_added: 4.0.0
lifecycle_policy:
  description:
    - The lifecycle policy that was set.
    - V(null) when O(purge_lifecycle_policy=true).
  returned: when O(state=present) and O(lifecycle_policy) is set or O(purge_lifecycle_policy=true)
  type: dict
  sample:
    rules:
      - rulePriority: 1
        description: "new policy"
        selection:
          tagStatus: "untagged"
          countType: "sinceImagePushed"
          countUnit: "days"
          countNumber: 365
        action:
          type: "expire"
repository:
  description:
    - The created, updated or existing repository.
    - In check mode, when the repository would have been created, only the requested settings are returned.
    - An empty dictionary when O(state=absent).
  returned: always
  type: dict
  contains:
    createdAt:
      description: The date and time the repository was created.
      returned: when the repository exists
      type: str
      sample: "2017-01-17T08:41:32-06:00"
    encryptionConfiguration:
      description: The encryption configuration of the repository.
      returned: when O(state=present)
      type: dict
      contains:
        encryptionType:
          description: The encryption type, V(AES256), V(KMS) or V(KMS_DSSE).
          returned: always
          type: str
          sample: "AES256"
        kmsKey:
          description: The ARN of the KMS key used for encryption.
          returned: when RV(repository.encryptionConfiguration.encryptionType) is V(KMS) or V(KMS_DSSE)
          type: str
          sample: "arn:aws:kms:us-east-1:123456789012:key/1234abcd-12ab-34cd-56ef-1234567890ab"
    imageScanningConfiguration:
      description: The image scanning configuration of the repository.
      returned: when O(state=present)
      type: dict
      contains:
        scanOnPush:
          description: Whether images are scanned after being pushed to the repository.
          returned: always
          type: bool
          sample: false
    imageTagMutability:
      description: The tag mutability setting of the repository.
      returned: when O(state=present)
      type: str
      sample: "MUTABLE"
    imageTagMutabilityExclusionFilters:
      description: Filters for tags excluded from the image tag mutability setting.
      returned: when set on the repository
      type: list
      elements: dict
      contains:
        filter:
          description: The tag filter pattern.
          returned: always
          type: str
          sample: "latest*"
        filterType:
          description: The type of the filter.
          returned: always
          type: str
          sample: "WILDCARD"
    registryId:
      description: The AWS account ID of the registry that contains the repository.
      returned: when the repository exists
      type: str
      sample: "123456789012"
    repositoryArn:
      description: The ARN of the repository.
      returned: when the repository exists
      type: str
      sample: "arn:aws:ecr:us-east-1:123456789012:repository/ecr-test-1484664090"
    repositoryName:
      description: The name of the repository.
      returned: when O(state=present)
      type: str
      sample: "ecr-test-1484664090"
    repositoryUri:
      description: The URI of the repository, used for C(docker push) and C(docker pull).
      returned: when the repository exists
      type: str
      sample: "123456789012.dkr.ecr.us-east-1.amazonaws.com/ecr-test-1484664090"
    tags:
      description:
        - The tags of the repository.
        - In check mode, the tags the repository would have.
      returned: when O(state=present) and O(tags) is specified
      type: dict
      sample:
        Environment: "production"
        Team: "platform"
      version_added: 12.1.0
"""

import json
from typing import Any
from typing import Dict
from typing import List
from typing import Optional
from typing import Tuple

try:
    import botocore
except ImportError:
    pass  # Handled by AnsibleAWSModule

from ansible.module_utils.common.dict_transformations import snake_dict_to_camel_dict

from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError
from ansible_collections.amazon.aws.plugins.module_utils.iam import get_aws_account_id
from ansible_collections.amazon.aws.plugins.module_utils.policy import compare_policies
from ansible_collections.amazon.aws.plugins.module_utils.tagging import ansible_dict_to_boto3_tag_list
from ansible_collections.amazon.aws.plugins.module_utils.tagging import compare_aws_tags
from ansible_collections.amazon.aws.plugins.module_utils.transformation import scrub_none_parameters

from ansible_collections.community.aws.plugins.module_utils.ecr import create_repository
from ansible_collections.community.aws.plugins.module_utils.ecr import delete_lifecycle_policy
from ansible_collections.community.aws.plugins.module_utils.ecr import delete_repository
from ansible_collections.community.aws.plugins.module_utils.ecr import delete_repository_policy
from ansible_collections.community.aws.plugins.module_utils.ecr import get_kms_key_arn
from ansible_collections.community.aws.plugins.module_utils.ecr import get_lifecycle_policy
from ansible_collections.community.aws.plugins.module_utils.ecr import get_repository
from ansible_collections.community.aws.plugins.module_utils.ecr import get_repository_policy
from ansible_collections.community.aws.plugins.module_utils.ecr import list_repository_tags
from ansible_collections.community.aws.plugins.module_utils.ecr import tag_repository
from ansible_collections.community.aws.plugins.module_utils.ecr import untag_repository
from ansible_collections.community.aws.plugins.module_utils.ecr import update_image_scanning_configuration
from ansible_collections.community.aws.plugins.module_utils.ecr import update_image_tag_mutability
from ansible_collections.community.aws.plugins.module_utils.ecr import update_lifecycle_policy
from ansible_collections.community.aws.plugins.module_utils.ecr import update_repository_policy
from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule


def _parse_json_option(module, option: str) -> Optional[Any]:
    text = module.params.get(option)
    if text is None:
        return None
    try:
        return json.loads(text)
    except ValueError:
        module.fail_json(msg=f"Could not parse {option}", changed=False, repository={}, **{option: text})


def _sort_lists_of_strings(policy: Dict[str, Any]) -> Dict[str, Any]:
    for statement in policy.get("Statement", []):
        for key, value in statement.items():
            if isinstance(value, list) and all(isinstance(item, str) for item in value):
                statement[key] = sorted(value)
    return policy


def _summarise(module, changes: List[str]) -> str:
    name = module.params["name"]
    if not changes:
        return f"No changes needed for repository {name}."
    text = ", ".join(changes)
    if module.check_mode:
        return f"Check mode: would have {text}."
    return f"{text[0].upper()}{text[1:]}."


def _desired_encryption(module) -> Optional[Dict[str, str]]:
    config = module.params.get("encryption_configuration")
    if config is None:
        return None
    return snake_dict_to_camel_dict(scrub_none_parameters(config))


def _kms_key_matches(module, current_key: Optional[str], desired_key: str) -> bool:
    if current_key == desired_key:
        return True
    if not current_key:
        return False
    is_alias = desired_key.startswith("alias/") or ":alias/" in desired_key
    if not is_alias:
        # A key ID matches the end of the key ARN; a different key ARN never matches.
        return not desired_key.startswith("arn:") and current_key.endswith(f":key/{desired_key}")
    return get_kms_key_arn(module.client("kms"), desired_key) == current_key


def _encryption_differs(module, current: Optional[Dict[str, str]], desired: Dict[str, str]) -> bool:
    current = current or {}
    if current.get("encryptionType") != desired["encryptionType"]:
        return True
    desired_key = desired.get("kmsKey")
    if desired_key is None:
        return False
    return not _kms_key_matches(module, current.get("kmsKey"), desired_key)


def _create_repository(client, module, encryption: Optional[Dict[str, str]]) -> Dict[str, Any]:
    name = module.params["name"]
    registry_id = module.params["registry_id"]
    if registry_id:
        account_id = get_aws_account_id(module)
        if registry_id != account_id:
            module.fail_json(
                msg=f"Cannot create repository in registry {registry_id}. Would be created in {account_id} instead.",
                changed=False,
                state="present",
                created=False,
                repository={},
            )

    params = dict(
        repositoryName=name,
        imageTagMutability=module.params["image_tag_mutability"].upper(),
        imageScanningConfiguration={"scanOnPush": module.params["scan_on_push"]},
        encryptionConfiguration=encryption or {"encryptionType": "AES256"},
    )
    if module.params["tags"]:
        params["tags"] = ansible_dict_to_boto3_tag_list(module.params["tags"])
    if module.check_mode:
        return params
    if registry_id:
        params["registryId"] = registry_id
    return create_repository(client, **params)


def _ensure_image_tag_mutability(client, module, repo: Dict[str, Any]) -> Optional[str]:
    desired = module.params["image_tag_mutability"].upper()
    if repo.get("imageTagMutability") == desired:
        return None
    if not module.check_mode:
        update_image_tag_mutability(client, module.params["name"], desired, module.params["registry_id"])
    repo["imageTagMutability"] = desired
    return f"updated the image tag mutability to {desired}"


def _ensure_image_scanning(client, module, repo: Dict[str, Any]) -> Optional[str]:
    desired = module.params["scan_on_push"]
    if repo.get("imageScanningConfiguration", {}).get("scanOnPush") == desired:
        return None
    if not module.check_mode:
        update_image_scanning_configuration(client, module.params["name"], desired, module.params["registry_id"])
    repo["imageScanningConfiguration"] = {"scanOnPush": desired}
    return f"updated scan on push to {desired}"


def _ensure_tags(client, module, repo: Dict[str, Any], created: bool) -> Tuple[Optional[str], Optional[Dict[str, str]]]:
    """Returns the change description and the resulting tags; tags are None when O(tags) is unset."""
    desired = module.params["tags"]
    if desired is None:
        return None, None
    if created:
        return None, desired

    current = list_repository_tags(client, repo["repositoryArn"]) or {}
    tags_to_add, tags_to_remove = compare_aws_tags(current, desired, module.params["purge_tags"])
    if not tags_to_add and not tags_to_remove:
        return None, current
    if not module.check_mode:
        if tags_to_remove:
            untag_repository(client, repo["repositoryArn"], tags_to_remove)
        if tags_to_add:
            tag_repository(client, repo["repositoryArn"], tags_to_add)
    tags = {key: value for key, value in current.items() if key not in tags_to_remove}
    tags.update(tags_to_add)
    return "updated the tags", tags


def _ensure_lifecycle_policy(
    client, module, result: Dict[str, Any], desired: Optional[Dict[str, Any]], created: bool
) -> Optional[str]:
    name = module.params["name"]
    registry_id = module.params["registry_id"]

    if module.params["purge_lifecycle_policy"]:
        result["lifecycle_policy"] = None
        if created or get_lifecycle_policy(client, name, registry_id) is None:
            return None
        if not module.check_mode:
            delete_lifecycle_policy(client, name, registry_id)
        return "deleted the lifecycle policy"

    if desired is None:
        return None
    result["lifecycle_policy"] = desired
    current_text = None if created else get_lifecycle_policy(client, name, registry_id)
    current = json.loads(current_text) if current_text else None
    if not compare_policies(current, desired):
        return None
    if not module.check_mode:
        update_lifecycle_policy(client, name, module.params["lifecycle_policy"], registry_id)
    return "set the lifecycle policy"


def _ensure_repository_policy(
    client, module, result: Dict[str, Any], desired: Optional[Dict[str, Any]], created: bool
) -> Optional[str]:
    name = module.params["name"]
    registry_id = module.params["registry_id"]

    if module.params["purge_policy"]:
        result["policy"] = None
        if created or get_repository_policy(client, name, registry_id) is None:
            return None
        if not module.check_mode:
            delete_repository_policy(client, name, registry_id)
        return "deleted the repository policy"

    current_text = None if created else get_repository_policy(client, name, registry_id)
    current = json.loads(current_text) if current_text else None

    if desired is None:
        if current:
            result["policy"] = current
        return None

    desired = _sort_lists_of_strings(desired)
    result["policy"] = desired
    if current:
        current = _sort_lists_of_strings(current)
    if not compare_policies(current, desired):
        return None
    if not module.check_mode:
        update_repository_policy(client, name, module.params["policy"], module.params["force_set_policy"], registry_id)
    return "set the repository policy"


def ensure_present(
    client,
    module,
    repo: Optional[Dict[str, Any]],
    policy: Optional[Dict[str, Any]],
    lifecycle_policy: Optional[Dict[str, Any]],
) -> None:
    name = module.params["name"]
    encryption = _desired_encryption(module)
    result = dict(state="present", created=False)
    changes = []

    if repo is None:
        repo = _create_repository(client, module, encryption)
        result["created"] = True
        changes.append(f"created repository {name}")
    else:
        if encryption is not None and _encryption_differs(module, repo.get("encryptionConfiguration"), encryption):
            module.fail_json(msg="Cannot modify repository encryption type", changed=False, repository=repo, **result)
        changes.append(_ensure_image_tag_mutability(client, module, repo))
        changes.append(_ensure_image_scanning(client, module, repo))

    tags_change, tags = _ensure_tags(client, module, repo, result["created"])
    changes.append(tags_change)
    changes.append(_ensure_lifecycle_policy(client, module, result, lifecycle_policy, result["created"]))
    changes.append(_ensure_repository_policy(client, module, result, policy, result["created"]))
    changes = [change for change in changes if change]

    if changes and not module.check_mode:
        repo = get_repository(client, name, module.params["registry_id"]) or repo
    if changes and module.check_mode:
        result["skipped"] = True
    if tags is not None:
        repo["tags"] = tags

    module.exit_json(changed=bool(changes), msg=_summarise(module, changes), repository=repo, **result)


def ensure_absent(client, module, repo: Optional[Dict[str, Any]]) -> None:
    name = module.params["name"]
    result = dict(state="absent", created=False, name=name, repository={})

    if repo is None:
        module.exit_json(changed=False, msg=f"Repository {name} does not exist.", **result)
    if module.check_mode:
        module.exit_json(changed=True, skipped=True, msg=f"Check mode: would have deleted repository {name}.", **result)

    delete_repository(client, name, module.params["force_absent"], module.params["registry_id"])
    module.exit_json(changed=True, msg=f"Deleted repository {name}.", **result)


def main() -> None:
    argument_spec = dict(
        name=dict(required=True),
        registry_id=dict(required=False),
        state=dict(required=False, choices=["present", "absent"], default="present"),
        force_absent=dict(required=False, type="bool", default=False),
        force_set_policy=dict(required=False, type="bool", default=False),
        policy=dict(required=False, type="json"),
        image_tag_mutability=dict(required=False, choices=["mutable", "immutable"], default="mutable"),
        purge_policy=dict(required=False, type="bool"),
        lifecycle_policy=dict(required=False, type="json"),
        purge_lifecycle_policy=dict(required=False, type="bool"),
        scan_on_push=dict(required=False, type="bool", default=False),
        encryption_configuration=dict(
            required=False,
            type="dict",
            options=dict(
                encryption_type=dict(required=False, type="str", default="AES256", choices=["AES256", "KMS"]),
                kms_key=dict(required=False, type="str", no_log=False),
            ),
            required_if=[
                ["encryption_type", "KMS", ["kms_key"]],
            ],
        ),
        tags=dict(required=False, type="dict", aliases=["resource_tags"]),
        purge_tags=dict(required=False, type="bool", default=True),
    )
    mutually_exclusive = [
        ["policy", "purge_policy"],
        ["lifecycle_policy", "purge_lifecycle_policy"],
    ]

    module = AnsibleAWSModule(
        argument_spec=argument_spec,
        supports_check_mode=True,
        mutually_exclusive=mutually_exclusive,
    )

    policy = _parse_json_option(module, "policy")
    lifecycle_policy = _parse_json_option(module, "lifecycle_policy")

    try:
        client = module.client("ecr")
        repo = get_repository(client, module.params["name"], module.params["registry_id"])
        if module.params["state"] == "present":
            ensure_present(client, module, repo, policy, lifecycle_policy)
        else:
            ensure_absent(client, module, repo)
    except (botocore.exceptions.ClientError, botocore.exceptions.BotoCoreError) as e:
        module.fail_json_aws(e, msg="Failed to connect to AWS.")
    except AnsibleAWSError as e:
        module.fail_json_aws_error(e)


if __name__ == "__main__":
    main()
