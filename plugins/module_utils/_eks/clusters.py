# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import annotations

import typing

if typing.TYPE_CHECKING:
    from typing import Any
    from typing import Dict
    from typing import List
    from typing import Optional

from ansible_collections.amazon.aws.plugins.module_utils.retries import AWSRetry

from .common import EKSErrorHandler


@EKSErrorHandler.list_error_handler("describe EKS cluster {name}")
@AWSRetry.jittered_backoff()
def describe_cluster(client, name: str) -> Optional[Dict[str, Any]]:
    return client.describe_cluster(name=name)["cluster"]


@EKSErrorHandler.list_error_handler("list EKS clusters", default_value=[])
@AWSRetry.jittered_backoff()
def list_clusters(client) -> List[str]:
    paginator = client.get_paginator("list_clusters")
    return paginator.paginate().build_full_result()["clusters"]


@EKSErrorHandler.common_error_handler("create EKS cluster {name}")
def create_cluster(client, name: str, **params: Any) -> Dict[str, Any]:
    return client.create_cluster(name=name, **params)["cluster"]


@EKSErrorHandler.deletion_error_handler("delete EKS cluster {name}")
def delete_cluster(client, name: str) -> bool:
    # The error handler returns False when the cluster is already gone.
    client.delete_cluster(name=name)
    return True


@EKSErrorHandler.common_error_handler("update the Kubernetes version of EKS cluster {name}")
def update_cluster_version(client, name: str, version: str, **params: Any) -> Dict[str, Any]:
    return client.update_cluster_version(name=name, version=version, **params)["update"]
