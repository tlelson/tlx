from decimal import Decimal
from unittest import TestCase
from unittest.mock import patch

import boto3
from botocore.stub import Stubber

from tlx.dynamodb import clear_table, list_keys


class TestListKeys(TestCase):
    def setUp(self):
        self.ddb = boto3.resource(
            "dynamodb", region_name="us-east-1",
            aws_access_key_id="test", aws_secret_access_key="test",
        )
        self.table = self.ddb.Table("Orders")
        self.table.meta.data = {"KeySchema": [{"AttributeName": "size", "KeyType": "HASH"}]}
        self.stub = Stubber(self.table.meta.client)
        self.stub.activate()
        self.addCleanup(self.stub.deactivate)
        self.params = {
            "TableName": "Orders",
            "ProjectionExpression": "#k0",
            "ExpressionAttributeNames": {"#k0": "size"},
        }

    @patch("tlx.dynamodb.batch.boto3.resource")
    def test_table_name_and_partition_key(self, resource):
        resource.return_value.Table.return_value = self.table
        self.stub.add_response("scan", {"Items": [{"size": {"S": "M"}}]}, self.params)
        self.assertEqual(list(list_keys("Orders")), [{"size": "M"}])
        resource.return_value.Table.assert_called_once_with("Orders")
        self.stub.assert_no_pending_responses()

    def test_composite_keys_are_fetched_one_page_at_a_time(self):
        self.table.key_schema.append({"AttributeName": "order.id", "KeyType": "RANGE"})
        self.params["ProjectionExpression"] = "#k0, #k1"
        self.params["ExpressionAttributeNames"]["#k1"] = "order.id"
        first = {"size": {"S": "M"}, "order.id": {"N": "1"}}
        second = {"size": {"S": "L"}, "order.id": {"N": "2"}}
        self.stub.add_response("scan", {"Items": [first], "LastEvaluatedKey": first.copy()}, self.params)
        keys = list_keys(self.table)
        start = {"size": "M", "order.id": Decimal("1")}
        self.assertEqual(next(keys), start)

        self.stub.add_response("scan", {"Items": [second]}, dict(self.params, ExclusiveStartKey=start))
        self.assertEqual(list(keys), [{"size": "L", "order.id": Decimal("2")}])
        self.stub.assert_no_pending_responses()

    def test_empty_table(self):
        self.stub.add_response("scan", {"Items": []}, self.params)
        self.assertEqual(list(list_keys(self.table)), [])
        self.stub.assert_no_pending_responses()

    @patch("tlx.dynamodb.table.batch_delete")
    def test_clear_table_passes_keys_to_batch_delete(self, batch_delete):
        self.stub.add_response("scan", {"Items": [{"size": {"S": "S"}}]}, self.params)
        clear_table(self.table)
        table, keys = batch_delete.call_args[0]
        self.assertIs(table, self.table)
        self.assertEqual(list(keys), [{"size": "S"}])
        self.stub.assert_no_pending_responses()


class TestTable(TestCase):
    def test_append_to_list_field(self):
        # msg = 'New item should be appended'
        pass

    def test_add_new_map_field(self):
        # msg = 'Field should be added'
        pass
