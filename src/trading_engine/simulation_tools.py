"""Tool contracts and in-memory state for a synthetic replay session."""

from dataclasses import asdict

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
