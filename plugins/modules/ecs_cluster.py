#!/usr/bin/python

# Copyright: Ansible Project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: ecs_cluster
version_added: 1.0.0
short_description: Create or terminate ECS clusters
notes:
  - When deleting a cluster, the information returned is the state of the cluster prior to deletion.
  - This module requires the C(ecs:DescribeClusters), C(ecs:CreateCluster), C(ecs:DeleteCluster) and
    C(ecs:PutClusterCapacityProviders) IAM permissions.
  - Using O(tags) also requires C(ecs:TagResource) and C(ecs:UntagResource).
    C(ecs:TagResource) is needed as well when creating a cluster with O(tags).
  - A cluster that is being provisioned or deprovisioned, or that is in the C(FAILED) state, cannot be updated.
  - Support for O(tags) and O(purge_tags) was added in release 13.0.0.
description:
  - Creates or terminates Amazon ECS clusters.
  - Can also wait for a cluster to have container instances registered to it, see O(state=has_instances).
author:
  - Mark Chance (@Java1Guy)
options:
  state:
    description:
      - The desired state of the cluster.
      - V(present) creates the cluster, or updates its capacity providers and tags.
      - V(absent) deletes the cluster.
      - V(has_instances) waits for the cluster to have at least one container instance registered to it, using
        O(delay) and O(repeat). It never changes the cluster.
    required: true
    choices: ["present", "absent", "has_instances"]
    type: str
  name:
    description:
      - The name of the cluster.
    required: true
    type: str
  delay:
    description:
      - The number of seconds to wait between two checks, when O(state=has_instances).
    required: false
    type: int
    default: 10
  repeat:
    description:
      - The number of times to check again, when O(state=has_instances), before failing.
    required: false
    type: int
    default: 10
  capacity_providers:
    version_added: 5.2.0
    description:
      - The capacity providers to associate with the cluster, for example V(FARGATE) or V(FARGATE_SPOT).
      - Ignored on an existing cluster when O(purge_capacity_providers=false).
    required: false
    type: list
    elements: str
  capacity_provider_strategy:
    version_added: 5.2.0
    description:
      - The default capacity provider strategy of the cluster.
      - Ignored on an existing cluster when O(purge_capacity_providers=false).
    required: false
    type: list
    elements: dict
    suboptions:
      capacity_provider:
        description:
          - The name of the capacity provider.
        type: str
      weight:
        description:
          - The relative percentage of the total number of launched tasks that should use the specified provider.
          - When not set, the weight is V(0).
        type: int
      base:
        description:
          - The minimum number of tasks that should use the specified provider.
        type: int
        default: 0
  purge_capacity_providers:
    version_added: 5.2.0
    description:
      - Whether the capacity providers and the default strategy of an existing cluster are overwritten by
        O(capacity_providers) and O(capacity_provider_strategy).
      - When V(true), options that are not set remove the existing capacity providers and strategy.
      - When V(false), the capacity providers and the strategy of an existing cluster are left unchanged.
        This is not applied when the cluster is created.
    required: false
    type: bool
    default: true
attributes:
  check_mode:
    description: Can run in check mode and report what would change without changing the target.
    support: full
  diff_mode:
    description: Will not show differences when run in diff mode.
    support: none
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.tags
  - amazon.aws.boto3
"""

EXAMPLES = r"""
# Note: These examples do not set authentication details, see the AWS Guide for details.

- name: Create a cluster
  community.aws.ecs_cluster:
    name: "default"
    state: present

- name: Create a cluster with capacity providers and a default strategy
  community.aws.ecs_cluster:
    name: "default"
    state: present
    capacity_providers:
      - "FARGATE"
      - "FARGATE_SPOT"
    capacity_provider_strategy:
      - capacity_provider: "FARGATE"
        base: 1
        weight: 1
      - capacity_provider: "FARGATE_SPOT"
        weight: 100
    purge_capacity_providers: true

- name: Create a tagged cluster
  community.aws.ecs_cluster:
    name: "default"
    state: present
    tags:
      Environment: "production"
      Team: "platform"
    purge_capacity_providers: false

- name: Add a tag without removing the existing ones
  community.aws.ecs_cluster:
    name: "default"
    state: present
    tags:
      CostCenter: "1234"
    purge_tags: false
    purge_capacity_providers: false

- name: Delete a cluster
  community.aws.ecs_cluster:
    name: "default"
    state: absent

- name: Wait for container instances to register
  community.aws.ecs_cluster:
    name: "{{ new_cluster }}"
    state: has_instances
    delay: 10
    repeat: 10
  register: task_output
"""

RETURN = r"""
cluster:
  description:
    - The cluster.
    - When O(state=absent), the cluster as it was before the deletion.
    - In check mode, only the values that were requested.
  returned: always
  type: dict
  contains:
    clusterArn:
      description: The ARN of the cluster.
      returned: when the cluster exists
      type: str
      sample: "arn:aws:ecs:us-west-2:123456789012:cluster/test-cluster"
    clusterName:
      description: The name of the cluster.
      returned: when the cluster exists or is created in check mode
      type: str
      sample: "test-cluster"
    status:
      description: The status of the cluster, such as V(ACTIVE) or V(INACTIVE).
      returned: when the cluster exists
      type: str
      sample: "ACTIVE"
    registeredContainerInstancesCount:
      description: The number of container instances registered to the cluster.
      returned: when the cluster exists
      type: int
      sample: 0
    runningTasksCount:
      description: The number of tasks running in the cluster.
      returned: when the cluster exists
      type: int
      sample: 0
    pendingTasksCount:
      description: The number of tasks waiting to run in the cluster.
      returned: when the cluster exists
      type: int
      sample: 0
    activeServicesCount:
      description: The number of services that are active in the cluster.
      returned: when the cluster exists
      type: int
      sample: 0
    statistics:
      description: Additional information about the cluster, as a list of C(name) and C(value) pairs.
      returned: when the cluster exists
      type: list
      elements: dict
      sample: []
    tags:
      description: The tags of the cluster.
      returned: when the cluster exists or is created in check mode
      type: dict
      sample:
        Environment: "production"
      version_added: 13.0.0
    settings:
      description: The settings of the cluster, as a list of C(name) and C(value) pairs.
      returned: when the cluster exists
      type: list
      elements: dict
      sample:
        - name: "containerInsights"
          value: "disabled"
    capacityProviders:
      version_added: 5.2.0
      description: The capacity providers associated with the cluster.
      returned: when the cluster exists or is created in check mode
      type: list
      elements: str
      sample: ["FARGATE", "FARGATE_SPOT"]
    defaultCapacityProviderStrategy:
      version_added: 5.2.0
      description: The default capacity provider strategy of the cluster.
      returned: when the cluster exists or is created in check mode
      type: list
      elements: dict
      contains:
        capacityProvider:
          description: The name of the capacity provider.
          type: str
          sample: "FARGATE"
        weight:
          description: The relative percentage of the tasks that should use the capacity provider.
          type: int
          sample: 1
        base:
          description: The minimum number of tasks that should use the capacity provider.
          type: int
          sample: 0
    configuration:
      description: The execute command and managed storage configuration of the cluster.
      returned: when the cluster exists and has a configuration
      type: dict
      sample: {}
    attachments:
      description: The resources attached to the cluster, such as capacity providers.
      returned: when the cluster has attachments
      type: list
      elements: dict
      sample: []
    attachmentsStatus:
      description: The status of the attachments, such as V(UPDATE_IN_PROGRESS) or V(UPDATE_COMPLETE).
      returned: when the cluster has attachments
      type: str
      sample: "UPDATE_COMPLETE"
    serviceConnectDefaults:
      description: The default Service Connect namespace of the cluster.
      returned: when the cluster has Service Connect defaults
      type: dict
      sample:
        namespace: "arn:aws:servicediscovery:us-west-2:123456789012:namespace/ns-0123456789abcdef"
msg:
  description: A description of what was done or, in check mode, of what would have been done.
  returned: always
  type: str
  sample: "Created cluster test-cluster."
"""

import time
from typing import Any
from typing import Dict
from typing import List
from typing import Optional
from typing import Tuple

try:
    import botocore
except ImportError:
    pass  # Handled by AnsibleAWSModule

from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError
from ansible_collections.amazon.aws.plugins.module_utils.tagging import ansible_dict_to_boto3_tag_list
from ansible_collections.amazon.aws.plugins.module_utils.tagging import compare_aws_tags

from ansible_collections.community.aws.plugins.module_utils.ecs import create_cluster
from ansible_collections.community.aws.plugins.module_utils.ecs import delete_cluster
from ansible_collections.community.aws.plugins.module_utils.ecs import get_cluster
from ansible_collections.community.aws.plugins.module_utils.ecs import tag_cluster
from ansible_collections.community.aws.plugins.module_utils.ecs import untag_cluster
from ansible_collections.community.aws.plugins.module_utils.ecs import update_cluster_capacity_providers
from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule


def _summarise(module, changes: List[str]) -> str:
    name = module.params["name"]
    if not changes:
        return f"No changes needed for cluster {name}."
    text = ", ".join(changes)
    if module.check_mode:
        return f"Check mode: would have {text}."
    return f"{text[0].upper()}{text[1:]}."


def _desired_strategy(module) -> List[Dict[str, Any]]:
    """The requested strategy, in the API shape, with the API defaults applied."""
    return [
        dict(capacityProvider=item["capacity_provider"], weight=item["weight"] or 0, base=item["base"] or 0)
        for item in module.params["capacity_provider_strategy"] or []
    ]


def _strategy_keys(strategy: List[Dict[str, Any]]) -> List[Tuple[Any, int, int]]:
    return sorted((item.get("capacityProvider"), item.get("weight") or 0, item.get("base") or 0) for item in strategy)


def _ecs_cluster_status_check(module, cluster: Optional[Dict[str, Any]]) -> None:
    """Exits or fails early when the status of the cluster does not allow the requested state."""
    if cluster is None or module.params["state"] == "has_instances":
        return

    name = module.params["name"]
    status = cluster.get("status")
    if module.params["state"] == "present":
        if status in ("PROVISIONING", "DEPROVISIONING"):
            module.fail_json(
                msg=f"Cluster {name} is {status}. Try again once the cluster is ACTIVE or INACTIVE.",
                changed=False,
                cluster=cluster,
            )
        if status == "FAILED":
            module.fail_json(
                msg=f"Cluster {name} is FAILED. Delete it with state=absent before creating it again.",
                changed=False,
                cluster=cluster,
            )
        return

    if status in ("INACTIVE", "DEPROVISIONING"):
        module.exit_json(changed=False, msg=f"Cluster {name} is already {status}.", cluster=cluster)
    if status == "PROVISIONING":
        module.fail_json(
            msg=f"Cluster {name} is PROVISIONING. Try again once the cluster is ACTIVE.",
            changed=False,
            cluster=cluster,
        )


def _create_cluster(client, module) -> Dict[str, Any]:
    params = dict(clusterName=module.params["name"])
    if module.params["capacity_providers"]:
        params["capacityProviders"] = module.params["capacity_providers"]
    strategy = _desired_strategy(module)
    if strategy:
        params["defaultCapacityProviderStrategy"] = strategy
    if module.params["tags"]:
        params["tags"] = ansible_dict_to_boto3_tag_list(module.params["tags"], "key", "value")

    if module.check_mode:
        return dict(
            clusterName=module.params["name"],
            capacityProviders=params.get("capacityProviders", []),
            defaultCapacityProviderStrategy=strategy,
            tags=module.params["tags"] or {},
        )
    return create_cluster(client, **params)


def _ensure_capacity_providers(client, module, cluster: Dict[str, Any]) -> Optional[str]:
    if not module.params["purge_capacity_providers"]:
        return None

    providers = module.params["capacity_providers"] or []
    strategy = _desired_strategy(module)
    providers_differ = sorted(providers) != sorted(cluster.get("capacityProviders", []))
    strategy_differs = _strategy_keys(strategy) != _strategy_keys(cluster.get("defaultCapacityProviderStrategy", []))
    if not providers_differ and not strategy_differs:
        return None

    if not module.check_mode:
        update_cluster_capacity_providers(client, module.params["name"], providers, strategy)
    cluster["capacityProviders"] = providers
    cluster["defaultCapacityProviderStrategy"] = strategy
    return "updated the capacity providers and the default capacity provider strategy"


def _ensure_tags(client, module, cluster: Dict[str, Any]) -> Optional[str]:
    desired = module.params["tags"]
    if desired is None:
        return None

    current = cluster.get("tags", {})
    tags_to_add, tags_to_remove = compare_aws_tags(current, desired, module.params["purge_tags"])
    if not tags_to_add and not tags_to_remove:
        return None
    if not module.check_mode:
        if tags_to_remove:
            untag_cluster(client, cluster["clusterArn"], tags_to_remove)
        if tags_to_add:
            tag_cluster(client, cluster["clusterArn"], tags_to_add)
    tags = {key: value for key, value in current.items() if key not in tags_to_remove}
    tags.update(tags_to_add)
    cluster["tags"] = tags
    return "updated the tags"


def ensure_present(client, module, cluster: Optional[Dict[str, Any]]) -> None:
    name = module.params["name"]
    changes = []

    # An INACTIVE cluster is deleted: the same name can be used again.
    if cluster is None or cluster.get("status") == "INACTIVE":
        cluster = _create_cluster(client, module)
        changes.append(f"created cluster {name}")
    else:
        changes.append(_ensure_capacity_providers(client, module, cluster))
        changes.append(_ensure_tags(client, module, cluster))
    changes = [change for change in changes if change]

    if changes and not module.check_mode:
        cluster = get_cluster(client, name) or cluster

    module.exit_json(changed=bool(changes), msg=_summarise(module, changes), cluster=cluster)


def ensure_absent(client, module, cluster: Optional[Dict[str, Any]]) -> None:
    name = module.params["name"]
    if cluster is None:
        module.exit_json(changed=False, msg=f"Cluster {name} does not exist.", cluster={})
    if module.check_mode:
        module.exit_json(changed=True, msg=f"Check mode: would have deleted cluster {name}.", cluster=cluster)

    delete_cluster(client, name)
    module.exit_json(changed=True, msg=f"Deleted cluster {name}.", cluster=cluster)


def wait_for_cluster_instances(client, module, cluster: Optional[Dict[str, Any]]) -> None:
    name = module.params["name"]
    if cluster is None:
        module.fail_json(msg=f"Cluster {name} not found.", changed=False, cluster={})

    repeat = module.params["repeat"]
    delay = module.params["delay"]
    for attempt in range(repeat + 1):
        if cluster.get("registeredContainerInstancesCount", 0) > 0:
            module.exit_json(changed=False, msg=f"Cluster {name} has container instances registered.", cluster=cluster)
        if attempt == repeat:
            break
        time.sleep(delay)
        cluster = get_cluster(client, name)
        if cluster is None:
            module.fail_json(msg=f"Cluster {name} not found.", changed=False, cluster={})

    module.fail_json(
        msg=f"Cluster instance count still zero after {repeat} tries of {delay} seconds each.",
        changed=False,
        cluster=cluster,
    )


def main() -> None:
    argument_spec = dict(
        state=dict(required=True, choices=["present", "absent", "has_instances"]),
        name=dict(required=True, type="str"),
        delay=dict(required=False, type="int", default=10),
        repeat=dict(required=False, type="int", default=10),
        purge_capacity_providers=dict(required=False, type="bool", default=True),
        capacity_providers=dict(required=False, type="list", elements="str"),
        capacity_provider_strategy=dict(
            required=False,
            type="list",
            elements="dict",
            options=dict(
                capacity_provider=dict(type="str"),
                weight=dict(type="int"),
                base=dict(type="int", default=0),
            ),
        ),
        tags=dict(required=False, type="dict", aliases=["resource_tags"]),
        purge_tags=dict(required=False, type="bool", default=True),
    )

    module = AnsibleAWSModule(argument_spec=argument_spec, supports_check_mode=True)

    try:
        client = module.client("ecs")
        cluster = get_cluster(client, module.params["name"])
        _ecs_cluster_status_check(module, cluster)
        if module.params["state"] == "present":
            ensure_present(client, module, cluster)
        elif module.params["state"] == "absent":
            ensure_absent(client, module, cluster)
        else:
            wait_for_cluster_instances(client, module, cluster)
    except (botocore.exceptions.ClientError, botocore.exceptions.BotoCoreError) as e:
        module.fail_json_aws(e, msg="Failed to connect to AWS.")
    except AnsibleAWSError as e:
        module.fail_json_aws_error(e)


if __name__ == "__main__":
    main()
