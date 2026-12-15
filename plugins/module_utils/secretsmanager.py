# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

# It would be nice to be able to use secretsmanager.XYZ, but we're bound by Ansible's "empty-init"
# policy: https://docs.ansible.com/ansible-core/devel/dev_guide/testing/sanity/empty-init.html

from __future__ import annotations

from ansible_collections.amazon.aws.plugins.module_utils.waiter import custom_waiter_config

# Not intended for general re-use / re-import
from ._secretsmanager import common as _common
from ._secretsmanager import kms as _kms
from ._secretsmanager import secrets as _secrets
from ._secretsmanager import waiters as _waiters

# Intended for general use / re-import
AnsibleSecretsManagerError = _common.AnsibleSecretsManagerError
SecretsManagerErrorHandler = _common.SecretsManagerErrorHandler

describe_secret = _secrets.describe_secret
get_secret_value = _secrets.get_secret_value
get_resource_policy = _secrets.get_resource_policy
get_restored_secret_value = _secrets.get_restored_secret_value
get_restored_resource_policy = _secrets.get_restored_resource_policy
create_secret = _secrets.create_secret
update_secret = _secrets.update_secret
restore_secret = _secrets.restore_secret
delete_secret = _secrets.delete_secret
put_resource_policy = _secrets.put_resource_policy
delete_resource_policy = _secrets.delete_resource_policy
rotate_secret = _secrets.rotate_secret
cancel_rotate_secret = _secrets.cancel_rotate_secret
tag_secret = _secrets.tag_secret
untag_secret = _secrets.untag_secret
replicate_secret_to_regions = _secrets.replicate_secret_to_regions
remove_regions_from_replication = _secrets.remove_regions_from_replication
stop_replication_to_replica = _secrets.stop_replication_to_replica

get_kms_key_arn = _kms.get_kms_key_arn


@SecretsManagerErrorHandler.common_error_handler("wait for secret {secret_id} to be deleted")
def wait_for_secret_deleted(client, secret_id: str, timeout: int) -> None:
    waiter = _waiters.waiter_factory.get_waiter(client, "secret_deleted")
    waiter.wait(SecretId=secret_id, WaiterConfig=custom_waiter_config(timeout=timeout))
