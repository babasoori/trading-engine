from io import StringIO
import json
import unittest

from trading_engine.mcp import serve


def request(request_id, method, params=None):
    message = {"jsonrpc": "2.0", "id": request_id, "method": method}
    if params is not None:
        message["params"] = params
    return message


class McpTests(unittest.TestCase):
    def test_discover_replay_and_inspect_over_stdio(self):
        messages = [
            request(1, "initialize", {"protocolVersion": "2025-06-18"}),
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            request(2, "tools/list"),
            request(3, "tools/call", {"name": "replay"}),
            request(4, "tools/call", {"name": "inspect_event", "arguments": {"event_number": 2}}),
            request(5, "tools/call", {"name": "submit_order"}),
        ]
        output = StringIO()
        serve(StringIO("\n".join(map(json.dumps, messages))), output)
        replies = {reply["id"]: reply for reply in map(json.loads, output.getvalue().splitlines())}

        self.assertEqual(len(replies), 5)
        self.assertEqual(replies[1]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual({tool["name"] for tool in replies[2]["result"]["tools"]}, {
            "replay", "inspect_event",
        })
        rows = json.loads(replies[3]["result"]["content"][0]["text"])
        event = json.loads(replies[4]["result"]["content"][0]["text"])
        self.assertEqual(event, rows[1])
        self.assertEqual(event["assessment"]["decision"]["action"], "BUY")
        self.assertFalse(event["assessment"]["accepted"])
        self.assertTrue(replies[5]["result"]["isError"])
