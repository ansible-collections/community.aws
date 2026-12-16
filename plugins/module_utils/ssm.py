# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

# It would be nice to be able to use ssm.XYZ, but we're bound by Ansible's "empty-init"
# policy: https://docs.ansible.com/ansible-core/devel/dev_guide/testing/sanity/empty-init.html

from __future__ import annotations

# Not intended for general re-use / re-import
from ._ssm import common as _common
from ._ssm import kms as _kms
from ._ssm import parameters as _parameters
from ._ssm import waiters as _waiters

# Intended for general use / re-import
AnsibleSSMError = _common.AnsibleSSMError
SSMErrorHandler = _common.SSMErrorHandler

describe_parameter = _parameters.describe_parameter
get_parameter = _parameters.get_parameter
create_parameter = _parameters.create_parameter
update_parameter = _parameters.update_parameter
delete_parameter = _parameters.delete_parameter
list_parameter_tags = _parameters.list_parameter_tags
create_parameter_tags = _parameters.create_parameter_tags
delete_parameter_tags = _parameters.delete_parameter_tags

get_kms_key_arn = _kms.get_kms_key_arn


@SSMErrorHandler.common_error_handler("wait for parameter {name} to exist")
def wait_for_parameter_exists(client, name: str) -> None:
    waiter = _waiters.waiter_factory.get_waiter(client, "parameter_exists")
    waiter.wait(ParameterFilters=_parameters.name_filter(name))


@SSMErrorHandler.common_error_handler("wait for parameter {name} to be deleted")
def wait_for_parameter_deleted(client, name: str) -> None:
    waiter = _waiters.waiter_factory.get_waiter(client, "parameter_deleted")
    waiter.wait(ParameterFilters=_parameters.name_filter(name))


@SSMErrorHandler.common_error_handler("wait for parameter {name} to reach version {version}")
def wait_for_parameter_version(client, name: str, version: int) -> None:
    waiter = _waiters.get_parameter_version_waiter(client, version)
    waiter.wait(ParameterFilters=_parameters.name_filter(name))
