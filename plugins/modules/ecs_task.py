#!/usr/bin/python
# Copyright: Ansible Project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: ecs_task
version_added: 1.0.0
short_description: Run, start or stop a task in ECS
description:
  - Runs, starts and stops tasks of Amazon ECS task definitions.
author:
  - Mark Chance (@Java1Guy)
options:
  operation:
    description:
      - The task operation to execute.
      - V(run) places new tasks on the cluster. It requires O(task_definition).
      - V(start) starts a new task on the given container instances. It requires O(task_definition) and
        O(container_instances).
      - V(stop) stops a task. It requires O(task_definition) and O(task).
      - V(run) and V(start) are not idempotent, every execution starts new tasks.
    required: true
    choices: ["run", "start", "stop"]
    type: str
  cluster:
    description:
      - The name or ARN of the cluster of the task.
    type: str
    default: "default"
  task_definition:
    description:
      - The task definition to run or start, as C(family), C(family:revision) or ARN.
      - Required, but not used, when O(operation=stop).
    type: str
  overrides:
    description:
      - The overrides of the task definition, in the format of the ECS API.
    type: dict
  count:
    description:
      - The number of tasks to run, when O(operation=run). ECS runs one task when not set.
    type: int
  task:
    description:
      - The ARN or ID of the task to stop, when O(operation=stop).
    type: str
  container_instances:
    description:
      - The container instances on which to start the task, when O(operation=start).
    type: list
    elements: str
  started_by:
    description:
      - A value showing who or what started the task, for informational purposes.
    type: str
  network_configuration:
    description:
      - The network configuration of the task.
      - Only applicable to task definitions that use the C(awsvpc) network mode.
    type: dict
    suboptions:
      assign_public_ip:
        description:
          - Whether the elastic network interface of the task receives a public IP address.
        type: bool
        version_added: 1.5.0
      subnets:
        description:
          - The IDs of the subnets to which the task is attached.
          - Required when O(network_configuration) is set.
        type: list
        elements: str
      security_groups:
        description:
          - The names or IDs of the security groups of the task.
        type: list
        elements: str
  launch_type:
    description:
      - The launch type on which to run the task, when O(operation=run).
      - V(FARGATE) requires O(network_configuration).
    choices: ["EC2", "FARGATE"]
    type: str
  tags:
    description:
      - The tags to add to the tasks, when O(operation=run) or O(operation=start).
    type: dict
    aliases: ["resource_tags"]
  wait:
    description:
      - Whether to wait before returning.
      - When O(operation=run) or O(operation=start), waits for the tasks to be C(RUNNING).
      - When O(operation=stop), waits for the task to be C(STOPPED).
      - Use O(wait_complete) to wait for the tasks to finish and to get the exit codes of their containers.
    type: bool
    default: false
    version_added: 4.1.0
  wait_complete:
    description:
      - Whether to wait for the tasks to finish, and to return the exit codes of their containers.
      - Only applicable when O(operation=run) or O(operation=start).
    type: bool
    default: false
    version_added: 11.1.0
  wait_timeout:
    description:
      - The number of seconds to wait, when O(wait=true) or O(wait_complete=true).
    type: int
    default: 600
    version_added: 13.0.0
attributes:
  check_mode:
    description: Can run in check mode and report what would change without changing the target.
    support: full
  diff_mode:
    description: Does not return details on what has changed.
    support: none
notes:
  - Requires the C(ecs:RunTask), C(ecs:StartTask), C(ecs:StopTask) and C(ecs:DescribeTasks) IAM permissions,
    according to O(operation).
  - Using O(tags) also requires C(ecs:TagResource).
  - A task definition with an IAM role requires C(iam:PassRole) on that role.
  - Looking up security groups by name requires C(ec2:DescribeSubnets) and C(ec2:DescribeSecurityGroups).
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.boto3
"""

EXAMPLES = r"""
# Note: These examples do not set authentication details, see the AWS Guide for details.

- name: Run a task
  community.aws.ecs_task:
    operation: run
    cluster: "console-sample-app-static-cluster"
    task_definition: "console-sample-app-static-taskdef"
    count: 1
    started_by: "ansible_user"
  register: task_output

- name: Start a task on a container instance
  community.aws.ecs_task:
    operation: start
    cluster: "console-sample-app-static-cluster"
    task_definition: "console-sample-app-static-taskdef"
    tags:
      resourceName: "a_task_for_ansible_to_run"
      version: "1.4"
    container_instances:
      - "arn:aws:ecs:us-west-2:123456789012:container-instance/79c23f22-876c-438a-bddf-55c98a3538a8"
    started_by: "ansible_user"

- name: Run a task on Fargate with a public IP address
  community.aws.ecs_task:
    operation: run
    count: 2
    cluster: "console-sample-app-static-cluster"
    task_definition: "console-sample-app-static-taskdef"
    launch_type: "FARGATE"
    network_configuration:
      assign_public_ip: true
      subnets:
        - "subnet-abcd1234"
      security_groups:
        - "sg-aaaa1111"
        - "my_security_group"

- name: Stop a task
  community.aws.ecs_task:
    operation: stop
    cluster: "console-sample-app-static-cluster"
    task_definition: "console-sample-app-static-taskdef"
    task: "arn:aws:ecs:us-west-2:123456789012:task/3f8353d1-29a8-4689-bbf6-ad79937ffe8a"
    wait: true

# The exit codes are in task_output.task[0].containers[0].exitCode
- name: Run a task and wait for it to finish
  community.aws.ecs_task:
    operation: run
    cluster: "console-sample-app-static-cluster"
    task_definition: "console-sample-app-static-taskdef"
    launch_type: "FARGATE"
    network_configuration:
      subnets:
        - "subnet-abcd1234"
    wait_complete: true
    wait_timeout: 1800
  register: task_output
"""

RETURN = r"""
task:
  description:
    - When O(operation=run) or O(operation=start), the list of the new tasks. Empty in check mode.
    - When O(operation=stop), the task as a dictionary. Empty when the task does not exist.
    - The keys below are those of each task.
  returned: always
  type: complex
  contains:
    attachments:
      description: The resources attached to the task, such as network interfaces.
      returned: when AWS reports it
      type: list
      elements: dict
      sample: []
    attributes:
      description: The attributes of the task.
      returned: when AWS reports it
      type: list
      elements: dict
      sample: [{"name": "ecs.cpu-architecture", "value": "x86_64"}]
    availabilityZone:
      description: The availability zone of the task.
      returned: when AWS reports it
      type: str
      sample: "us-west-2a"
    capacityProviderName:
      description: The capacity provider of the task.
      returned: when AWS reports it
      type: str
      sample: "FARGATE"
    clusterArn:
      description: The ARN of the cluster of the task.
      returned: when AWS reports it
      type: str
      sample: "arn:aws:ecs:us-west-2:123456789012:cluster/c"
    connectivity:
      description: The connectivity status of the task.
      returned: when AWS reports it
      type: str
      sample: "CONNECTED"
    connectivityAt:
      description: When the task was connected.
      returned: when AWS reports it
      type: str
      sample: "2026-01-01T12:00:00+00:00"
    containerInstanceArn:
      description: The ARN of the container instance of the task.
      returned: when AWS reports it
      type: str
      sample: "arn:aws:ecs:us-west-2:123456789012:container-instance/c/1"
    containers:
      description: The containers of the task.
      returned: when AWS reports it
      type: list
      elements: dict
      contains:
        containerArn:
          description: The ARN of the container.
          type: str
          sample: "arn:aws:ecs:us-west-2:123456789012:container/c/1/2"
        taskArn:
          description: The ARN of the task.
          type: str
          sample: "arn:aws:ecs:us-west-2:123456789012:task/c/1"
        name:
          description: The name of the container.
          type: str
          sample: "app"
        image:
          description: The image of the container.
          type: str
          sample: "nginx"
        imageDigest:
          description: The digest of the image.
          type: str
          sample: "sha256:0123"
        runtimeId:
          description: The ID of the container runtime.
          type: str
          sample: "0123-456"
        lastStatus:
          description: The last known status of the container.
          type: str
          sample: "STOPPED"
        exitCode:
          description: The exit code of the container, once it has stopped.
          type: int
          sample: 0
        reason:
          description: Details about the status of the container.
          type: str
          sample: "OutOfMemoryError"
        networkBindings:
          description: The port bindings of the container.
          type: list
          elements: dict
          sample: []
        networkInterfaces:
          description: The network interfaces of the container.
          type: list
          elements: dict
          sample: []
        healthStatus:
          description: The health of the container.
          type: str
          sample: "UNKNOWN"
        managedAgents:
          description: The managed agents of the container.
          type: list
          elements: dict
          sample: []
        cpu:
          description: The CPU units of the container.
          type: str
          sample: "0"
        memory:
          description: The memory limit of the container, in MiB.
          type: str
          sample: "512"
        memoryReservation:
          description: The soft memory limit of the container, in MiB.
          type: str
          sample: "256"
        gpuIds:
          description: The IDs of the GPUs assigned to the container.
          type: list
          elements: str
          sample: []
        gpuSharingStrategy:
          description: How the GPUs of the container are shared.
          type: str
          sample: "none"
        neuronDeviceIds:
          description: The IDs of the Neuron devices assigned to the container.
          type: list
          elements: str
          sample: []
    cpu:
      description: The CPU units of the task.
      returned: when AWS reports it
      type: str
      sample: "256"
    createdAt:
      description: When the task was created.
      returned: when AWS reports it
      type: str
      sample: "2026-01-01T12:00:00+00:00"
    desiredStatus:
      description: The desired status of the task.
      returned: when AWS reports it
      type: str
      sample: "RUNNING"
    enableExecuteCommand:
      description: Whether ECS Exec is enabled.
      returned: when AWS reports it
      type: bool
      sample: false
    ephemeralStorage:
      description: The ephemeral storage of the task.
      returned: when AWS reports it
      type: dict
      sample: {"sizeInGiB": 20}
    executionStoppedAt:
      description: When the execution of the task stopped.
      returned: when AWS reports it
      type: str
      sample: "2026-01-01T12:00:00+00:00"
    fargateEphemeralStorage:
      description: The Fargate ephemeral storage of the task.
      returned: when AWS reports it
      type: dict
      sample: {"sizeInGiB": 20}
    group:
      description: The task group.
      returned: when AWS reports it
      type: str
      sample: "family:app"
    healthStatus:
      description: The health of the task.
      returned: when AWS reports it
      type: str
      sample: "UNKNOWN"
    inferenceAccelerators:
      description: The Elastic Inference accelerators of the task.
      returned: when AWS reports it
      type: list
      elements: dict
      sample: []
    lastStatus:
      description: The last known status of the task.
      returned: when AWS reports it
      type: str
      sample: "RUNNING"
    launchType:
      description: The launch type of the task.
      returned: when AWS reports it
      type: str
      sample: "FARGATE"
    memory:
      description: The memory of the task, in MiB.
      returned: when AWS reports it
      type: str
      sample: "512"
    overrides:
      description: The overrides of the task.
      returned: when AWS reports it
      type: dict
      contains:
        containerOverrides:
          description: The overrides of each container.
          type: list
          elements: dict
          sample: [{"name": "app", "command": ["true"]}]
        cpu:
          description: The CPU override of the task.
          type: str
          sample: "256"
        memory:
          description: The memory override of the task.
          type: str
          sample: "512"
        inferenceAcceleratorOverrides:
          description: The Elastic Inference accelerator overrides.
          type: list
          elements: dict
          sample: []
        executionRoleArn:
          description: The task execution role override.
          type: str
          sample: "arn:aws:iam::123456789012:role/execution"
        taskRoleArn:
          description: The task role override.
          type: str
          sample: "arn:aws:iam::123456789012:role/task"
        ephemeralStorage:
          description: The ephemeral storage override.
          type: dict
          sample: {"sizeInGiB": 30}
    platformFamily:
      description: The operating system family of the task.
      returned: when AWS reports it
      type: str
      sample: "Linux"
    platformVersion:
      description: The Fargate platform version of the task.
      returned: when AWS reports it
      type: str
      sample: "1.4.0"
    pullStartedAt:
      description: When the image pull started.
      returned: when AWS reports it
      type: str
      sample: "2026-01-01T12:00:00+00:00"
    pullStoppedAt:
      description: When the image pull finished.
      returned: when AWS reports it
      type: str
      sample: "2026-01-01T12:00:00+00:00"
    startedAt:
      description: When the task started.
      returned: when AWS reports it
      type: str
      sample: "2026-01-01T12:00:00+00:00"
    startedBy:
      description: The value of O(started_by), or the deployment that started the task.
      returned: when AWS reports it
      type: str
      sample: "ansible_user"
    stopCode:
      description: The code telling why the task was stopped.
      returned: when AWS reports it
      type: str
      sample: "EssentialContainerExited"
    stoppedAt:
      description: When the task stopped.
      returned: when AWS reports it
      type: str
      sample: "2026-01-01T12:00:00+00:00"
    stoppedReason:
      description: The reason why the task was stopped.
      returned: when AWS reports it
      type: str
      sample: "Essential container in task exited"
    stoppingAt:
      description: When the task started to stop.
      returned: when AWS reports it
      type: str
      sample: "2026-01-01T12:00:00+00:00"
    tags:
      description: The tags of the task, as a list of C(key) and C(value) pairs.
      returned: when AWS reports it
      type: list
      elements: dict
      sample: [{"key": "Name", "value": "job"}]
    taskArn:
      description: The ARN of the task.
      returned: when there is a task
      type: str
      sample: "arn:aws:ecs:us-west-2:123456789012:task/c/0123456789abcdef"
    taskDefinitionArn:
      description: The ARN of the task definition.
      returned: when AWS reports it
      type: str
      sample: "arn:aws:ecs:us-west-2:123456789012:task-definition/app:1"
    trustedExecutionSummary:
      description: The attestation summary of the task.
      returned: when AWS reports it
      type: dict
      sample: {"isolationMode": "none"}
    version:
      description: The version counter of the task.
      returned: when AWS reports it
      type: int
      sample: 3
failures:
  description: The tasks that ECS could not place.
  returned: when O(operation=run) or O(operation=start)
  type: list
  elements: dict
  contains:
    arn:
      description: The ARN of the resource that failed.
      type: str
      sample: "arn:aws:ecs:us-west-2:123456789012:container-instance/c/1"
    reason:
      description: The reason of the failure.
      type: str
      sample: "RESOURCE:MEMORY"
    detail:
      description: Details about the failure.
      type: str
      sample: "Not enough memory."
  version_added: 13.0.0
msg:
  description: What was done or, in check mode, what would have been done.
  returned: always
  type: str
  sample: "Started 1 task(s) from app:1."
  version_added: 13.0.0
"""

from typing import Any
from typing import Dict
from typing import List
from typing import Optional

try:
    import botocore
except ImportError:
    pass  # Handled by AnsibleAWSModule

from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError
from ansible_collections.amazon.aws.plugins.module_utils.tagging import ansible_dict_to_boto3_tag_list
from ansible_collections.amazon.aws.plugins.module_utils.waiter import custom_waiter_config

from ansible_collections.community.aws.plugins.module_utils.ecs import describe_tasks
from ansible_collections.community.aws.plugins.module_utils.ecs import format_network_configuration
from ansible_collections.community.aws.plugins.module_utils.ecs import run_task
from ansible_collections.community.aws.plugins.module_utils.ecs import start_task
from ansible_collections.community.aws.plugins.module_utils.ecs import stop_task
from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule


def _task_params(module, ec2_client) -> Dict[str, Any]:
    """The request parameters that RunTask and StartTask have in common."""
    params = dict(cluster=module.params["cluster"], taskDefinition=module.params["task_definition"])
    if module.params["overrides"]:
        params["overrides"] = module.params["overrides"]
    if module.params["started_by"]:
        params["startedBy"] = module.params["started_by"]
    network_configuration = module.params["network_configuration"]
    if network_configuration and any(value is not None for value in network_configuration.values()):
        params["networkConfiguration"] = format_network_configuration(ec2_client, network_configuration)
    if module.params["tags"]:
        params["tags"] = ansible_dict_to_boto3_tag_list(module.params["tags"], "key", "value")
    return params


def _wait_for_tasks(
    client,
    module,
    waiter_name: str,
    tasks: List[Dict[str, Any]],
    changed: bool = True,
    failures: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Waits for the tasks and returns their state after the wait."""
    cluster = module.params["cluster"]
    task_arns = [task["taskArn"] for task in tasks]
    waiter = client.get_waiter(waiter_name)
    try:
        waiter.wait(
            cluster=cluster,
            tasks=task_arns,
            # Passed on to DescribeTasks, so that the last response of a failed wait has the tags
            include=["TAGS"],
            WaiterConfig=custom_waiter_config(module.params["wait_timeout"], default_pause=6),
        )
    except botocore.exceptions.WaiterError as e:
        tasks = (e.last_response or {}).get("tasks") or tasks
        state = "stop" if waiter_name == "tasks_stopped" else "run"
        msg = f"Failed waiting for the task(s) to {state}"
        reasons = sorted({task["stoppedReason"] for task in tasks if task.get("stoppedReason")})
        if reasons:
            msg += f" ({', '.join(reasons)})"
        result = tasks[0] if module.params["operation"] == "stop" else tasks
        # Only operation=run and operation=start have placement failures to report
        extra = {} if failures is None else dict(failures=failures)
        module.fail_json_aws(e, msg=msg, changed=changed, task=result, **extra)
    return describe_tasks(client, cluster, task_arns)["tasks"]


def _launch_tasks(client, ec2_client, module) -> None:
    """Handles operation=run and operation=start."""
    operation = module.params["operation"]
    definition = module.params["task_definition"]
    params = _task_params(module, ec2_client)
    if operation == "run":
        verb, past, launch = "run", "Ran", run_task
        if module.params["count"] is not None:
            params["count"] = module.params["count"]
        if module.params["launch_type"]:
            params["launchType"] = module.params["launch_type"]
    else:
        verb, past, launch = "started", "Started", start_task
        params["containerInstances"] = module.params["container_instances"]

    if module.check_mode:
        msg = f"Check mode: would have {verb} task(s) from {definition}."
        module.exit_json(changed=True, msg=msg, task=[], failures=[])

    response = launch(client, **params)
    tasks = response.get("tasks", [])
    failures = response.get("failures", [])
    if not tasks:
        reasons = ", ".join(sorted({failure.get("reason", "unknown") for failure in failures})) or "unknown"
        msg = f"No task could be launched from {definition}: {reasons}."
        module.fail_json(msg=msg, changed=False, task=[], failures=failures)

    msg = f"{past} {len(tasks)} task(s) from {definition}."
    if failures:
        msg += f" {len(failures)} could not be placed, see failures."

    if module.params["wait_complete"]:
        # Waiting for STOPPED alone also covers the tasks that fail before reaching RUNNING
        tasks = _wait_for_tasks(client, module, "tasks_stopped", tasks, failures=failures)
    elif module.params["wait"]:
        tasks = _wait_for_tasks(client, module, "tasks_running", tasks, failures=failures)

    module.exit_json(changed=True, msg=msg, task=tasks, failures=failures)


def _stop_task(client, module) -> None:
    cluster = module.params["cluster"]
    task_id = module.params["task"]

    response = describe_tasks(client, cluster, [task_id])
    unexpected = [failure for failure in response.get("failures", []) if failure.get("reason") != "MISSING"]
    if unexpected:
        module.fail_json(msg=f"Unable to describe task {task_id}: {unexpected}", changed=False, task={})
    if not response.get("tasks"):
        module.exit_json(changed=False, msg=f"Task {task_id} does not exist.", task={})

    task = response["tasks"][0]
    if task.get("desiredStatus") == "STOPPED":
        if task.get("lastStatus") != "STOPPED" and module.params["wait"] and not module.check_mode:
            task = _wait_for_tasks(client, module, "tasks_stopped", [task], changed=False)[0]
        msg = f"Task {task_id} is already stopped or stopping."
        module.exit_json(changed=False, msg=msg, task=task)

    if module.check_mode:
        module.exit_json(changed=True, msg=f"Check mode: would have stopped task {task_id}.", task=task)

    task = stop_task(client, cluster, task_id)
    if module.params["wait"]:
        task = _wait_for_tasks(client, module, "tasks_stopped", [task])[0]

    module.exit_json(changed=True, msg=f"Stopped task {task_id}.", task=task)


def main() -> None:
    argument_spec = dict(
        operation=dict(required=True, choices=["run", "start", "stop"]),
        cluster=dict(required=False, type="str", default="default"),
        task_definition=dict(required=False, type="str"),
        overrides=dict(required=False, type="dict"),
        count=dict(required=False, type="int"),
        task=dict(required=False, type="str"),
        container_instances=dict(required=False, type="list", elements="str"),
        started_by=dict(required=False, type="str"),
        network_configuration=dict(
            required=False,
            type="dict",
            options=dict(
                subnets=dict(type="list", elements="str"),
                security_groups=dict(type="list", elements="str"),
                assign_public_ip=dict(type="bool"),
            ),
        ),
        launch_type=dict(required=False, choices=["EC2", "FARGATE"]),
        tags=dict(required=False, type="dict", aliases=["resource_tags"]),
        wait=dict(required=False, default=False, type="bool"),
        wait_complete=dict(required=False, default=False, type="bool"),
        wait_timeout=dict(required=False, default=600, type="int"),
    )

    module = AnsibleAWSModule(
        argument_spec=argument_spec,
        supports_check_mode=True,
        required_if=[
            ("launch_type", "FARGATE", ["network_configuration"]),
            ("operation", "run", ["task_definition"]),
            ("operation", "start", ["task_definition", "container_instances"]),
            ("operation", "stop", ["task_definition", "task"]),
        ],
    )

    if module.params["wait_complete"] and module.params["operation"] == "stop":
        module.warn("wait_complete is only supported for operation=run and operation=start, ignoring")

    try:
        client = module.client("ecs")
        if module.params["operation"] == "stop":
            _stop_task(client, module)
        else:
            _launch_tasks(client, module.client("ec2"), module)
    except (botocore.exceptions.ClientError, botocore.exceptions.BotoCoreError) as e:
        module.fail_json_aws(e, msg="Failed to connect to AWS.")
    except AnsibleAWSError as e:
        module.fail_json_aws_error(e)


if __name__ == "__main__":
    main()
