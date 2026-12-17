# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import annotations

from ansible_collections.amazon.aws.plugins.module_utils.waiter import BaseWaiterFactory


class EKSWaiterFactory(BaseWaiterFactory):
    @property
    def _waiter_model_data(self):
        # botocore has no waiter for cluster updates, and the cluster status is not reliable right after
        # UpdateClusterVersion: it only changes to UPDATING eventually, so the update itself is polled.
        return {
            "cluster_update_complete": {
                "operation": "DescribeUpdate",
                "delay": 30,
                "maxAttempts": 40,
                "acceptors": [
                    {"state": "success", "matcher": "path", "argument": "update.status", "expected": "Successful"},
                    {"state": "failure", "matcher": "path", "argument": "update.status", "expected": "Failed"},
                    {"state": "failure", "matcher": "path", "argument": "update.status", "expected": "Cancelled"},
                ],
            },
        }


waiter_factory = EKSWaiterFactory()
