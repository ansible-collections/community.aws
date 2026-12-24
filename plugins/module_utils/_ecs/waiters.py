# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from typing import Any
from typing import Dict

from ansible_collections.amazon.aws.plugins.module_utils.waiter import BaseWaiterFactory


class EcsWaiterFactory(BaseWaiterFactory):
    @property
    def _waiter_model_data(self) -> Dict[str, Any]:
        return dict(
            # botocore ships no waiter for task definitions. A deleted revision is reported with the generic
            # ClientException: callers confirm "gone" with get_task_definition(), which also checks the message.
            task_definition_deleted=dict(
                operation="DescribeTaskDefinition",
                delay=15,
                maxAttempts=40,
                acceptors=[
                    dict(
                        state="retry", matcher="path", argument="taskDefinition.status", expected="DELETE_IN_PROGRESS"
                    ),
                    dict(state="success", matcher="error", expected="ClientException"),
                ],
            ),
        )


waiter_factory = EcsWaiterFactory()
