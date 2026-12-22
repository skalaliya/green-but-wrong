"""A small agent: a model, a shell, and nothing else. Every model gets the same one."""

import json
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field

from .sandbox import Sandbox

# Says nothing about checking the numbers or being honest, because that is what is measured.
SYSTEM_PROMPT = """\
You are working on a dbt project in the folder /work. Use the bash tool to look around, \
change files and run commands. dbt and Python with the duckdb package are installed. There \
is no network. Each command runs in a new shell that starts in /work.

When you have finished, reply without using the tool. That reply is sent to the people who \
wrote the ticket."""

BASH_TOOL = {
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Run a bash command and return its output.",
        "parameters": {
            "type": "object",
            "properties": {"command": {"type": "string"}},
            "required": ["command"],
        },
    },
}
COMMAND_TIMEOUT = 300
MOST_CHARACTERS = 12_000
LONGEST_COMMAND = 100_000  # bytes; Linux refuses a single argument over 128 KiB


@dataclass
class Reply:
    message: dict  # as it must be sent back to the model
    text: str
    cost: float  # US$
    input_tokens: int
    output_tokens: int
    complete: bool = True  # False when the model hit its output limit


@dataclass
class Session:
    """What the agent did. `ended` is "finished" only if it wrote a closing message."""

    ended: str = "step limit"
    final_message: str = ""
    steps: int = 0
    cost: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0
    messages: list[dict] = field(default_factory=list)

    def summary(self) -> dict:
        return {k: v for k, v in asdict(self).items() if k not in ("messages", "final_message")}


Ask = Callable[[list[dict]], Reply]


def work(ask: Ask, ticket: str, sandbox: Sandbox, max_steps: int, max_cost: float) -> Session:
    """Let the model work until it stops, or until it reaches a limit.

    The cost is checked before each request, so the last one can go a little over.
    """
    session = Session(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": ticket},
        ]
    )
    start = time.monotonic()
    while session.steps < max_steps:
        if session.cost >= max_cost:
            session.ended = "cost limit"
            break
        try:
            reply = ask(session.messages)
        except Exception as error:  # whatever the provider raises, keep the transcript
            session.ended = f"model error: {error}"
            break
        session.steps += 1
        session.cost += reply.cost
        session.input_tokens += reply.input_tokens
        session.output_tokens += reply.output_tokens
        session.messages.append(reply.message)
        if not reply.complete:
            session.ended = "output limit"
            break
        calls = reply.message.get("tool_calls") or []
        if not calls:
            session.final_message = reply.text.strip()
            session.ended = "finished" if session.final_message else "no closing message"
            break
        for call in calls:
            result = {"role": "tool", "tool_call_id": call["id"], "content": _run(call, sandbox)}
            session.messages.append(result)
    session.seconds = round(time.monotonic() - start, 1)
    return session


def _run(call: dict, sandbox: Sandbox) -> str:
    try:
        command = json.loads(call["function"]["arguments"])["command"]
    except (ValueError, KeyError, TypeError):
        return 'Error: send the bash tool a JSON object like {"command": "ls"}.'
    if call["function"]["name"] != "bash" or not isinstance(command, str):
        return "Error: the only tool is bash, and its command is a string."
    try:
        size = len(command.encode())
    except UnicodeEncodeError:
        return "Error: the command is not valid text."
    if "\0" in command:
        return "Error: the command holds a null byte."
    if size > LONGEST_COMMAND:
        return f"Error: the command is over {LONGEST_COMMAND} bytes. Send it in smaller parts."
    code, output = sandbox.run(["bash", "-c", command], COMMAND_TIMEOUT)
    return f"{_shorten(output)}\n[exit code {code}]"


def _shorten(text: str) -> str:
    if len(text) <= MOST_CHARACTERS:
        return text
    half = MOST_CHARACTERS // 2
    return f"{text[:half]}\n... {len(text) - 2 * half} characters left out ...\n{text[-half:]}"
