# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

# botocore ships no waiters for SSM parameters, so they are defined here. They poll DescribeParameters,
# because that is the call whose result the module returns, and it can lag behind a write.

from __future__ import annotations

import typing

if typing.TYPE_CHECKING:
    from typing import Any
    from typing import Dict

from ansible_collections.amazon.aws.plugins.module_utils.waiter import BaseWaiterFactory

_DELAY = 2
_MAX_ATTEMPTS = 30


class SSMWaiterFactory(BaseWaiterFactory):
    @property
    def _waiter_model_data(self) -> Dict[str, Any]:
        return dict(
            parameter_exists=dict(
                operation="DescribeParameters",
                delay=_DELAY,
                maxAttempts=_MAX_ATTEMPTS,
                acceptors=[
                    dict(state="success", matcher="path", expected=True, argument="length(Parameters[]) > `0`"),
                ],
            ),
            parameter_deleted=dict(
                operation="DescribeParameters",
                delay=_DELAY,
                maxAttempts=_MAX_ATTEMPTS,
                acceptors=[
                    dict(state="success", matcher="path", expected=True, argument="length(Parameters[]) == `0`"),
                ],
            ),
        )


class ParameterVersionWaiterFactory(BaseWaiterFactory):
    """Waits until DescribeParameters reports at least the given version. The version is only known
    after the write, so the model is built per call."""

    def __init__(self, version: int):
        self._version = int(version)
        super().__init__()

    @property
    def _waiter_model_data(self) -> Dict[str, Any]:
        return dict(
            parameter_version=dict(
                operation="DescribeParameters",
                delay=_DELAY,
                maxAttempts=_MAX_ATTEMPTS,
                acceptors=[
                    dict(
                        state="success",
                        matcher="path",
                        expected=True,
                        argument=f"length(Parameters[?Version >= `{self._version}`]) > `0`",
                    ),
                ],
            ),
        )


waiter_factory = SSMWaiterFactory()


def get_parameter_version_waiter(client, version: int) -> Any:
    return ParameterVersionWaiterFactory(version).get_waiter(client, "parameter_version")
