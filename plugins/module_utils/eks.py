# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

# It would be nice to be able to use eks.XYZ, but we're bound by Ansible's "empty-init"
# policy: https://docs.ansible.com/ansible-core/devel/dev_guide/testing/sanity/empty-init.html

from __future__ import annotations

import typing

if typing.TYPE_CHECKING:
    from typing import Any
    from typing import Dict
    from typing import Optional

from ansible_collections.amazon.aws.plugins.module_utils.tagging import compare_aws_tags

# Not intended for general re-use / re-import
from ._eks import clusters as _clusters
from ._eks import common as _common
from ._eks import fargate_profiles as _fargate_profiles
from ._eks import tags as _tags
from ._eks import waiters as _waiters

# Intended for general use / re-import
AnsibleEKSError = _common.AnsibleEKSError
EKSErrorHandler = _common.EKSErrorHandler

describe_cluster = _clusters.describe_cluster
list_clusters = _clusters.list_clusters
create_cluster = _clusters.create_cluster
delete_cluster = _clusters.delete_cluster
update_cluster_version = _clusters.update_cluster_version

describe_fargate_profile = _fargate_profiles.describe_fargate_profile
list_fargate_profiles = _fargate_profiles.list_fargate_profiles
create_fargate_profile = _fargate_profiles.create_fargate_profile
delete_fargate_profile = _fargate_profiles.delete_fargate_profile

create_eks_tags = _tags.create_eks_tags
delete_eks_tags = _tags.delete_eks_tags


def get_eks_waiter(client, waiter_name: str) -> Any:
    """Returns a waiter that botocore does not ship, see _eks/waiters.py."""
    return _waiters.waiter_factory.get_waiter(client, waiter_name)


def ensure_eks_tags(
    client,
    resource_arn: str,
    current_tags: Optional[Dict[str, str]],
    tags: Optional[Dict[str, str]],
    purge_tags: bool = True,
    check_mode: bool = False,
) -> bool:
    """Brings the tags of any EKS resource to `tags`. EKS describe calls already return the tags of a
    resource, so the caller passes them as `current_tags`. Returns whether the tags differed."""
    if tags is None:
        return False
    tags_to_add, tags_to_remove = compare_aws_tags(current_tags or {}, tags, purge_tags)
    if not tags_to_add and not tags_to_remove:
        return False
    if check_mode:
        return True
    if tags_to_remove:
        _tags.delete_eks_tags(client, resource_arn, tags_to_remove)
    if tags_to_add:
        _tags.create_eks_tags(client, resource_arn, tags_to_add)
    return True
