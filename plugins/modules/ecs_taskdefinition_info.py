#!/usr/bin/python

# Copyright: Ansible Project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: ecs_taskdefinition_info
version_added: 1.0.0
short_description: Describe ECS task definitions
description:
    - Describes Amazon Elastic Container Service (ECS) task definitions.
notes:
    - This module requires the C(ecs:DescribeTaskDefinition) IAM permission, and C(ecs:ListTaskDefinitions) when
      O(task_definition) is not set.
    - When O(task_definition) is not set, the module makes one API call per task definition, which can be slow in
      regions with many task definitions.
    - Before release 13.0.0, the module returned the keys of a single task definition at the top level of the
      result. They are now returned as RV(taskdefinitions[0]).
author:
    - Gustavo Maia (@gurumaia)
    - Mark Chance (@Java1Guy)
    - Darek Kaczynski (@kaczynskid)
options:
    task_definition:
        description:
            - The task definition to describe, as a family (its latest V(ACTIVE) revision), as C(family:revision)
              or as an ARN.
            - When not set, every V(ACTIVE) task definition is described.
            - Before release 13.0.0, this option was required.
        required: false
        type: str
        aliases: ["name"]
attributes:
    check_mode:
        description: The module only reads task definitions, so check mode is supported.
        support: full
    diff_mode:
        description: Will not show differences when run in diff mode.
        support: none
seealso:
    - module: community.aws.ecs_taskdefinition
extends_documentation_fragment:
    - amazon.aws.common.modules
    - amazon.aws.region.modules
    - amazon.aws.boto3
"""

EXAMPLES = r"""
# Note: These examples do not set authentication details, see the AWS Guide for details.

- name: Describe the latest ACTIVE revision of a family
  community.aws.ecs_taskdefinition_info:
    task_definition: "test-td"
  register: result

- name: Describe a revision
  community.aws.ecs_taskdefinition_info:
    task_definition: "test-td:3"

- name: Describe every ACTIVE task definition
  community.aws.ecs_taskdefinition_info:
  register: all_task_definitions
"""

RETURN = r"""
taskdefinitions:
    description:
        - The task definitions, with their keys in snake_case.
        - The keys of RV(taskdefinitions[].tags), RV(taskdefinitions[].container_definitions[].docker_labels)
          and of the C(options) of the log and FireLens configurations are returned as set.
        - An empty list when the task definition does not exist.
    returned: always
    type: list
    elements: dict
    version_added: 13.0.0
    contains:
        task_definition_arn:
            description: "The ARN of the task definition."
            returned: always
            type: str
            sample: "arn:aws:ecs:us-east-1:123456789012:task-definition/nginx:1"
        family:
            description: "The family of the task definition."
            returned: always
            type: str
            sample: "nginx"
        revision:
            description: "The revision of the task definition in its family."
            returned: always
            type: int
            sample: 1
        status:
            description: "The status of the task definition, V(ACTIVE), V(INACTIVE) or V(DELETE_IN_PROGRESS)."
            returned: always
            type: str
            sample: "ACTIVE"
        container_definitions:
            description: "The container definitions of the task."
            returned: always
            type: list
            elements: dict
            contains:
                name:
                    description: "The name of the container."
                    type: str
                    sample: "web"
                image:
                    description: "The image used to start the container."
                    type: str
                    sample: "nginx:latest"
                repository_credentials:
                    description: "The private repository authentication credentials."
                    returned: when set
                    type: dict
                    sample: {"credentials_parameter": "arn:aws:secretsmanager:us-east-1:123456789012:secret:registry"}
                cpu:
                    description: "The number of CPU units reserved for the container."
                    type: int
                    sample: 0
                memory:
                    description: "The hard limit (in MiB) of memory for the container."
                    returned: when set
                    type: int
                    sample: 512
                memory_reservation:
                    description: "The soft limit (in MiB) of memory reserved for the container."
                    returned: when set
                    type: int
                    sample: 256
                links:
                    description: "The links to other containers."
                    returned: when set
                    type: list
                    elements: str
                    sample: ["db"]
                port_mappings:
                    description: "The port mappings of the container."
                    type: list
                    elements: dict
                    sample: [{"container_port": 80, "host_port": 80, "protocol": "tcp"}]
                essential:
                    description: "Whether the task stops when this container stops."
                    type: bool
                    sample: true
                restart_policy:
                    description: "The restart policy of the container."
                    returned: when set
                    type: dict
                    sample: {"enabled": true}
                entry_point:
                    description: "The entry point passed to the container."
                    returned: when set
                    type: list
                    elements: str
                    sample: ["sh", "-c"]
                command:
                    description: "The command passed to the container."
                    returned: when set
                    type: list
                    elements: str
                    sample: ["echo", "hello"]
                environment:
                    description: "The environment variables passed to the container."
                    type: list
                    elements: dict
                    sample: [{"name": "PORT", "value": "8080"}]
                environment_files:
                    description: "The files containing environment variables passed to the container."
                    returned: when set
                    type: list
                    elements: dict
                    sample: [{"type": "s3", "value": "arn:aws:s3:::my-bucket/app.env"}]
                mount_points:
                    description: "The mount points for data volumes in the container."
                    type: list
                    elements: dict
                    sample: [{"source_volume": "my-vol", "container_path": "/data"}]
                volumes_from:
                    description: "The data volumes mounted from other containers."
                    type: list
                    elements: dict
                    sample: [{"source_container": "app", "read_only": false}]
                linux_parameters:
                    description: "The Linux-specific modifications applied to the container."
                    returned: when set
                    type: dict
                    sample: {"init_process_enabled": true}
                secrets:
                    description: "The secrets passed to the container."
                    returned: when set
                    type: list
                    elements: dict
                    sample: [{"name": "API_KEY", "value_from": "arn:aws:ssm:us-east-1:123456789012:parameter/api_key"}]
                depends_on:
                    description: "The dependencies of the container for startup and shutdown."
                    returned: when set
                    type: list
                    elements: dict
                    sample: [{"container_name": "app", "condition": "START"}]
                start_timeout:
                    description: "The time (in seconds) to wait for the dependencies of the container to resolve."
                    returned: when set
                    type: int
                    sample: 30
                stop_timeout:
                    description: "The time (in seconds) to wait before the container is killed if it does not exit on its own."
                    returned: when set
                    type: int
                    sample: 30
                version_consistency:
                    description: "Whether the image tag is resolved to a digest when the task starts."
                    returned: when set
                    type: str
                    sample: "enabled"
                hostname:
                    description: "The hostname of the container."
                    returned: when set
                    type: str
                    sample: "web"
                user:
                    description: "The user used inside the container."
                    returned: when set
                    type: str
                    sample: "nobody"
                working_directory:
                    description: "The working directory of the container."
                    returned: when set
                    type: str
                    sample: "/app"
                disable_networking:
                    description: "Whether networking is disabled within the container."
                    returned: when set
                    type: bool
                    sample: false
                privileged:
                    description: "Whether the container has elevated privileges on the host."
                    returned: when set
                    type: bool
                    sample: false
                readonly_root_filesystem:
                    description: "Whether the root file system of the container is read-only."
                    returned: when set
                    type: bool
                    sample: false
                dns_servers:
                    description: "The DNS servers presented to the container."
                    returned: when set
                    type: list
                    elements: str
                    sample: ["10.0.0.2"]
                dns_search_domains:
                    description: "The DNS search domains presented to the container."
                    returned: when set
                    type: list
                    elements: str
                    sample: ["example.com"]
                extra_hosts:
                    description: "The hostnames and IP addresses appended to C(/etc/hosts) in the container."
                    returned: when set
                    type: list
                    elements: dict
                    sample: [{"hostname": "db", "ip_address": "10.0.0.10"}]
                docker_security_options:
                    description: "The custom labels for SELinux and AppArmor multi-level security systems."
                    returned: when set
                    type: list
                    elements: str
                    sample: ["no-new-privileges"]
                interactive:
                    description: "Whether stdin is kept open for the container."
                    returned: when set
                    type: bool
                    sample: false
                pseudo_terminal:
                    description: "Whether a TTY is allocated for the container."
                    returned: when set
                    type: bool
                    sample: false
                docker_labels:
                    description: "The Docker labels of the container. Keys are returned as set."
                    returned: when set
                    type: dict
                    sample: {"com.example.team": "platform"}
                ulimits:
                    description: "The ulimits set in the container."
                    returned: when set
                    type: list
                    elements: dict
                    sample: [{"name": "nofile", "soft_limit": 1024, "hard_limit": 2048}]
                log_configuration:
                    description: "The log configuration of the container. The keys of C(options) are returned as set."
                    returned: when set
                    type: dict
                    sample: {"log_driver": "awslogs", "options": {"awslogs-group": "/ecs/app"}}
                health_check:
                    description: "The health check of the container, including the defaults applied by AWS."
                    returned: when set
                    type: dict
                    sample: {"command": ["CMD-SHELL", "true"], "interval": 30, "timeout": 5, "retries": 3}
                system_controls:
                    description: "The namespaced kernel parameters set in the container."
                    type: list
                    elements: dict
                    sample: [{"namespace": "net.core.somaxconn", "value": "1024"}]
                resource_requirements:
                    description: "The type and amount of resources assigned to the container."
                    returned: when set
                    type: list
                    elements: dict
                    sample: [{"type": "GPU", "value": "1"}]
                firelens_configuration:
                    description: "The FireLens configuration of the container. The keys of C(options) are returned as set."
                    returned: when set
                    type: dict
                    sample: {"type": "fluentbit", "options": {"enable-ecs-log-metadata": "true"}}
                credential_specs:
                    description: "The Active Directory credential specifications of the container."
                    returned: when set
                    type: list
                    elements: str
                    sample: ["credentialspec:arn:aws:s3:::my-bucket/spec.json"]
        task_role_arn:
            description: "The ARN of the IAM role that the containers of the task can assume."
            returned: when set
            type: str
            sample: "arn:aws:iam::123456789012:role/ecs-task"
        execution_role_arn:
            description: "The ARN of the task execution role."
            returned: when set
            type: str
            sample: "arn:aws:iam::123456789012:role/ecs-task-execution"
        network_mode:
            description: "The Docker networking mode of the containers."
            returned: when set
            type: str
            sample: "awsvpc"
        volumes:
            description: "The data volumes of the task."
            returned: always
            type: list
            elements: dict
            sample: [{"name": "my-vol", "host": {}}]
        requires_attributes:
            description: "The container instance attributes required by the task."
            returned: when the task requires attributes
            type: list
            elements: dict
            sample: [{"name": "com.amazonaws.ecs.capability.docker-remote-api.1.18"}]
        placement_constraints:
            description: "The placement constraints of the task."
            returned: always
            type: list
            elements: dict
            sample: [{"type": "memberOf", "expression": "attribute:ecs.instance-type =~ t3.*"}]
        compatibilities:
            description: "The launch types the task definition is compatible with."
            returned: always
            type: list
            elements: str
            sample: ["EC2", "FARGATE"]
        requires_compatibilities:
            description: "The launch types the task definition was validated against."
            returned: when set
            type: list
            elements: str
            sample: ["FARGATE"]
        runtime_platform:
            description: "The operating system and CPU architecture of the task."
            returned: when set
            type: dict
            sample: {"cpu_architecture": "X86_64", "operating_system_family": "LINUX"}
        cpu:
            description: "The number of CPU units used by the task."
            returned: when set
            type: str
            sample: "256"
        memory:
            description: "The amount (in MiB) of memory used by the task."
            returned: when set
            type: str
            sample: "512"
        inference_accelerators:
            description: "The Elastic Inference accelerators of the task."
            returned: when set
            type: list
            elements: dict
            sample: []
        pid_mode:
            description: "The process namespace of the containers."
            returned: when set
            type: str
            sample: "task"
        ipc_mode:
            description: "The IPC resource namespace of the containers."
            returned: when set
            type: str
            sample: "task"
        proxy_configuration:
            description: "The App Mesh proxy configuration of the task."
            returned: when set
            type: dict
            sample: {"type": "APPMESH", "container_name": "envoy"}
        ephemeral_storage:
            description: "The amount of ephemeral storage allocated for the task."
            returned: when set
            type: dict
            sample: {"size_in_gi_b": 21}
        enable_fault_injection:
            description: "Whether fault injection is enabled for the task."
            returned: when set
            type: bool
            sample: false
        registered_at:
            description: "When the task definition was registered."
            returned: always
            type: str
            sample: "2026-12-24T10:00:00+00:00"
        registered_by:
            description: "The principal that registered the task definition."
            returned: always
            type: str
            sample: "arn:aws:iam::123456789012:user/admin"
        deregistered_at:
            description: "When the task definition was deregistered."
            returned: when the task definition is not V(ACTIVE)
            type: str
            sample: "2026-12-24T11:00:00+00:00"
        delete_requested_at:
            description: "When the deletion of the task definition was requested."
            returned: when the task definition is V(DELETE_IN_PROGRESS)
            type: str
            sample: "2026-12-24T11:00:00+00:00"
        tags:
            description: "The tags of the task definition."
            returned: always
            type: dict
            sample: {"environment": "production"}
            version_added: 13.0.0
"""

from typing import Any
from typing import Dict
from typing import List

try:
    import botocore
except ImportError:
    pass  # Handled by AnsibleAWSModule

from ansible.module_utils.common.dict_transformations import _camel_to_snake

from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError

from ansible_collections.community.aws.plugins.module_utils.ecs import get_task_definition
from ansible_collections.community.aws.plugins.module_utils.ecs import list_task_definition_arns
from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule

# Keys whose values hold user-defined keys, which are returned as set.
USER_DEFINED_KEYS = ("dockerLabels", "options", "driverOpts", "labels", "tags")


def to_snake(value: Any) -> Any:
    """camel_dict_to_snake_dict() only honours its ignore_list at the top level, not in nested dicts and lists."""
    if isinstance(value, list):
        return [to_snake(item) for item in value]
    if isinstance(value, dict):
        return {
            _camel_to_snake(key): (item if key in USER_DEFINED_KEYS else to_snake(item)) for key, item in value.items()
        }
    return value


def describe_task_definitions(client, module) -> List[Dict[str, Any]]:
    name = module.params["task_definition"]
    if name:
        task_definitions = [get_task_definition(client, name)]
    else:
        task_definitions = [get_task_definition(client, arn) for arn in list_task_definition_arns(client)]
    # A task definition can disappear between the list and the describe calls.
    return [to_snake(task_definition) for task_definition in task_definitions if task_definition]


def main() -> None:
    argument_spec = dict(
        task_definition=dict(type="str", aliases=["name"]),
    )

    module = AnsibleAWSModule(argument_spec=argument_spec, supports_check_mode=True)

    try:
        client = module.client("ecs")
        task_definitions = describe_task_definitions(client, module)
    except (botocore.exceptions.ClientError, botocore.exceptions.BotoCoreError) as e:
        module.fail_json_aws(e, msg="Failed to connect to AWS.")
    except AnsibleAWSError as e:
        module.fail_json_aws_error(e)

    module.exit_json(changed=False, taskdefinitions=task_definitions)


if __name__ == "__main__":
    main()
