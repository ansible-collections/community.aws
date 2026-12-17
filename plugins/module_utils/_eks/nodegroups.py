# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import annotations

import typing

if typing.TYPE_CHECKING:
    from typing import Any
    from typing import Dict
    from typing import Optional

from ansible_collections.amazon.aws.plugins.module_utils.retries import AWSRetry

from .common import EKSErrorHandler


@EKSErrorHandler.list_error_handler("describe node group {nodegroup_name} in cluster {cluster_name}")
@AWSRetry.jittered_backoff()
def describe_nodegroup(client, cluster_name: str, nodegroup_name: str) -> Optional[Dict[str, Any]]:
    return client.describe_nodegroup(clusterName=cluster_name, nodegroupName=nodegroup_name)["nodegroup"]


@EKSErrorHandler.common_error_handler("create node group {nodegroup_name} in cluster {cluster_name}")
def create_nodegroup(client, cluster_name: str, nodegroup_name: str, **params: Any) -> Dict[str, Any]:
    return client.create_nodegroup(clusterName=cluster_name, nodegroupName=nodegroup_name, **params)["nodegroup"]


@EKSErrorHandler.common_error_handler("update node group {nodegroup_name} configuration in cluster {cluster_name}")
def update_nodegroup_config(client, cluster_name: str, nodegroup_name: str, **params: Any) -> Dict[str, Any]:
    return client.update_nodegroup_config(clusterName=cluster_name, nodegroupName=nodegroup_name, **params)["update"]


@EKSErrorHandler.common_error_handler("update node group {nodegroup_name} version in cluster {cluster_name}")
def update_nodegroup_version(client, cluster_name: str, nodegroup_name: str, **params: Any) -> Dict[str, Any]:
    return client.update_nodegroup_version(clusterName=cluster_name, nodegroupName=nodegroup_name, **params)["update"]


@EKSErrorHandler.common_error_handler("describe update {update_id} of node group {nodegroup_name}")
@AWSRetry.jittered_backoff()
def describe_nodegroup_update(client, cluster_name: str, nodegroup_name: str, update_id: str) -> Dict[str, Any]:
    return client.describe_update(name=cluster_name, nodegroupName=nodegroup_name, updateId=update_id)["update"]


@EKSErrorHandler.deletion_error_handler("delete node group {nodegroup_name} in cluster {cluster_name}")
def delete_nodegroup(client, cluster_name: str, nodegroup_name: str) -> bool:
    client.delete_nodegroup(clusterName=cluster_name, nodegroupName=nodegroup_name)
    return True
