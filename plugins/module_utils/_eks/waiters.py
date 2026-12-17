# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from ansible_collections.amazon.aws.plugins.module_utils.waiter import BaseWaiterFactory


class EKSWaiterFactory(BaseWaiterFactory):
    @property
    def _waiter_model_data(self):
        return {
            # The native NodegroupActive waiter does not accept DEGRADED, which this module treats as
            # a stable state after reporting the health issues.
            "nodegroup_ready": {
                "operation": "DescribeNodegroup",
                "delay": 30,
                "maxAttempts": 80,
                "acceptors": [
                    {
                        "state": "success",
                        "matcher": "path",
                        "argument": "nodegroup.status",
                        "expected": "ACTIVE",
                    },
                    {
                        "state": "success",
                        "matcher": "path",
                        "argument": "nodegroup.status",
                        "expected": "DEGRADED",
                    },
                    {
                        "state": "failure",
                        "matcher": "path",
                        "argument": "nodegroup.status",
                        "expected": "DELETING",
                    },
                    {
                        "state": "failure",
                        "matcher": "path",
                        "argument": "nodegroup.status",
                        "expected": "CREATE_FAILED",
                    },
                    {
                        "state": "failure",
                        "matcher": "path",
                        "argument": "nodegroup.status",
                        "expected": "DELETE_FAILED",
                    },
                ],
            },
            "nodegroup_update_complete": {
                "operation": "DescribeUpdate",
                "delay": 10,
                "maxAttempts": 120,
                "acceptors": [
                    {
                        "state": "success",
                        "matcher": "path",
                        "argument": "update.status",
                        "expected": "Successful",
                    },
                    {
                        "state": "failure",
                        "matcher": "path",
                        "argument": "update.status",
                        "expected": "Failed",
                    },
                    {
                        "state": "failure",
                        "matcher": "path",
                        "argument": "update.status",
                        "expected": "Cancelled",
                    },
                ],
            },
        }


waiter_factory = EKSWaiterFactory()
