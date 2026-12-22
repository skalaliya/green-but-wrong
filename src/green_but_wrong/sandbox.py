"""A container with no network, so an agent cannot look this repository up or reach your files."""

import os
import subprocess
import threading
import uuid
from pathlib import Path

from .check import BUILD_TIMEOUT, build_command

IMAGE = "green-but-wrong"
MOST_BYTES = 1_000_000
LIMITS = ["--network=none", "--cap-drop=ALL", "--security-opt=no-new-privileges"]
LIMITS += ["--memory=4g", "--cpus=2", "--pids-limit=512"]


def build_image() -> str:
    """Build the image and return its id, which is saved with every run."""
    root = Path(__file__).resolve().parents[2]
    subprocess.run(["docker", "build", "--quiet", "--tag", IMAGE, str(root)], check=True)
    return image_id()


def image_id() -> str:
    command = ["docker", "image", "inspect", "--format", "{{.Id}}", IMAGE]
    found = subprocess.run(command, capture_output=True, text=True)
    if found.returncode != 0:
        raise ValueError(f"no usable Docker image; run `gbw image` first\n{found.stderr.strip()}")
    return found.stdout.strip()


class Sandbox:
    """Holds one container open for as long as an agent works in a folder."""

    def __init__(self, workdir: Path):
        self.workdir = workdir.resolve()
        self.name = f"gbw-{uuid.uuid4().hex[:12]}"

    def __enter__(self) -> "Sandbox":
        user = f"--user={os.getuid()}:{os.getgid()}"
        mount = f"--mount=type=bind,source={self.workdir},target=/work"
        command = ["docker", "run", "--detach", "--rm", "--init", f"--name={self.name}"]
        command += [*LIMITS, user, mount, IMAGE, "sleep", "infinity"]
        subprocess.run(command, check=True, capture_output=True)
        return self

    def __exit__(self, *_) -> None:
        subprocess.run(["docker", "rm", "--force", self.name], capture_output=True)

    def run(self, command: list[str], timeout: int) -> tuple[int, str]:
        """Return the exit code and the output, with stderr mixed in."""
        limited = ["timeout", "--kill-after=5", str(timeout), *command]
        process = subprocess.Popen(
            ["docker", "exec", self.name, *limited],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        # A program left in the background can keep the output open after the command ends.
        alarm = threading.Timer(timeout + 15, process.kill)
        alarm.start()
        try:
            output = process.stdout.read(MOST_BYTES)
            if len(output) == MOST_BYTES:
                process.kill()
            code = process.wait()
        finally:
            alarm.cancel()
            process.stdout.close()
        text = output.decode(errors="replace")
        if code == 124:
            text += f"\nThe command was stopped after {timeout} seconds."
        return code, text


def build_in_sandbox(project: Path, builds: list[dict]) -> tuple[bool, str]:
    with Sandbox(project) as sandbox:
        code, output = sandbox.run(build_command("python", builds), BUILD_TIMEOUT)
    return code == 0, output
