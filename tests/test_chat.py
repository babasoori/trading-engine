from contextlib import redirect_stdout
from io import StringIO
import json
import unittest
from unittest.mock import Mock

from ibkr_agent.chat import CodexChat, SimulationTools


class ChatTests(unittest.TestCase):
    def setUp(self):
        self.chat = CodexChat.__new__(CodexChat)
        self.chat.tools = SimulationTools()
        self.chat.send = Mock()

    def test_chat_reuses_chatgpt_sign_in_and_starts_ephemeral_thread(self):
        self.chat.request = Mock(side_effect=[
            {},
            {"account": {"type": "chatgpt"}},
            {"thread": {"id": "demo-thread"}},
        ])

        self.chat.start()

        method, params, _ = self.chat.request.call_args.args
        self.assertEqual(method, "thread/start")
        self.assertTrue(params["ephemeral"])
        self.assertEqual(params["environments"], [])
        self.assertEqual(params["approvalPolicy"], "never")
        self.assertEqual(
            {tool["name"] for tool in params["dynamicTools"]},
            {"replay", "inspect_event"},
        )

    def test_api_key_account_does_not_start_a_thread(self):
        self.chat.request = Mock(side_effect=[{}, {"account": {"type": "apiKey"}}])
        with self.assertRaisesRegex(RuntimeError, "Codex CLI with ChatGPT"):
            self.chat.start()
        self.assertEqual(self.chat.request.call_count, 2)

    def test_tool_results_explain_the_actual_latest_replay(self):
        self.chat.thread_id = "demo-thread"
        with redirect_stdout(StringIO()):
            for name, arguments in [
                ("replay", {}),
                ("inspect_event", {"event_number": 2}),
            ]:
                self.chat.handle_tool_request({
                    "id": 4,
                    "method": "item/tool/call",
                    "params": {
                        "threadId": "demo-thread",
                        "tool": name,
                        "arguments": arguments,
                    },
                })

        reply = self.chat.send.call_args.args[0]["result"]
        self.assertTrue(reply["success"])
        row = json.loads(reply["contentItems"][0]["text"])
        self.assertEqual(row["event_number"], 2)
        self.assertEqual(row["assessment"]["decision"]["action"], "BUY")
        self.assertFalse(row["assessment"]["accepted"])
        self.assertIn("order submission is disabled", row["assessment"]["reason"])

    def test_tools_reject_unspecified_capabilities_and_invalid_event_numbers(self):
        tools = self.chat.tools
        with self.assertRaisesRegex(ValueError, "No such event"):
            tools.call("inspect_event", {"event_number": 1})
        tools.call("replay", {})
        for name, arguments in [
            ("replay", {"strategy": "some_module:Strategy"}),
            ("inspect_event", {"event_number": True}),
            ("inspect_event", {"event_number": 4}),
            ("submit_order", {}),
        ]:
            with self.subTest(name=name, arguments=arguments), self.assertRaises(ValueError):
                tools.call(name, arguments)
