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


@EKSErrorHandler.list_error_handler("describe Fargate profile {name} of cluster {cluster_name}")
@AWSRetry.jittered_backoff()
def describe_fargate_profile(client, cluster_name: str, name: str) -> Optional[Dict[str, Any]]:
    return client.describe_fargate_profile(clusterName=cluster_name, fargateProfileName=name)["fargateProfile"]


# A missing cluster has no profiles, so ResourceNotFoundException is an empty list.
@EKSErrorHandler.list_error_handler("list Fargate profiles of cluster {cluster_name}", default_value=[])
@AWSRetry.jittered_backoff()
def list_fargate_profiles(client, cluster_name: str) -> List[str]:
    paginator = client.get_paginator("list_fargate_profiles")
    return paginator.paginate(clusterName=cluster_name).build_full_result()["fargateProfileNames"]


@EKSErrorHandler.common_error_handler("create Fargate profile {name} in cluster {cluster_name}")
def create_fargate_profile(client, cluster_name: str, name: str, **params: Any) -> Dict[str, Any]:
    return client.create_fargate_profile(clusterName=cluster_name, fargateProfileName=name, **params)["fargateProfile"]


@EKSErrorHandler.deletion_error_handler("delete Fargate profile {name} of cluster {cluster_name}")
def delete_fargate_profile(client, cluster_name: str, name: str) -> bool:
    # The error handler returns False when the profile is already gone.
    client.delete_fargate_profile(clusterName=cluster_name, fargateProfileName=name)
    return True
