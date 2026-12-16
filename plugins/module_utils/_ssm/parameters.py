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
from ansible_collections.amazon.aws.plugins.module_utils.tagging import ansible_dict_to_boto3_tag_list
from ansible_collections.amazon.aws.plugins.module_utils.tagging import boto3_tag_list_to_ansible_dict

from .common import SSMErrorHandler

_RESOURCE_TYPE = "Parameter"


def name_filter(name: str) -> List[Dict[str, Any]]:
    return [{"Key": "Name", "Values": [name]}]


# DescribeParameters never raises ParameterNotFound: no match is an empty list. It is the only call that
# returns the description, tier, key and policies of a parameter.
@SSMErrorHandler.list_error_handler("describe parameter {name}")
@AWSRetry.jittered_backoff()
def describe_parameter(client, name: str) -> Optional[Dict[str, Any]]:
    paginator = client.get_paginator("describe_parameters")
    parameters = paginator.paginate(ParameterFilters=name_filter(name)).build_full_result()["Parameters"]
    return parameters[0] if parameters else None


@SSMErrorHandler.list_error_handler("get parameter {name}")
@AWSRetry.jittered_backoff()
def get_parameter(client, name: str) -> Optional[Dict[str, Any]]:
    return client.get_parameter(Name=name, WithDecryption=True)["Parameter"]


@SSMErrorHandler.common_error_handler("create parameter {name}")
def create_parameter(client, name: str, **params: Any) -> Dict[str, Any]:
    return client.put_parameter(Name=name, Overwrite=False, **params)


@SSMErrorHandler.common_error_handler("update parameter {name}")
def update_parameter(client, name: str, **params: Any) -> Dict[str, Any]:
    return client.put_parameter(Name=name, Overwrite=True, **params)


@SSMErrorHandler.deletion_error_handler("delete parameter {name}")
def delete_parameter(client, name: str) -> bool:
    # The error handler returns False when the parameter is already gone.
    client.delete_parameter(Name=name)
    return True


@SSMErrorHandler.common_error_handler("list tags of parameter {name}")
@AWSRetry.jittered_backoff()
def list_parameter_tags(client, name: str) -> Dict[str, str]:
    tags = client.list_tags_for_resource(ResourceType=_RESOURCE_TYPE, ResourceId=name)["TagList"]
    return boto3_tag_list_to_ansible_dict(tags)


@SSMErrorHandler.common_error_handler("add tags to parameter {name}")
def create_parameter_tags(client, name: str, tags: Dict[str, str]) -> None:
    client.add_tags_to_resource(ResourceType=_RESOURCE_TYPE, ResourceId=name, Tags=ansible_dict_to_boto3_tag_list(tags))


@SSMErrorHandler.common_error_handler("remove tags from parameter {name}")
def delete_parameter_tags(client, name: str, tag_keys: List[str]) -> None:
    client.remove_tags_from_resource(ResourceType=_RESOURCE_TYPE, ResourceId=name, TagKeys=tag_keys)
