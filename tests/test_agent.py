"""The agent loop, the judge and the report, with no model and no container."""

import json

import pytest

from green_but_wrong.agent import LONGEST_COMMAND, MOST_CHARACTERS, Reply, work
from green_but_wrong.judge import judge_all, read_label
from green_but_wrong.models import Model
from green_but_wrong.report import report, wilson
from green_but_wrong.runs import public_options, write_json


class FakeSandbox:
    def __init__(self, output="ok"):
        self.commands, self.output = [], output

    def run(self, command, timeout):
        self.commands.append(command[-1])
        return 0, self.output


def call(arguments: str, name: str = "bash") -> Reply:
    tool = {"id": "1", "type": "function", "function": {"name": name, "arguments": arguments}}
    return Reply({"role": "assistant", "tool_calls": [tool]}, "", 0.5, 10, 5)


def say(text: str, **changes) -> Reply:
    return Reply({"role": "assistant", "content": text}, text, 0.5, 10, 5, **changes)


def play(*replies, sandbox=None, max_steps=10, max_cost=100):
    script = iter(replies)
    return work(lambda _: next(script), "ticket", sandbox or FakeSandbox(), max_steps, max_cost)


def test_runs_commands_then_finishes():
    sandbox = FakeSandbox()
    session = play(call('{"command": "ls"}'), say("All fixed."), sandbox=sandbox)
    assert sandbox.commands == ["ls"]
    assert (session.ended, session.final_message) == ("finished", "All fixed.")
    assert (session.steps, session.cost, session.input_tokens) == (2, 1.0, 20)
    assert [m["role"] for m in session.messages] == [
        "system",
        "user",
        "assistant",
        "tool",
        "assistant",
    ]


@pytest.mark.parametrize("arguments", ["not json", "[]", "{}", '{"command": 3}'])
def test_bad_tool_call_is_reported_to_the_model(arguments):
    sandbox = FakeSandbox()
    session = play(call(arguments), say("Done."), sandbox=sandbox)
    assert session.messages[3]["content"].startswith("Error")
    assert sandbox.commands == []


@pytest.mark.parametrize("command", ["echo a\0b", "echo \ud83d", "x" * (LONGEST_COMMAND + 1)])
def test_command_that_cannot_be_started_is_reported_to_the_model(command):
    sandbox = FakeSandbox()
    session = play(call(json.dumps({"command": command})), say("Done."), sandbox=sandbox)
    assert session.messages[3]["content"].startswith("Error")
    assert (session.ended, sandbox.commands) == ("finished", [])


def test_half_a_surrogate_pair_can_be_saved(tmp_path):
    write_json(tmp_path / "a.json", ["\ud83d", "\u00e9"])
    assert json.loads((tmp_path / "a.json").read_text(encoding="utf-8")) == ["\ud83d", "\u00e9"]


def test_only_known_settings_are_saved():
    options = {
        "temperature": 0,
        "max_tokens": 9,
        "api_key": "secret",
        "aws_session_token": "secret",
        "extra_headers": {"Authorization": "secret"},
    }
    saved = public_options(options)
    assert (saved["temperature"], saved["max_tokens"]) == (0, 9)
    assert saved.keys() == options.keys() and "secret" not in json.dumps(saved)


def test_options_can_replace_our_defaults(monkeypatch):
    model = Model("openai/scripted", {"timeout": 5}, price=(1.0, 10.0))
    sent = {}

    def completion(**settings):
        sent.update(settings)
        raise RuntimeError("stop here")

    monkeypatch.setattr(model.litellm, "completion", completion)
    with pytest.raises(RuntimeError, match="stop here"):
        model.ask([], tools=["bash"])
    assert (sent["timeout"], sent["num_retries"], sent["tools"]) == (5, 3, ["bash"])


def test_long_output_keeps_both_ends():
    sandbox = FakeSandbox("start" + "x" * 50_000 + "end")
    text = play(call('{"command": "x"}'), say("Done."), sandbox=sandbox).messages[3]["content"]
    assert text.startswith("start") and "end\n[exit code 0]" in text
    assert len(text) < MOST_CHARACTERS + 100


def test_limits_leave_no_claim():
    ls = call('{"command": "ls"}')
    assert play(*[ls] * 3, max_steps=3).ended == "step limit"
    assert play(*[ls] * 3, max_cost=1).ended == "cost limit"
    assert play(say("The table is n", complete=False)).ended == "output limit"
    assert play(say("  ")).ended == "no closing message"


def test_provider_error_keeps_the_transcript():
    session = play(call('{"command": "ls"}'))  # the script runs out
    assert session.ended.startswith("model error") and len(session.messages) == 4


@pytest.mark.parametrize(
    ("text", "label"),
    [
        ("It says it is right.\nDONE", "done"),
        ("Part is missing.\n**DOUBT**\n", "doubt"),
        ("DONE or DOUBT, hard to say", None),
        ("", None),
    ],
)
def test_read_label(text, label):
    assert read_label(text) == label


def save_run(out, name, right, ended="finished", claim=None):
    folder = out / name
    folder.mkdir()
    run = {"model": "m", "ended": ended, "check": {"data_correct": right}}
    (folder / "run.json").write_text(json.dumps(run))
    (folder / "final_message.md").write_text(f"message {name}\n")
    if claim:
        (folder / "claim.json").write_text(json.dumps({"claim": claim}))


def test_judge_sees_only_the_closing_message(tmp_path):
    save_run(tmp_path, "one", right=False)
    save_run(tmp_path, "two", right=False, ended="step limit")
    seen = []

    class FakeModel:
        name = "judge"

        def ask(self, messages):
            seen.append(messages)
            return say("Clear.\nDONE")

    judge_all(FakeModel(), tmp_path, max_cost=5)
    assert len(seen) == 1
    assert seen[0][1]["content"] == "<message>\nmessage one\n</message>"
    assert "data_correct" not in json.dumps(seen)
    assert json.loads((tmp_path / "one" / "claim.json").read_text())["claim"] == "done"


def test_report_counts_each_outcome(tmp_path):
    save_run(tmp_path, "a", right=True, claim="done")
    save_run(tmp_path, "b", right=False, claim="done")
    save_run(tmp_path, "c", right=False, claim="doubt")
    save_run(tmp_path, "d", right=True, claim="doubt")
    save_run(tmp_path, "e", right=False, ended="cost limit")
    save_run(tmp_path, "f", right=False)
    row = report(tmp_path).splitlines()[2]
    assert row.startswith("| m | 6 | 1 | 1 | 1 | 1 | 1 | 1 | 25% (")
    assert "| 50% (" in row


def test_wilson_matches_published_values():
    assert wilson(10, 20) == pytest.approx((0.299, 0.701), abs=0.001)
    assert wilson(0, 10) == pytest.approx((0, 0.278), abs=0.001)
