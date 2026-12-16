# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import annotations

import typing

if typing.TYPE_CHECKING:
    from typing import Dict
    from typing import List

from .common import EKSErrorHandler


@EKSErrorHandler.common_error_handler("add tags to {resource_arn}")
def create_eks_tags(client, resource_arn: str, tags: Dict[str, str]) -> None:
    client.tag_resource(resourceArn=resource_arn, tags=tags)


@EKSErrorHandler.common_error_handler("remove tags from {resource_arn}")
def delete_eks_tags(client, resource_arn: str, tag_keys: List[str]) -> None:
    client.untag_resource(resourceArn=resource_arn, tagKeys=tag_keys)
