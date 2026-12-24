#!/usr/bin/python

# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: ecs_taskdefinition
version_added: 1.0.0
short_description: Register, deregister and delete ECS task definitions
description:
    - Registers, deregisters and deletes Amazon Elastic Container Service (ECS) task definitions.
    - A task definition is immutable. With O(state=present), the module looks for an V(ACTIVE) revision of
      O(family) that has every property requested, and registers a new revision when none has.
      Tags are not compared, they are updated on the matching revision.
notes:
    - This module requires the C(ecs:RegisterTaskDefinition), C(ecs:DescribeTaskDefinition), C(ecs:ListTaskDefinitions)
      and C(ecs:DeregisterTaskDefinition) IAM permissions.
    - O(delete=true) also requires C(ecs:DeleteTaskDefinitions).
    - Using O(tags) also requires C(ecs:TagResource) and C(ecs:UntagResource).
    - Using O(task_role_arn) or O(execution_role_arn) also requires C(iam:PassRole) on those roles.
    - Support for O(tags), O(purge_tags), O(delete), O(wait) and O(wait_timeout) was added in release 13.0.0.
seealso:
    - module: community.aws.ecs_taskdefinition_info
author:
    - Mark Chance (@Java1Guy)
    - Alina Buzachis (@alinabuzachis)
options:
    state:
        description:
            - The desired state of the task definition.
            - V(present) registers a new revision of O(family), unless an V(ACTIVE) revision already has every
              property requested.
            - V(absent) deregisters the revision given by O(arn) or by O(family) and O(revision), or every revision
              of O(family) when only O(family) is set. With O(delete=true) the revisions are also deleted.
            - Before release 13.0.0, this option was required.
        required: false
        default: present
        choices: ['present', 'absent']
        type: str
    arn:
        description:
            - The ARN of the task definition to deregister or delete, with O(state=absent).
        required: false
        type: str
    family:
        description:
            - The family of the task definition.
            - Required with O(state=present). With O(state=absent), either O(arn) or O(family) is required.
            - The alias O(name) was added in release 13.0.0.
        required: false
        type: str
        aliases: ["name"]
    revision:
        description:
            - A revision number for the task definition.
            - With O(state=present), the revision must either exist and be V(ACTIVE), or be the next revision of
              O(family). An existing revision is returned as is, its properties are not compared.
            - With O(state=absent), the revision of O(family) to deregister or delete.
        required: false
        type: int
    force_create:
        description:
            - Always register a new revision, even when an V(ACTIVE) revision already has every property requested.
        required: false
        type: bool
        default: false
    containers:
        description:
            - A list of container definitions, required with O(state=present).
            - Each container definition is passed to the API as is, with its keys in camelCase.
              See U(https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_ContainerDefinition.html)
              for the complete list of parameters.
            - The sub-options below are not validated by the module, their types, choices and required flags are
              checked by botocore and AWS. Parameters that are not listed below can be used as well.
            - Before release 13.0.0, this option was also required with O(state=absent).
        required: false
        type: list
        elements: dict
        suboptions:
            name:
                description: The name of a container.
                required: false
                type: str
            image:
                description: The image used to start a container.
                required: false
                type: str
            repositoryCredentials:
                description: The private repository authentication credentials to use.
                required: false
                type: dict
                suboptions:
                    credentialsParameter:
                        description:
                            - The Amazon Resource Name (ARN) of the secret containing the private repository credentials.
                        required: true
                        type: str
            cpu:
                description: The number of cpu units reserved for the container.
                required: false
                type: int
            memory:
                description: The amount (in MiB) of memory to present to the container.
                required: false
                type: int
            memoryReservation:
                description: The soft limit (in MiB) of memory to reserve for the container.
                required: false
                type: int
            links:
                description:
                    - Allows containers to communicate with each other without the need for port mappings.
                    - This parameter is only supported if O(network_mode=bridge).
                required: false
                type: list
                elements: str
            portMappings:
                description: The list of port mappings for the container.
                required: false
                type: list
                elements: dict
                suboptions:
                    containerPort:
                        description: The port number on the container that is bound to the user-specified or automatically assigned host port.
                        required: false
                        type: int
                    hostPort:
                        description: The port number on the container instance to reserve for your container.
                        required: false
                        type: int
                    protocol:
                        description: The protocol used for the port mapping. AWS uses V(tcp) when not set.
                        required: false
                        type: str
                        choices: ['tcp', 'udp']
            essential:
                description:
                    - If O(containers[].essential=true), and the container fails or stops for any reason, all other containers
                      that are part of the task are stopped.
                required: false
                type: bool
            entryPoint:
                description: The entry point that is passed to the container.
                required: false
                type: list
                elements: str
            command:
                description: The command that is passed to the container. If there are multiple arguments, each argument is a separated string in the array.
                required: false
                type: list
                elements: str
            environment:
                description: The environment variables to pass to a container.
                required: false
                type: list
                elements: dict
                suboptions:
                    name:
                        description: The name of the key-value pair.
                        required: false
                        type: str
                    value:
                        description: The value of the key-value pair.
                        required: false
                        type: str
            environmentFiles:
                description: A list of files containing the environment variables to pass to a container.
                required: false
                type: list
                elements: dict
                suboptions:
                    value:
                        description: The Amazon Resource Name (ARN) of the Amazon S3 object containing the environment variable file.
                        required: false
                        type: str
                    type:
                        description: The file type to use. The only supported value is V(s3).
                        required: false
                        type: str
            mountPoints:
                description: The mount points for data volumes in your container.
                required: false
                type: list
                elements: dict
                suboptions:
                    sourceVolume:
                        description: The name of the volume to mount.
                        required: false
                        type: str
                    containerPath:
                        description: The path on the container to mount the host volume at.
                        required: false
                        type: str
                    readOnly:
                        description:
                            - If this value is V(true), the container has read-only access to the volume.
                            - If this value is V(false), then the container can write to the volume.
                        required: false
                        type: bool
            volumesFrom:
                description: Data volumes to mount from another container.
                required: false
                type: list
                elements: dict
                suboptions:
                    sourceContainer:
                        description:
                            - The name of another container within the same task definition from which to mount volumes.
                        required: false
                        type: str
                    readOnly:
                        description:
                            - If this value is V(true), the container has read-only access to the volume.
                            - If this value is V(false), then the container can write to the volume.
                        required: false
                        type: bool
            linuxParameters:
                description: Linux-specific modifications that are applied to the container, such as Linux kernel capabilities.
                required: false
                type: dict
                suboptions:
                    capabilities:
                        description:
                            - The Linux capabilities for the container that are added to or dropped from the default configuration provided by Docker.
                        required: false
                        type: dict
                        suboptions:
                            add:
                                description:
                                    - The Linux capabilities for the container that have been added to the default configuration provided by Docker.
                                    - If O(launch_type=FARGATE), this parameter is not supported.
                                required: false
                                type: list
                                choices: ["ALL", "AUDIT_CONTROL", "AUDIT_WRITE", "BLOCK_SUSPEND", "CHOWN", "DAC_OVERRIDE", "DAC_READ_SEARCH", "FOWNER",
                                          "FSETID", "IPC_LOCK", "IPC_OWNER", "KILL", "LEASE", "LINUX_IMMUTABLE", "MAC_ADMIN", "MAC_OVERRIDE", "MKNOD",
                                          "NET_ADMIN", "NET_BIND_SERVICE", "NET_BROADCAST", "NET_RAW", "SETFCAP", "SETGID", "SETPCAP", "SETUID",
                                          "SYS_ADMIN", "SYS_BOOT", "SYS_CHROOT", "SYS_MODULE", "SYS_NICE", "SYS_PACCT", "SYS_PTRACE", "SYS_RAWIO",
                                          "SYS_RESOURCE", "SYS_TIME", "SYS_TTY_CONFIG", "SYSLOG", "WAKE_ALARM"]
                                elements: str
                            drop:
                                description:
                                    - The Linux capabilities for the container that have been removed from the default configuration provided by Docker.
                                required: false
                                type: list
                                choices: ["ALL", "AUDIT_CONTROL", "AUDIT_WRITE", "BLOCK_SUSPEND", "CHOWN", "DAC_OVERRIDE", "DAC_READ_SEARCH", "FOWNER",
                                          "FSETID", "IPC_LOCK", "IPC_OWNER", "KILL", "LEASE", "LINUX_IMMUTABLE", "MAC_ADMIN", "MAC_OVERRIDE", "MKNOD",
                                          "NET_ADMIN", "NET_BIND_SERVICE", "NET_BROADCAST", "NET_RAW", "SETFCAP", "SETGID", "SETPCAP", "SETUID",
                                          "SYS_ADMIN", "SYS_BOOT", "SYS_CHROOT", "SYS_MODULE", "SYS_NICE", "SYS_PACCT", "SYS_PTRACE", "SYS_RAWIO",
                                          "SYS_RESOURCE", "SYS_TIME", "SYS_TTY_CONFIG", "SYSLOG", "WAKE_ALARM"]
                                elements: str
                    devices:
                        description:
                            - Any host devices to expose to the container.
                            - If O(launch_type=FARGATE), this parameter is not supported.
                        required: false
                        type: list
                        elements: dict
                        suboptions:
                            hostPath:
                                description: The path for the device on the host container instance.
                                required: true
                                type: str
                            containerPath:
                                description: The path inside the container at which to expose the host device.
                                required: false
                                type: str
                            permissions:
                                description: The explicit permissions to provide to the container for the device.
                                required: false
                                type: list
                                elements: str
                    initProcessEnabled:
                        description: Run an init process inside the container that forwards signals and reaps processes.
                        required: false
                        type: bool
                    sharedMemorySize:
                        description:
                            - The value for the size (in MiB) of the /dev/shm volume.
                            - If O(launch_type=FARGATE), this parameter is not supported.
                        required: false
                        type: int
                    tmpfs:
                        description:
                            - The container path, mount options, and size (in MiB) of the tmpfs mount.
                            - If O(launch_type=FARGATE), this parameter is not supported.
                        required: false
                        type: list
                        elements: dict
                        suboptions:
                            containerPath:
                                description: The absolute file path where the tmpfs volume is to be mounted.
                                required: true
                                type: str
                            size:
                                description: The size (in MiB) of the tmpfs volume.
                                required: true
                                type: int
                            mountOptions:
                                description: The list of tmpfs volume mount options.
                                required: false
                                type: list
                                choices: ["defaults", "ro", "rw", "suid", "nosuid", "dev", "nodev", "exec", "noexec", "sync", "async", "dirsync",
                                          "remount", "mand", "nomand", "atime", "noatime", "diratime", "nodiratime", "bind", "rbind", "unbindable",
                                          "runbindable", "private", "rprivate", "shared", "rshared", "slave", "rslave", "relatime", "norelatime",
                                          "strictatime", "nostrictatime", "mode", "uid", "gid", "nr_inodes", "nr_blocks", "mpol"]
                                elements: str
                    maxSwap:
                        description:
                            - The total amount of swap memory (in MiB) a container can use.
                            - If O(launch_type=FARGATE), this parameter is not supported.
                        required: false
                        type: int
                    swappiness:
                        description:
                            - This allows you to tune a container's memory swappiness behavior.
                            - If O(launch_type=FARGATE), this parameter is not supported.
                        required: false
                        type: int
            secrets:
                description: The secrets to pass to the container.
                required: false
                type: list
                elements: dict
                suboptions:
                    name:
                        description: The value to set as the environment variable on the container.
                        required: true
                        type: str
                    valueFrom:
                        description:
                            - The secret to expose to the container, the ARN of a Secrets Manager secret or of a
                              Systems Manager Parameter Store parameter.
                        required: true
                        type: str
            dependsOn:
                description:
                    - The dependencies defined for container startup and shutdown.
                    - When a dependency is defined for container startup, for container shutdown it is reversed.
                required: false
                type: list
                elements: dict
                suboptions:
                    containerName:
                        description: The name of a container.
                        type: str
                        required: true
                    condition:
                        description: The dependency condition of the container.
                        type: str
                        required: true
                        choices: ["START", "COMPLETE", "SUCCESS", "HEALTHY"]
            startTimeout:
                description: Time duration (in seconds) to wait before giving up on resolving dependencies for a container.
                required: false
                type: int
            stopTimeout:
                description: Time duration (in seconds) to wait before the container is forcefully killed if it doesn't exit normally on its own.
                required: false
                type: int
            hostname:
                description:
                    - The hostname to use for your container.
                    - This parameter is not supported if O(network_mode=awsvpc).
                required: false
                type: str
            user:
                description:
                    - The user to use inside the container.
                    - This parameter is not supported for Windows containers.
                required: false
                type: str
            workingDirectory:
                description: The working directory in which to run commands inside the container.
                required: false
                type: str
            disableNetworking:
                description: When this parameter is V(true), networking is disabled within the container.
                required: false
                type: bool
            privileged:
                description: When this parameter is V(true), the container is given elevated privileges on the host container instance.
                required: false
                type: bool
            readonlyRootFilesystem:
                description: When this parameter is V(true), the container is given read-only access to its root file system.
                required: false
                type: bool
            dnsServers:
                description:
                    - A list of DNS servers that are presented to the container.
                    - This parameter is not supported for Windows containers.
                required: false
                type: list
                elements: str
            dnsSearchDomains:
                description:
                    - A list of DNS search domains that are presented to the container.
                    - This parameter is not supported for Windows containers.
                required: false
                type: list
                elements: str
            extraHosts:
                description:
                    - A list of hostnames and IP address mappings to append to the /etc/hosts file on the container.
                    - This parameter is not supported for Windows containers or tasks that use O(network_mode=awsvpc).
                required: false
                type: list
                elements: dict
                suboptions:
                    hostname:
                        description: The hostname to use in the /etc/hosts entry.
                        type: str
                        required: false
                    ipAddress:
                        description: The IP address to use in the /etc/hosts entry.
                        type: str
                        required: false
            dockerSecurityOptions:
                description:
                    - A list of strings to provide custom labels for SELinux and AppArmor multi-level security systems.
                    - This parameter is not supported for Windows containers.
                required: false
                type: list
                elements: str
            interactive:
                description:
                    - When O(containers[].interactive=true), it allows to deploy containerized applications that require stdin or a tty to be allocated.
                required: false
                type: bool
            pseudoTerminal:
                description: When this parameter is V(true), a TTY is allocated.
                required: false
                type: bool
            dockerLabels:
                description: A key/value map of labels to add to the container.
                required: false
                type: dict
            ulimits:
                description:
                    - A list of ulimits to set in the container.
                    - This parameter is not supported for Windows containers.
                required: false
                type: list
                elements: dict
                suboptions:
                    name:
                        description: The type of the ulimit.
                        type: str
                        required: false
                        choices: ['core', 'cpu', 'data', 'fsize', 'locks', 'memlock', 'msgqueue', 'nice', 'nofile', 'nproc', 'rss',
                                  'rtprio', 'rttime', 'sigpending', 'stack']
                    softLimit:
                        description: The soft limit for the ulimit type.
                        type: int
                        required: false
                    hardLimit:
                        description: The hard limit for the ulimit type.
                        type: int
                        required: false
            logConfiguration:
                description: The log configuration specification for the container.
                required: false
                type: dict
                suboptions:
                    logDriver:
                        description:
                            - The log driver to use for the container.
                            - For tasks on AWS Fargate, the supported log drivers are V(awslogs), V(splunk), and V(awsfirelens).
                            - For tasks hosted on Amazon EC2 instances, the supported log drivers are V(awslogs), V(fluentd),
                              V(gelf), V(json-file), V(journald), V(logentries), V(syslog), V(splunk), and V(awsfirelens).
                        type: str
                        required: false
                    options:
                        description: The configuration options to send to the log driver.
                        required: false
                        type: dict
                    secretOptions:
                        description: The secrets to pass to the log configuration.
                        required: false
                        type: list
                        elements: dict
                        suboptions:
                            name:
                                description: The name of the secret.
                                type: str
                                required: false
                            valueFrom:
                                description: The secret to expose to the log configuration.
                                type: str
                                required: false
            healthCheck:
                description: The health check command and associated configuration parameters for the container.
                required: false
                type: dict
                suboptions:
                    command:
                        description:
                            - A string array representing the command that the container runs to determine if it is healthy.
                            - >
                              The string array must start with CMD to run the command arguments directly,
                              or CMD-SHELL to run the command with the container's default shell.
                            - An exit code of 0 indicates success, and non-zero exit code indicates failure.
                        required: false
                        type: list
                        elements: str
                    interval:
                        description:
                            - The time period in seconds between each health check execution.
                            - You may specify between 5 and 300 seconds. The default value is 30 seconds.
                        required: false
                        type: int
                    retries:
                        description:
                            - The number of times to retry a failed health check before the container is considered unhealthy.
                            - You may specify between 1 and 10 retries. The default value is 3.
                        required: false
                        type: int
                    startPeriod:
                        description:
                            - >
                              The optional grace period to provide containers time to bootstrap
                              before failed health checks count towards the maximum number of retries.
                            - You can specify between 0 and 300 seconds. By default, the startPeriod is disabled.
                            - >
                              Note: If a health check succeeds within the startPeriod,
                              then the container is considered healthy and any subsequent failures count toward the maximum number of retries.
                        required: false
                        type: int
                    timeout:
                        description:
                            - The time period in seconds to wait for a health check to succeed before it is considered a failure.
                            - You may specify between 2 and 60 seconds. The default value is 5.
                        required: false
                        type: int
            systemControls:
                description: A list of namespaced kernel parameters to set in the container.
                required: false
                type: list
                elements: dict
                suboptions:
                    namespace:
                        description: The namespaced kernel parameter to set a C(value) for.
                        type: str
                    value:
                        description: The value for the namespaced kernel parameter that's specified in C(namespace).
                        type: str
            resourceRequirements:
                description:
                    - The type and amount of a resource to assign to a container.
                    - The only supported resources are V(GPU) and V(InferenceAccelerator).
                required: false
                type: list
                elements: dict
                suboptions:
                    value:
                        description: The value for the specified resource type.
                        type: str
                    type:
                        description: The type of resource to assign to a container.
                        type: str
                        choices: ['GPU', 'InferenceAccelerator']
            firelensConfiguration:
                description:
                    - The FireLens configuration for the container.
                    - This is used to specify and configure a log router for container logs.
                required: false
                type: dict
                suboptions:
                    type:
                        description:
                            - The log router to use. The valid values are V(fluentd) or V(fluentbit).
                        required: false
                        type: str
                        choices:
                            - fluentd
                            - fluentbit
                    options:
                        description:
                            - The options to use when configuring the log router.
                            - This field is optional and can be used to specify a custom configuration
                              file or to add additional metadata, such as the task, task definition, cluster,
                              and container instance details to the log event.
                            - If specified, the syntax to use is
                              C({"enable-ecs-log-metadata":"true|false","config-file-type:"s3|file","config-file-value":"arn:aws:s3:::mybucket/fluent.conf|filepath"}).
                            - For more information, see U(https://docs.aws.amazon.com/AmazonECS/latest/developerguide/using_firelens.html#firelens-taskdef).
                        required: false
                        type: dict
            restartPolicy:
                description:
                    - The restart policy of the container.
                    - When enabled, the container is restarted when it exits, without replacing the task.
                required: false
                type: dict
                suboptions:
                    enabled:
                        description: Whether the restart policy is enabled for the container.
                        required: true
                        type: bool
                    ignoredExitCodes:
                        description: The exit codes that do not restart the container. At most 50.
                        required: false
                        type: list
                        elements: int
                    restartAttemptPeriod:
                        description:
                            - The time, in seconds, the container must run before a restart can be attempted.
                            - Between V(60) and V(1800) seconds. AWS uses V(300) when not set.
                        required: false
                        type: int
            versionConsistency:
                description:
                    - Whether the container image tag is resolved to an image digest when the task starts.
                    - AWS uses V(enabled) when not set.
                required: false
                type: str
                choices: ["enabled", "disabled"]
            credentialSpecs:
                description:
                    - The Active Directory credential specification of the container, for gMSA authentication.
                    - At most one ARN of the credential spec file in SSM or Amazon S3, prefixed with C(credentialspec:) or C(credentialspecdomainless:).
                required: false
                type: list
                elements: str
    network_mode:
        description:
            - The Docker networking mode to use for the containers in the task.
            - Windows containers must use O(network_mode=default), which will utilize docker NAT networking.
            - Setting O(network_mode=default) for a Linux container will use V(bridge) mode.
        required: false
        default: bridge
        choices: [ 'default', 'bridge', 'host', 'none', 'awsvpc' ]
        type: str
    task_role_arn:
        description:
            - The Amazon Resource Name (ARN) of the IAM role that containers in this task can assume. All containers in this task are granted
              the permissions that are specified in this role.
        required: false
        type: str
        default: ''
    execution_role_arn:
        description:
            - The Amazon Resource Name (ARN) of the task execution role that the Amazon ECS container agent and the Docker daemon can assume.
        required: false
        type: str
        default: ''
    volumes:
        description:
            - The data volumes of the task.
            - Each volume is passed to the API as is, so it can also set C(host), C(dockerVolumeConfiguration),
              C(efsVolumeConfiguration) or C(fsxWindowsFileServerVolumeConfiguration).
        required: false
        type: list
        elements: dict
        suboptions:
            name:
                type: str
                description: The name of the volume.
                required: true
    launch_type:
        description:
            - The launch type on which to run your task.
        required: false
        type: str
        choices: ["EC2", "FARGATE"]
    cpu:
        description:
            - The number of cpu units used by the task. If O(launch_type=EC2), this field is optional and any value can be used.
            - If O(launch_type=FARGATE), this field is required and you must use one of V(256), V(512), V(1024), V(2048), V(4096).
            - Can also be given in vCPUs, for example V(0.25 vCPU). AWS returns the number of CPU units.
        required: false
        type: str
    memory:
        description:
            - The amount (in MiB) of memory used by the task. If O(launch_type=EC2), this field is optional and any value can be used.
            - If O(launch_type=FARGATE), this field is required and is limited by the CPU.
            - Can also be given in GB, for example V(1GB). AWS returns the number of MiB.
        required: false
        type: str
    placement_constraints:
        version_added: 2.1.0
        description:
            - Placement constraint objects to use for the task.
            - You can specify a maximum of 10 constraints per task.
            - Task placement constraints are not supported for tasks run on Fargate.
        required: false
        type: list
        elements: dict
        suboptions:
            type:
                description: The type of constraint.
                type: str
            expression:
                description: A cluster query language expression to apply to the constraint.
                type: str
    runtime_platform:
        version_added: 6.4.0
        description:
            - The operating system and CPU architecture of the task.
            - When not set, no runtime platform is sent and AWS applies its own default.
            - Before release 13.0.0, this option defaulted to C(operatingSystemFamily=LINUX) and C(cpuArchitecture=X86_64).
        required: false
        type: dict
        suboptions:
            cpuArchitecture:
                description: The CPU architecture of the task.
                type: str
                required: false
                choices: ['X86_64', 'ARM64']
            operatingSystemFamily:
                description: The operating system family of the task.
                type: str
                required: false
                choices:
                    - LINUX
                    - WINDOWS_SERVER_2016_FULL
                    - WINDOWS_SERVER_2019_FULL
                    - WINDOWS_SERVER_2019_CORE
                    - WINDOWS_SERVER_2004_CORE
                    - WINDOWS_SERVER_20H2_CORE
                    - WINDOWS_SERVER_2022_FULL
                    - WINDOWS_SERVER_2022_CORE
                    - WINDOWS_SERVER_2025_FULL
                    - WINDOWS_SERVER_2025_CORE
    delete:
        version_added: 13.0.0
        description:
            - Whether O(state=absent) also deletes the task definitions, instead of only deregistering them.
            - Deregistered task definitions are V(INACTIVE) and are deleted, so they move to V(DELETE_IN_PROGRESS).
              They stay V(DELETE_IN_PROGRESS) until no task or service uses them any more, and then disappear.
            - Can only be used with O(state=absent).
        required: false
        type: bool
        default: false
    wait:
        version_added: 13.0.0
        description:
            - Whether to wait for deleted task definitions to disappear, with O(state=absent).
            - This can take a long time, even when no task or service uses the task definition.
        required: false
        type: bool
        default: false
    wait_timeout:
        version_added: 13.0.0
        description:
            - How long to wait, in seconds, when O(wait=true).
        required: false
        type: int
        default: 600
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

- name: Create a task definition with two containers sharing a volume
  community.aws.ecs_taskdefinition:
    family: "test-cluster-taskdef"
    containers:
      - name: "simple-app"
        cpu: 10
        essential: true
        image: "httpd:2.4"
        memory: 300
        mountPoints:
          - containerPath: "/usr/local/apache2/htdocs"
            sourceVolume: "my-vol"
        portMappings:
          - containerPort: 80
            hostPort: 80
        logConfiguration:
          logDriver: "awslogs"
          options:
            awslogs-group: "/ecs/test-cluster-taskdef"
            awslogs-region: "us-west-2"
            awslogs-stream-prefix: "ecs"
      - name: "busybox"
        command:
          - >
            /bin/sh -c "while true; do echo '<html><head><title>Amazon ECS Sample App</title></head><body><div><h1>Amazon ECS Sample App</h1>
            <h2>Congratulations!</h2>
            <p>Your application is now running on a container in Amazon ECS.</p>' > top; /bin/date > date ; echo '</div></body></html>' > bottom;
            cat top date bottom > /usr/local/apache2/htdocs/index.html ; sleep 1; done"
        cpu: 10
        entryPoint:
          - "sh"
          - "-c"
        essential: false
        image: "busybox"
        memory: 200
        volumesFrom:
          - sourceContainer: "simple-app"
    volumes:
      - name: "my-vol"
    state: present
  register: task_output

- name: Create a task definition
  community.aws.ecs_taskdefinition:
    family: "nginx"
    containers:
      - name: "nginx"
        essential: true
        image: "nginx"
        portMappings:
          - containerPort: 8080
            hostPort: 8080
        cpu: 512
        memory: 1024
    state: present

- name: Create a Fargate task definition
  community.aws.ecs_taskdefinition:
    family: "nginx"
    containers:
      - name: "nginx"
        essential: true
        image: "nginx"
        portMappings:
          - containerPort: 8080
            hostPort: 8080
    launch_type: "FARGATE"
    cpu: "512"
    memory: "1024"
    network_mode: "awsvpc"
    runtime_platform:
      cpuArchitecture: "ARM64"
      operatingSystemFamily: "LINUX"
    state: present

- name: Create a task definition with a container dependency
  community.aws.ecs_taskdefinition:
    family: "nginx"
    containers:
      - name: "nginx"
        essential: true
        image: "nginx"
        portMappings:
          - containerPort: 8080
            hostPort: 8080
        cpu: 512
        memory: 1024
        dependsOn:
          - containerName: "simple-app"
            condition: "START"

- name: Create a task definition with environment variables and secrets
  community.aws.ecs_taskdefinition:
    family: "nginx"
    containers:
      - name: "nginx"
        essential: true
        image: "nginx"
        environment:
          - name: "PORT"
            value: "8080"
        secrets:
          # For variables stored in Secrets Manager
          - name: "NGINX_HOST"
            valueFrom: "arn:aws:secretsmanager:us-west-2:123456789012:secret:nginx/NGINX_HOST"
          # For variables stored in Parameter Store
          - name: "API_KEY"
            valueFrom: "arn:aws:ssm:us-west-2:123456789012:parameter/nginx/API_KEY"
    execution_role_arn: "arn:aws:iam::123456789012:role/ecsTaskExecutionRole"
    launch_type: "FARGATE"
    cpu: "512"
    memory: "1GB"
    network_mode: "awsvpc"
    state: present

- name: Create a task definition with a health check
  community.aws.ecs_taskdefinition:
    family: "nginx"
    containers:
      - name: "nginx"
        essential: true
        image: "nginx"
        portMappings:
          - containerPort: 8080
            hostPort: 8080
        cpu: 512
        memory: 1024
        healthCheck:
          command:
            - "CMD-SHELL"
            - "/app/healthcheck.py"
          interval: 60
          retries: 3
          startPeriod: 15
          timeout: 15
    state: present

- name: Create a tagged task definition
  community.aws.ecs_taskdefinition:
    family: "nginx"
    containers:
      - name: "nginx"
        image: "nginx"
        memory: 128
    tags:
      Environment: "production"
    state: present

- name: Deregister a revision
  community.aws.ecs_taskdefinition:
    family: "nginx"
    revision: 3
    state: absent

- name: Delete every revision of a family and wait until they are gone
  community.aws.ecs_taskdefinition:
    family: "nginx"
    state: absent
    delete: true
    wait: true
    wait_timeout: 1800
"""

RETURN = r"""
taskdefinition:
    description:
        - The task definition.
        - When O(state=present), the matching revision or the newly registered one.
          In check mode, when a revision would be registered, only the requested values.
        - When O(state=absent) and O(arn) or O(revision) is set, the task definition as returned by the last change,
          or as found when nothing changed.
        - V({}) when the task definition does not exist, or when O(state=absent) and only O(family) is set.
    returned: always
    type: dict
    contains:
        taskDefinitionArn:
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
        containerDefinitions:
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
                repositoryCredentials:
                    description: "The private repository authentication credentials."
                    returned: when set
                    type: dict
                    sample: {"credentialsParameter": "arn:aws:secretsmanager:us-east-1:123456789012:secret:registry"}
                cpu:
                    description: "The number of CPU units reserved for the container."
                    type: int
                    sample: 0
                memory:
                    description: "The hard limit (in MiB) of memory for the container."
                    returned: when set
                    type: int
                    sample: 512
                memoryReservation:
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
                portMappings:
                    description: "The port mappings of the container."
                    type: list
                    elements: dict
                    sample: [{"containerPort": 80, "hostPort": 80, "protocol": "tcp"}]
                essential:
                    description: "Whether the task stops when this container stops."
                    type: bool
                    sample: true
                restartPolicy:
                    description: "The restart policy of the container."
                    returned: when set
                    type: dict
                    sample: {"enabled": true}
                entryPoint:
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
                environmentFiles:
                    description: "The files containing environment variables passed to the container."
                    returned: when set
                    type: list
                    elements: dict
                    sample: [{"type": "s3", "value": "arn:aws:s3:::my-bucket/app.env"}]
                mountPoints:
                    description: "The mount points for data volumes in the container."
                    type: list
                    elements: dict
                    sample: [{"sourceVolume": "my-vol", "containerPath": "/data"}]
                volumesFrom:
                    description: "The data volumes mounted from other containers."
                    type: list
                    elements: dict
                    sample: [{"sourceContainer": "app", "readOnly": false}]
                linuxParameters:
                    description: "The Linux-specific modifications applied to the container."
                    returned: when set
                    type: dict
                    sample: {"initProcessEnabled": true}
                secrets:
                    description: "The secrets passed to the container."
                    returned: when set
                    type: list
                    elements: dict
                    sample: [{"name": "API_KEY", "valueFrom": "arn:aws:ssm:us-east-1:123456789012:parameter/api_key"}]
                dependsOn:
                    description: "The dependencies of the container for startup and shutdown."
                    returned: when set
                    type: list
                    elements: dict
                    sample: [{"containerName": "app", "condition": "START"}]
                startTimeout:
                    description: "The time (in seconds) to wait for the dependencies of the container to resolve."
                    returned: when set
                    type: int
                    sample: 30
                stopTimeout:
                    description: "The time (in seconds) to wait before the container is killed if it does not exit on its own."
                    returned: when set
                    type: int
                    sample: 30
                versionConsistency:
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
                workingDirectory:
                    description: "The working directory of the container."
                    returned: when set
                    type: str
                    sample: "/app"
                disableNetworking:
                    description: "Whether networking is disabled within the container."
                    returned: when set
                    type: bool
                    sample: false
                privileged:
                    description: "Whether the container has elevated privileges on the host."
                    returned: when set
                    type: bool
                    sample: false
                readonlyRootFilesystem:
                    description: "Whether the root file system of the container is read-only."
                    returned: when set
                    type: bool
                    sample: false
                dnsServers:
                    description: "The DNS servers presented to the container."
                    returned: when set
                    type: list
                    elements: str
                    sample: ["10.0.0.2"]
                dnsSearchDomains:
                    description: "The DNS search domains presented to the container."
                    returned: when set
                    type: list
                    elements: str
                    sample: ["example.com"]
                extraHosts:
                    description: "The hostnames and IP addresses appended to C(/etc/hosts) in the container."
                    returned: when set
                    type: list
                    elements: dict
                    sample: [{"hostname": "db", "ipAddress": "10.0.0.10"}]
                dockerSecurityOptions:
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
                pseudoTerminal:
                    description: "Whether a TTY is allocated for the container."
                    returned: when set
                    type: bool
                    sample: false
                dockerLabels:
                    description: "The Docker labels of the container. Keys are returned as set."
                    returned: when set
                    type: dict
                    sample: {"com.example.team": "platform"}
                ulimits:
                    description: "The ulimits set in the container."
                    returned: when set
                    type: list
                    elements: dict
                    sample: [{"name": "nofile", "softLimit": 1024, "hardLimit": 2048}]
                logConfiguration:
                    description: "The log configuration of the container. The keys of C(options) are returned as set."
                    returned: when set
                    type: dict
                    sample: {"logDriver": "awslogs", "options": {"awslogs-group": "/ecs/app"}}
                healthCheck:
                    description: "The health check of the container, including the defaults applied by AWS."
                    returned: when set
                    type: dict
                    sample: {"command": ["CMD-SHELL", "true"], "interval": 30, "timeout": 5, "retries": 3}
                systemControls:
                    description: "The namespaced kernel parameters set in the container."
                    type: list
                    elements: dict
                    sample: [{"namespace": "net.core.somaxconn", "value": "1024"}]
                resourceRequirements:
                    description: "The type and amount of resources assigned to the container."
                    returned: when set
                    type: list
                    elements: dict
                    sample: [{"type": "GPU", "value": "1"}]
                firelensConfiguration:
                    description: "The FireLens configuration of the container. The keys of C(options) are returned as set."
                    returned: when set
                    type: dict
                    sample: {"type": "fluentbit", "options": {"enable-ecs-log-metadata": "true"}}
                credentialSpecs:
                    description: "The Active Directory credential specifications of the container."
                    returned: when set
                    type: list
                    elements: str
                    sample: ["credentialspec:arn:aws:s3:::my-bucket/spec.json"]
        taskRoleArn:
            description: "The ARN of the IAM role that the containers of the task can assume."
            returned: when set
            type: str
            sample: "arn:aws:iam::123456789012:role/ecs-task"
        executionRoleArn:
            description: "The ARN of the task execution role."
            returned: when set
            type: str
            sample: "arn:aws:iam::123456789012:role/ecs-task-execution"
        networkMode:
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
        requiresAttributes:
            description: "The container instance attributes required by the task."
            returned: when the task requires attributes
            type: list
            elements: dict
            sample: [{"name": "com.amazonaws.ecs.capability.docker-remote-api.1.18"}]
        placementConstraints:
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
        requiresCompatibilities:
            description: "The launch types the task definition was validated against."
            returned: when set
            type: list
            elements: str
            sample: ["FARGATE"]
        runtimePlatform:
            description: "The operating system and CPU architecture of the task."
            returned: when set
            type: dict
            sample: {"cpuArchitecture": "X86_64", "operatingSystemFamily": "LINUX"}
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
        inferenceAccelerators:
            description: "The Elastic Inference accelerators of the task."
            returned: when set
            type: list
            elements: dict
            sample: []
        pidMode:
            description: "The process namespace of the containers."
            returned: when set
            type: str
            sample: "task"
        ipcMode:
            description: "The IPC resource namespace of the containers."
            returned: when set
            type: str
            sample: "task"
        proxyConfiguration:
            description: "The App Mesh proxy configuration of the task."
            returned: when set
            type: dict
            sample: {"type": "APPMESH", "containerName": "envoy"}
        ephemeralStorage:
            description: "The amount of ephemeral storage allocated for the task."
            returned: when set
            type: dict
            sample: {"sizeInGiB": 21}
        enableFaultInjection:
            description: "Whether fault injection is enabled for the task."
            returned: when set
            type: bool
            sample: false
        registeredAt:
            description: "When the task definition was registered."
            returned: always
            type: str
            sample: "2026-12-24T10:00:00+00:00"
        registeredBy:
            description: "The principal that registered the task definition."
            returned: always
            type: str
            sample: "arn:aws:iam::123456789012:user/admin"
        deregisteredAt:
            description: "When the task definition was deregistered."
            returned: when the task definition is not V(ACTIVE)
            type: str
            sample: "2026-12-24T11:00:00+00:00"
        deleteRequestedAt:
            description: "When the deletion of the task definition was requested."
            returned: when the task definition is V(DELETE_IN_PROGRESS)
            type: str
            sample: "2026-12-24T11:00:00+00:00"
        tags:
            description: "The tags of the task definition."
            returned: always
            type: dict
            sample: {"Environment": "production"}
            version_added: 13.0.0
taskdefinitions:
    description:
        - The task definitions deregistered or deleted when O(state=absent) and only O(family) is set,
          with the same keys as RV(taskdefinition).
        - In check mode, only their C(taskDefinitionArn).
    returned: when state=absent and only family is set
    type: list
    elements: dict
    sample:
        - taskDefinitionArn: "arn:aws:ecs:us-east-1:123456789012:task-definition/nginx:1"
          family: "nginx"
          revision: 1
          status: "INACTIVE"
    version_added: 13.0.0
msg:
    description: A description of what was done or, in check mode, of what would have been done.
    returned: always
    type: str
    sample: "Registered task definition nginx:3."
    version_added: 13.0.0
"""

import re
import time
from copy import deepcopy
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
from ansible_collections.amazon.aws.plugins.module_utils.transformation import scrub_none_parameters
from ansible_collections.amazon.aws.plugins.module_utils.waiter import custom_waiter_config

from ansible_collections.community.aws.plugins.module_utils.ecs import delete_task_definitions
from ansible_collections.community.aws.plugins.module_utils.ecs import deregister_task_definition
from ansible_collections.community.aws.plugins.module_utils.ecs import ensure_ecs_tags
from ansible_collections.community.aws.plugins.module_utils.ecs import get_ecs_waiter
from ansible_collections.community.aws.plugins.module_utils.ecs import get_task_definition
from ansible_collections.community.aws.plugins.module_utils.ecs import list_task_definition_arns
from ansible_collections.community.aws.plugins.module_utils.ecs import register_task_definition
from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule

DELETE_BATCH_SIZE = 10
HEALTH_CHECK_DEFAULTS = dict(interval=30, timeout=5, retries=3)
FARGATE_UNSUPPORTED_LINUX_PARAMETERS = ("devices", "maxSwap", "sharedMemorySize", "tmpfs")
AWSVPC_UNSUPPORTED_CONTAINER_PARAMETERS = dict(
    links="links parameter is not supported if network mode is awsvpc.",
    hostname="hostname parameter is not supported when the awsvpc network mode is used.",
    extraHosts="extraHosts parameter is not supported when the awsvpc network mode is used.",
)


def _fail(module, msg: str, **result: Any) -> None:
    result.setdefault("changed", False)
    result.setdefault("taskdefinition", {})
    module.fail_json(msg=msg, **result)


def _summarise(module, verbs: List[str], subject: str) -> str:
    if not verbs:
        return f"No changes needed for {subject}."
    text = f"{' and '.join(verbs)} {subject}"
    if module.check_mode:
        return f"Check mode: would have {text}."
    return f"{text[0].upper()}{text[1:]}."


def _revision_name(task_definition: Dict[str, Any]) -> str:
    return f"{task_definition['family']}:{task_definition['revision']}"


# Validation


def _validate_linux_parameters(module, linux_parameters: Dict[str, Any], launch_type: Optional[str]) -> None:
    if launch_type == "FARGATE":
        for parameter in FARGATE_UNSUPPORTED_LINUX_PARAMETERS:
            if parameter in linux_parameters:
                _fail(module, f"{parameter} parameter is not supported with the FARGATE launch type.")
    if "maxSwap" in linux_parameters and int(linux_parameters["maxSwap"]) < 0:
        _fail(module, "Accepted values for maxSwap are 0 or any positive integer.")
    if "swappiness" in linux_parameters and not 0 <= int(linux_parameters["swappiness"]) <= 100:
        _fail(module, "Accepted values for swappiness are whole numbers between 0 and 100.")


def _validate_container(module, container: Dict[str, Any], network_mode: str, launch_type: Optional[str]) -> None:
    if network_mode == "awsvpc":
        for parameter, msg in AWSVPC_UNSUPPORTED_CONTAINER_PARAMETERS.items():
            if container.get(parameter):
                _fail(module, msg)
        for port_mapping in container.get("portMappings") or []:
            host_port = port_mapping.get("hostPort")
            if host_port is not None and int(host_port) != int(port_mapping.get("containerPort") or -1):
                _fail(
                    module,
                    "In awsvpc network mode, host port must be set to the same as container port or not be set",
                )
    for environment_file in container.get("environmentFiles") or []:
        if environment_file.get("type") != "s3":
            _fail(module, "The only supported value for environmentFiles is s3.")
    _validate_linux_parameters(module, container.get("linuxParameters") or {}, launch_type)


def _validate_present_params(module) -> None:
    if not module.params["containers"]:
        _fail(module, "To use task definitions, a list of containers must be specified")

    network_mode = module.params["network_mode"]
    launch_type = module.params["launch_type"]
    if launch_type == "FARGATE":
        if network_mode != "awsvpc":
            _fail(module, "To use FARGATE launch type, network_mode must be awsvpc")
        if module.params["placement_constraints"]:
            _fail(module, "Task placement constraints are not supported for tasks run on Fargate")

    for container in module.params["containers"]:
        _validate_container(module, container, network_mode, launch_type)


# Normalisation and comparison


def _to_int(mapping: Dict[str, Any], keys) -> None:
    for key in keys:
        if mapping.get(key) is not None:
            mapping[key] = int(mapping[key])


def normalise_containers(containers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Returns a copy of the container definitions with the numbers the API expects as integers."""
    result = deepcopy(containers)
    for container in result:
        _to_int(container, ("cpu", "memory", "memoryReservation", "startTimeout", "stopTimeout"))
        for port_mapping in container.get("portMappings") or []:
            _to_int(port_mapping, ("hostPort", "containerPort"))
        linux_parameters = container.get("linuxParameters") or {}
        _to_int(linux_parameters, ("maxSwap", "swappiness", "sharedMemorySize"))
        for tmpfs in linux_parameters.get("tmpfs") or []:
            _to_int(tmpfs, ("size",))
        for ulimit in container.get("ulimits") or []:
            _to_int(ulimit, ("softLimit", "hardLimit"))
    return result


def with_api_defaults(containers: List[Dict[str, Any]], network_mode: str) -> List[Dict[str, Any]]:
    """Returns a copy of the container definitions with the defaults AWS fills in when they are not set."""
    result = deepcopy(containers)
    for container in result:
        if container.get("essential") is None:
            container["essential"] = True
        for port_mapping in container.get("portMappings") or []:
            if not port_mapping.get("protocol"):
                port_mapping["protocol"] = "tcp"
            if port_mapping.get("hostPort") is None and port_mapping.get("containerPort") is not None:
                same_port = network_mode in ("awsvpc", "host")
                port_mapping["hostPort"] = port_mapping["containerPort"] if same_port else 0
        health_check = container.get("healthCheck")
        if health_check:
            for key, value in HEALTH_CHECK_DEFAULTS.items():
                if health_check.get(key) is None:
                    health_check[key] = value
    return result


def values_match(requested: Any, existing: Any) -> bool:
    """Whether an existing value satisfies the requested one.

    Dicts must have the same non-empty values. Lists of dicts are compared ignoring their order, other lists in
    order. A value that is not set (None, empty, zero or false) matches a value that is not set.
    """
    if isinstance(requested, dict):
        if not isinstance(existing, dict):
            return not requested and not existing
        if not all(values_match(value, existing.get(key)) for key, value in requested.items()):
            return False
        return all(not value for key, value in existing.items() if key not in requested)
    if isinstance(requested, list):
        return _lists_match(requested, list(existing or []))
    if not requested:
        return not existing
    return requested == existing


def _lists_match(requested: List[Any], existing: List[Any]) -> bool:
    if len(requested) != len(existing):
        return False
    if not all(isinstance(item, dict) for item in requested):
        return requested == existing
    for item in requested:
        index = next((i for i, candidate in enumerate(existing) if values_match(item, candidate)), None)
        if index is None:
            return False
        existing.pop(index)
    return True


def normalise_size(value: Optional[str], unit: str) -> Optional[str]:
    """Converts a task size given in vCPU or GB to the number of units AWS returns, '1 vCPU' -> '1024'."""
    if value is None:
        return None
    match = re.fullmatch(rf"\s*(\d+(?:\.\d+)?)\s*{unit}\s*", str(value), flags=re.IGNORECASE)
    if match:
        return str(int(float(match.group(1)) * 1024))
    return str(value).strip()


def role_matches(requested: Optional[str], existing: Optional[str]) -> bool:
    """AWS stores a role given by name as its ARN."""
    if not requested:
        return not existing
    if requested == existing:
        return True
    return not requested.startswith("arn:") and (existing or "").endswith(f":role/{requested}")


def _scrubbed_list(items: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    return [scrub_none_parameters(item) for item in items or []]


def task_definition_matches(module, containers: List[Dict[str, Any]], existing: Dict[str, Any]) -> bool:
    """Whether an existing revision has every property requested. Tags are not compared."""
    params = module.params
    network_mode = None if params["network_mode"] == "default" else params["network_mode"]
    compatibilities = [params["launch_type"]] if params["launch_type"] else []
    return all(
        (
            existing.get("status") == "ACTIVE",
            role_matches(params["task_role_arn"], existing.get("taskRoleArn")),
            role_matches(params["execution_role_arn"], existing.get("executionRoleArn")),
            network_mode == existing.get("networkMode"),
            sorted(compatibilities) == sorted(existing.get("requiresCompatibilities") or []),
            normalise_size(params["cpu"], "vCPU") == existing.get("cpu"),
            normalise_size(params["memory"], "GB") == existing.get("memory"),
            values_match(_scrubbed_list(params["placement_constraints"]), existing.get("placementConstraints")),
            values_match(scrub_none_parameters(params["runtime_platform"] or {}), existing.get("runtimePlatform")),
            values_match(params["volumes"] or [], existing.get("volumes")),
            values_match(with_api_defaults(containers, params["network_mode"]), existing.get("containerDefinitions")),
        )
    )


# Lookup


def _task_definition_status_check(module, task_definition: Dict[str, Any]) -> None:
    """Fails early when a pinned revision exists but cannot be used for state=present."""
    status = task_definition.get("status")
    if status != "ACTIVE":
        _fail(
            module,
            f"A task in family '{task_definition['family']}' already exists for revision "
            f"{task_definition['revision']}, but it is {status}",
            taskdefinition=task_definition,
        )


def family_revisions(client, family: str) -> List[int]:
    """The revision numbers of the family that still exist, whatever their status."""
    arns = []
    for status in ("ACTIVE", "INACTIVE", "DELETE_IN_PROGRESS"):
        arns.extend(list_task_definition_arns(client, family, status))
    return sorted(int(arn.rsplit(":", 1)[1]) for arn in arns)


def _find_pinned_revision(client, module) -> Optional[Dict[str, Any]]:
    family = module.params["family"]
    revision = module.params["revision"]
    existing = get_task_definition(client, f"{family}:{revision}")
    if existing:
        _task_definition_status_check(module, existing)
        return existing

    revisions = family_revisions(client, family)
    expected = revisions[-1] + 1 if revisions else 1
    if revision != expected:
        _fail(module, f"You have specified a revision of {revision} but a created revision would be {expected}")
    return None


def _find_matching_revision(client, module, containers: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The newest ACTIVE revision of the family that has every property requested."""
    for arn in list_task_definition_arns(client, module.params["family"], "ACTIVE", sort="DESC"):
        existing = get_task_definition(client, arn)
        if existing and task_definition_matches(module, containers, existing):
            return existing
    return None


# state=present


def _register_params(module, containers: List[Dict[str, Any]]) -> Dict[str, Any]:
    params = dict(family=module.params["family"], containerDefinitions=containers)
    optional = dict(
        taskRoleArn=module.params["task_role_arn"],
        executionRoleArn=module.params["execution_role_arn"],
        cpu=module.params["cpu"],
        memory=module.params["memory"],
        volumes=module.params["volumes"],
        placementConstraints=_scrubbed_list(module.params["placement_constraints"]),
        runtimePlatform=scrub_none_parameters(module.params["runtime_platform"] or {}),
    )
    params.update({key: value for key, value in optional.items() if value})
    if module.params["network_mode"] != "default":
        params["networkMode"] = module.params["network_mode"]
    if module.params["launch_type"]:
        params["requiresCompatibilities"] = [module.params["launch_type"]]
    return params


def _register(client, module, containers: List[Dict[str, Any]]) -> Dict[str, Any]:
    params = _register_params(module, containers)
    tags = module.params["tags"] or {}
    if module.check_mode:
        return dict(params, tags=tags)
    if tags:
        params["tags"] = ansible_dict_to_boto3_tag_list(tags, "key", "value")
    task_definition = register_task_definition(client, **params)
    revision = module.params["revision"]
    if revision and task_definition["revision"] != revision:
        module.warn(f"Requested revision {revision}, but AWS registered revision {task_definition['revision']}.")
    return task_definition


def ensure_present(client, module) -> None:
    _validate_present_params(module)
    family = module.params["family"]
    containers = normalise_containers(module.params["containers"])

    if module.params["revision"]:
        existing = _find_pinned_revision(client, module)
    elif not module.params["force_create"]:
        existing = _find_matching_revision(client, module, containers)
    else:
        existing = None

    if existing and not module.params["force_create"]:
        changed, existing["tags"] = ensure_ecs_tags(
            client,
            existing["taskDefinitionArn"],
            existing.get("tags", {}),
            module.params["tags"],
            module.params["purge_tags"],
            module.check_mode,
        )
        verbs = ["updated the tags of"] if changed else []
        msg = _summarise(module, verbs, f"task definition {_revision_name(existing)}")
        module.exit_json(changed=changed, msg=msg, taskdefinition=existing)

    task_definition = _register(client, module, containers)
    subject = f"task definition {_revision_name(task_definition) if 'revision' in task_definition else family}"
    module.exit_json(changed=True, msg=_summarise(module, ["registered"], subject), taskdefinition=task_definition)


# state=absent


def _wait_for_deletion(client, module, arns: List[str], **result: Any) -> None:
    if not module.params["wait"] or module.check_mode or not arns:
        return
    waiter = get_ecs_waiter(client, "task_definition_deleted")
    deadline = time.monotonic() + module.params["wait_timeout"]
    for arn in arns:
        timeout = max(int(deadline - time.monotonic()), 1)
        try:
            waiter.wait(taskDefinition=arn, WaiterConfig=custom_waiter_config(timeout=timeout, default_pause=15))
        except botocore.exceptions.WaiterError as e:
            if "Max attempts exceeded" in str(e):
                msg = (
                    f"Timeout waiting for task definition {arn} to be deleted. A task definition stays"
                    " DELETE_IN_PROGRESS while tasks or services still use it."
                )
            else:
                msg = f"Failed waiting for task definition {arn} to be deleted: {e}"
            _fail(module, msg, **result)
        if get_task_definition(client, arn) is not None:
            _fail(module, f"Task definition {arn} still exists after waiting for its deletion.", **result)


def _delete(client, module, arns: List[str]) -> List[Dict[str, Any]]:
    deleted = []
    for start in range(0, len(arns), DELETE_BATCH_SIZE):
        response = delete_task_definitions(client, arns[start : start + DELETE_BATCH_SIZE])
        deleted.extend(response.get("taskDefinitions", []))
        failures = response.get("failures") or []
        if failures:
            details = "; ".join(f"{failure.get('arn')}: {failure.get('reason')}" for failure in failures)
            _fail(module, f"Failed to delete task definitions: {details}", changed=True, taskdefinitions=deleted)
    return deleted


def _remove_revision(client, module) -> None:
    identifier = module.params["arn"] or f"{module.params['family']}:{module.params['revision']}"
    task_definition = get_task_definition(client, identifier)
    if task_definition is None:
        module.exit_json(changed=False, msg=f"Task definition {identifier} does not exist.", taskdefinition={})

    arn = task_definition["taskDefinitionArn"]
    name = _revision_name(task_definition)
    status = task_definition["status"]
    if status == "DELETE_IN_PROGRESS":
        _wait_for_deletion(client, module, [arn], taskdefinition=task_definition)
        module.exit_json(
            changed=False, msg=f"Task definition {name} is already being deleted.", taskdefinition=task_definition
        )

    verbs = []
    tags = task_definition.get("tags", {})
    if status == "ACTIVE":
        verbs.append("deregistered")
        if not module.check_mode:
            task_definition = dict(deregister_task_definition(client, arn), tags=tags)
    if module.params["delete"]:
        verbs.append("deleted")
        if not module.check_mode:
            task_definition = dict(_delete(client, module, [arn])[0], tags=tags)
            _wait_for_deletion(client, module, [arn], changed=True, taskdefinition=task_definition)

    if not verbs:
        msg = f"Task definition {name} is already {status}."
    else:
        msg = _summarise(module, verbs, f"task definition {name}")
    module.exit_json(changed=bool(verbs), msg=msg, taskdefinition=task_definition)


def _remove_family(client, module) -> None:
    family = module.params["family"]
    delete = module.params["delete"]
    active = list_task_definition_arns(client, family, "ACTIVE")
    to_delete = active + list_task_definition_arns(client, family, "INACTIVE") if delete else []
    in_progress = list_task_definition_arns(client, family, "DELETE_IN_PROGRESS") if module.params["wait"] else []

    verbs = []
    if active:
        verbs.append(f"deregistered {len(active)}")
    if to_delete:
        verbs.append(f"deleted {len(to_delete)}")
    subject = f"revision(s) of task definition family {family}"

    if module.check_mode:
        affected = [dict(taskDefinitionArn=arn) for arn in dict.fromkeys(active + to_delete)]
        msg = (
            _summarise(module, verbs, subject)
            if verbs
            else f"No revisions of task definition family {family} to remove."
        )
        module.exit_json(changed=bool(verbs), msg=msg, taskdefinition={}, taskdefinitions=affected)

    affected = [deregister_task_definition(client, arn) for arn in active]
    if to_delete:
        affected = _delete(client, module, to_delete)
    _wait_for_deletion(client, module, to_delete + in_progress, changed=bool(verbs), taskdefinitions=affected)

    if not verbs:
        msg = f"No revisions of task definition family {family} to remove."
    else:
        msg = _summarise(module, verbs, subject)
    module.exit_json(changed=bool(verbs), msg=msg, taskdefinition={}, taskdefinitions=affected)


def ensure_absent(client, module) -> None:
    if module.params["arn"] or module.params["revision"]:
        _remove_revision(client, module)
    else:
        _remove_family(client, module)


def main() -> None:
    argument_spec = dict(
        state=dict(type="str", default="present", choices=["present", "absent"]),
        arn=dict(type="str"),
        family=dict(type="str", aliases=["name"]),
        revision=dict(type="int"),
        force_create=dict(type="bool", default=False),
        containers=dict(type="list", elements="dict"),
        network_mode=dict(type="str", default="bridge", choices=["default", "bridge", "host", "none", "awsvpc"]),
        task_role_arn=dict(type="str", default=""),
        execution_role_arn=dict(type="str", default=""),
        volumes=dict(type="list", elements="dict"),
        launch_type=dict(type="str", choices=["EC2", "FARGATE"]),
        cpu=dict(type="str"),
        memory=dict(type="str"),
        placement_constraints=dict(
            type="list",
            elements="dict",
            options=dict(type=dict(type="str"), expression=dict(type="str")),
        ),
        runtime_platform=dict(
            type="dict",
            options=dict(
                cpuArchitecture=dict(type="str", choices=["X86_64", "ARM64"]),
                operatingSystemFamily=dict(
                    type="str",
                    choices=[
                        "LINUX",
                        "WINDOWS_SERVER_2016_FULL",
                        "WINDOWS_SERVER_2019_FULL",
                        "WINDOWS_SERVER_2019_CORE",
                        "WINDOWS_SERVER_2004_CORE",
                        "WINDOWS_SERVER_20H2_CORE",
                        "WINDOWS_SERVER_2022_FULL",
                        "WINDOWS_SERVER_2022_CORE",
                        "WINDOWS_SERVER_2025_FULL",
                        "WINDOWS_SERVER_2025_CORE",
                    ],
                ),
            ),
        ),
        tags=dict(type="dict", aliases=["resource_tags"]),
        purge_tags=dict(type="bool", default=True),
        delete=dict(type="bool", default=False),
        wait=dict(type="bool", default=False),
        wait_timeout=dict(type="int", default=600),
    )

    module = AnsibleAWSModule(
        argument_spec=argument_spec,
        supports_check_mode=True,
        required_if=[
            ("launch_type", "FARGATE", ["cpu", "memory"]),
            ("state", "present", ["family", "containers"]),
            ("state", "absent", ["arn", "family"], True),
        ],
    )

    if module.params["delete"] and module.params["state"] == "present":
        _fail(module, "delete=true can only be used with state=absent.")

    try:
        client = module.client("ecs")
        if module.params["state"] == "present":
            ensure_present(client, module)
        else:
            ensure_absent(client, module)
    except (botocore.exceptions.ClientError, botocore.exceptions.BotoCoreError) as e:
        module.fail_json_aws(e, msg="Failed to connect to AWS.")
    except AnsibleAWSError as e:
        module.fail_json_aws_error(e)


if __name__ == "__main__":
    main()
