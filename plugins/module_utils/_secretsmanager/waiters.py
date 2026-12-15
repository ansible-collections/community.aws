# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

# botocore ships no waiters for secretsmanager, so they are defined here.

from __future__ import annotations

import typing

if typing.TYPE_CHECKING:
    from typing import Any
    from typing import Dict

from ansible_collections.amazon.aws.plugins.module_utils.waiter import BaseWaiterFactory


class SecretsManagerWaiterFactory(BaseWaiterFactory):
    @property
    def _waiter_model_data(self) -> Dict[str, Any]:
        return dict(
            # DeleteSecret is asynchronous: describe keeps returning the secret, with DeletedDate set,
            # until the background deletion finishes.
            secret_deleted=dict(
                operation="DescribeSecret",
                delay=2,
                maxAttempts=30,
                acceptors=[
                    dict(state="success", matcher="error", expected="ResourceNotFoundException"),
                ],
            ),
        )


waiter_factory = SecretsManagerWaiterFactory()
