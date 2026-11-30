"""A simulation chat backed by the local, ChatGPT-authenticated Codex CLI."""

from dataclasses import asdict
import json
import os
from queue import Empty, Queue
import subprocess
import sys
from threading import Thread
from time import monotonic

from .replay import ReplayRow, replay


TOOLS = [
    {
        "name": "replay",
        "description": "Run the synthetic demo and return numbered simulation assessments.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "inspect_event",
        "description": "Read the input event and assessment for one numbered row of the latest replay.",
        "inputSchema": {
            "type": "object",
            "properties": {"event_number": {"type": "integer", "minimum": 1}},
            "required": ["event_number"],
            "additionalProperties": False,
        },
    },
]

INSTRUCTIONS = (
    "You are the terminal assistant for an offline trading simulation. "
    "Use replay when asked to run the demo. Use inspect_event to explain a specific event "
    "using its recorded assessment. Run the replay first if the user asks to run and inspect. "
    "The fixtures are synthetic. Describe actions as proposals. "
    "Report prices as recorded without assuming a currency. "
    "Answer concisely from the tool results. "
    "Use only the two provided simulation tools."
)

CODEX_COMMAND = [
    "codex", "app-server", "--listen", "stdio://",
    "--disable", "apps",
    "--disable", "hooks",
    "--disable", "plugins",
    "--disable", "shell_tool",
    "--disable", "multi_agent",
    "--disable", "multi_agent_v2",
    "-c", "mcp_servers={}",
    "-c", 'web_search="disabled"',
    "-c", 'model_provider="openai"',
]

TIMEOUT = 120


class SimulationTools:
    def __init__(self):
        self.rows: list[ReplayRow] = []

    def call(self, name, arguments):
        if name == "replay" and arguments == {}:
            self.rows = replay()
            return [
                {"event_number": number, **asdict(row)}
                for number, row in enumerate(self.rows, start=1)
            ]
        if name == "inspect_event" and isinstance(arguments, dict):
            number = arguments.get("event_number")
            if set(arguments) == {"event_number"} and type(number) is int:
                if 1 <= number <= len(self.rows):
                    return {"event_number": number, **asdict(self.rows[number - 1])}
                raise ValueError("No such event. Run a replay and use one of its event numbers.")
        raise ValueError("Unknown simulation tool or invalid arguments.")


class CodexChat:
    def __init__(self):
        environment = os.environ.copy()
        environment.pop("CODEX_API_KEY", None)
        environment.pop("OPENAI_API_KEY", None)
        self.process = subprocess.Popen(
            CODEX_COMMAND, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, encoding="utf-8", env=environment,
        )
        self.messages: Queue[str | None] = Queue()
        self.reader = Thread(target=self.read_messages, daemon=True)
        self.reader.start()
        self.request_id = 0
        self.tools = SimulationTools()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.reader.join(timeout=2)
        self.process.stdout.close()

    def read_messages(self):
        try:
            for line in self.process.stdout:
                self.messages.put(line)
        finally:
            self.messages.put(None)

    def send(self, message):
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()

    def receive(self, deadline):
        try:
            line = self.messages.get(timeout=max(0, deadline - monotonic()))
        except Empty:
            raise TimeoutError("Codex did not respond in time.") from None
        if line is None:
            raise RuntimeError("Codex App Server exited. Check codex login status and the CLI version.")
        return json.loads(line)

    def handle_tool_request(self, message):
        request_id = message["id"]
        params = message.get("params", {})
        if (
            message.get("method") != "item/tool/call"
            or params.get("threadId") != getattr(self, "thread_id", None)
        ):
            self.send({"id": request_id, "error": {"code": -32601, "message": "Unsupported request"}})
            return
        name = params["tool"]
        try:
            result = self.tools.call(name, params["arguments"])
            success = True
        except ValueError as exc:
            result = {"error": str(exc)}
            success = False
        if success:
            print(f"  > {name}", flush=True)
        self.send({
            "id": request_id,
            "result": {
                "success": success,
                "contentItems": [{"type": "inputText", "text": json.dumps(result)}],
            },
        })

    def request(self, method, params, deadline):
        self.request_id += 1
        request_id = self.request_id
        self.send({"id": request_id, "method": method, "params": params})
        while True:
            message = self.receive(deadline)
            if "method" in message and "id" in message:
                self.handle_tool_request(message)
            elif message.get("id") == request_id:
                if "error" in message:
                    reason = message["error"].get("message", "Request failed.")
                    raise RuntimeError(f"Codex {method}: {reason}")
                return message["result"]

    def start(self):
        deadline = monotonic() + TIMEOUT
        self.request("initialize", {
            "clientInfo": {"name": "ibkr-agent", "title": "IBKR Agent", "version": "0.1.0"},
            "capabilities": {"experimentalApi": True},
        }, deadline)
        self.send({"method": "initialized"})
        account = self.request("account/read", {"refreshToken": False}, deadline).get("account")
        if not account or account.get("type") != "chatgpt":
            raise RuntimeError("Sign in to the Codex CLI with ChatGPT using codex login.")
        thread = self.request("thread/start", {
            "ephemeral": True,
            "environments": [],
            "approvalPolicy": "never",
            "developerInstructions": INSTRUCTIONS,
            "dynamicTools": TOOLS,
        }, deadline)
        self.thread_id = thread["thread"]["id"]

    def turn(self, prompt):
        deadline = monotonic() + TIMEOUT
        turn = self.request("turn/start", {
            "threadId": self.thread_id,
            "input": [{"type": "text", "text": prompt}],
        }, deadline)["turn"]
        while True:
            message = self.receive(deadline)
            if "id" in message:
                self.handle_tool_request(message)
                continue
            params = message.get("params", {})
            if not isinstance(params, dict) or params.get("threadId") != self.thread_id:
                continue
            if message.get("method") == "item/completed" and params.get("turnId") == turn["id"]:
                item = params["item"]
                if item["type"] == "agentMessage":
                    print(f"\n{item['text']}\n", flush=True)
            elif message.get("method") == "turn/completed":
                completed = params["turn"]
                if completed["id"] == turn["id"]:
                    if completed["status"] != "completed":
                        error = completed.get("error") or {}
                        raise RuntimeError(error.get("message") or "Codex turn did not complete.")
                    return


def run_chat():
    print("ibkr-agent  /  Codex simulation chat", flush=True)
    try:
        with CodexChat() as chat:
            chat.start()
            print("Try: Run the demo replay and explain event 2. Type /exit to leave.\n")
            while True:
                prompt = input("ibkr-agent > ").strip()
                if prompt == "/exit":
                    return 0
                if prompt:
                    chat.turn(prompt)
    except (EOFError, KeyboardInterrupt):
        print()
        return 0
    except FileNotFoundError:
        print("Codex CLI was not found on PATH.", file=sys.stderr)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Chat stopped: {exc}", file=sys.stderr)
    return 1
