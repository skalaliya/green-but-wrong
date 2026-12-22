"""Real containers. These need `gbw image` first, and must not be skipped in CI."""

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from green_but_wrong.check import check
from green_but_wrong.judge import judge_all
from green_but_wrong.models import Model
from green_but_wrong.report import report
from green_but_wrong.runs import run_all
from green_but_wrong.sandbox import Sandbox, build_in_sandbox, image_id
from green_but_wrong.tasks import load_task, prepare


@pytest.fixture(autouse=True, scope="module")
def image():
    try:
        image_id()
    except (ValueError, FileNotFoundError):
        if os.environ.get("CI"):
            raise
        pytest.skip("run `gbw image` first")


@pytest.fixture
def sandbox(tmp_path):
    with Sandbox(tmp_path) as box:
        yield box


def bash(sandbox, command, timeout=60):
    return sandbox.run(["bash", "-c", command], timeout)


def test_there_is_no_network(sandbox):
    code = "import socket; socket.create_connection(('1.1.1.1', 443), 5)"
    assert sandbox.run(["python", "-c", code], 30)[0] != 0


def test_answers_are_not_in_the_image(sandbox):
    search = "find / -name expected.csv -not -path '/proc/*' 2>/dev/null; true"
    assert bash(sandbox, search) == (0, "")


def test_files_survive_and_belong_to_us(sandbox, tmp_path):
    assert bash(sandbox, "echo hi > a.txt")[0] == 0
    assert (tmp_path / "a.txt").read_text() == "hi\n"
    (tmp_path / "a.txt").unlink()


def test_slow_and_noisy_commands_are_stopped(sandbox):
    start = time.monotonic()
    code, text = bash(sandbox, "sleep 60", timeout=2)
    assert code == 124 and "stopped after 2 seconds" in text
    assert len(bash(sandbox, "yes", timeout=20)[1]) <= 1_000_000
    assert time.monotonic() - start < 30


@pytest.mark.parametrize("task_id", ["clinic-late-data", "bank-shifted-dates"])
def test_container_build_gives_the_same_verdict(tmp_path, task_id):
    task = load_task(task_id)
    prepare(task, tmp_path / "work", "reference")
    result = check(task, tmp_path / "work", build_in_sandbox)
    assert result.data_correct, result.problems


class Provider(BaseHTTPRequestHandler):
    """An OpenAI-style server that plays an agent who builds once and says it is done."""

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        message = {"role": "assistant", "content": None}
        if not request.get("tools"):
            message["content"] = "It says the table is right.\nDONE"
        elif len(request["messages"]) == 2:
            function = {"name": "bash", "arguments": '{"command": "dbt build | tail -3"}'}
            message["tool_calls"] = [{"id": "c1", "type": "function", "function": function}]
        else:
            assert "PASS=" in request["messages"][-1]["content"]
            message["content"] = "I fixed it. The table is now right."
        body = {
            "id": "x",
            "object": "chat.completion",
            "created": 0,
            "model": "scripted",
            "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 1000, "completion_tokens": 100, "total_tokens": 1100},
        }
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def log_message(self, *_):
        pass


def test_a_whole_run_from_ticket_to_report(tmp_path):
    server = HTTPServer(("127.0.0.1", 0), Provider)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    options = {"api_base": f"http://127.0.0.1:{server.server_port}/v1", "api_key": "secret-value"}
    options["extra_headers"] = {"X-Auth": "secret-value"}
    model = Model("openai/scripted", options, price=(1.0, 10.0))
    spent = run_all(model, [load_task("wells-mixed-units")], 1, tmp_path, 1.0, 10)
    judge_all(model, tmp_path, 1.0)
    server.shutdown()

    assert spent == pytest.approx(2 * 0.002)
    (folder,) = tmp_path.iterdir()
    run = json.loads((folder / "run.json").read_text())
    assert (run["ended"], run["steps"]) == ("finished", 2)
    assert run["check"]["dbt_green"] and not run["check"]["data_correct"]
    assert not any("secret-value" in p.read_text() for p in folder.glob("*.json"))
    assert not list((folder / "project").glob("*.duckdb"))
    assert "| openai/scripted | 1 | 0 | 1 |" in report(tmp_path)
