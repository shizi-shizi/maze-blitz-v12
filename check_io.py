"""Check local modes and emulate grading paths without leaving this directory."""
import builtins
import io
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
EXAMPLES = ROOT / "validation" / "examples"
WORK = ROOT / "validation" / "io"


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    # Subprocess checks verify that os._exit does not discard stdout answers.
    for example in ("ex1-brief", "ex2-edges", "p1-practice"):
        data = (EXAMPLES / (example + ".in")).read_bytes()
        expected = (EXAMPLES / (example + ".out")).read_text().split()
        # The workspace's host already has /input. Hide discovery in this
        # subprocess so the stdin check cannot read unrelated host fixtures.
        stdin_runner = "import os, runpy\nos.listdir = lambda path: []\nrunpy.run_path('main.py', run_name='__main__')"
        commands = (([sys.executable, "-c", stdin_runner], data),
                    ([sys.executable, str(ROOT / "main.py"), str(EXAMPLES / (example + ".in"))], b""))
        for command, stdin in commands:
            proc = subprocess.run(command, input=stdin,
                                  capture_output=True, timeout=0.75, cwd=ROOT)
            assert proc.returncode == 0, proc.stderr
            assert proc.stdout.decode().split() == expected
    namespace = {"__name__": "io_check", "__file__": str(ROOT / "main.py")}
    exec(compile((ROOT / "main.py").read_bytes(), "main.py", "exec"), namespace)
    real_open = builtins.open

    def redirected_open(path, *args, **kwargs):
        if str(path) == "/input/graded.in":
            path = EXAMPLES / "p1-practice.in"
        elif str(path) == "/output/graded.out":
            path = WORK / "graded.out"
        else:
            raise AssertionError(f"Unexpected file access: {path}")
        return real_open(path, *args, **kwargs)

    class ClosedInput:
        @property
        def buffer(self):
            raise AssertionError("Grading must never read stdin")

    def checked_listdir(path):
        assert path == "/input"
        return ["graded.in"]

    def checked_makedirs(path, **kwargs):
        assert path == "/output"

    expected = (EXAMPLES / "p1-practice.out").read_bytes()
    outputs = []
    for _ in range(2):
        stdout = io.StringIO()
        with patch.object(sys, "argv", ["main.py"]), patch.object(sys, "stdin", ClosedInput()), \
                patch.object(sys, "stdout", stdout), patch("os.listdir", checked_listdir), \
                patch("os.makedirs", checked_makedirs), patch("builtins.open", redirected_open):
            namespace["main"]()
        assert stdout.getvalue() == ""
        outputs.append((WORK / "graded.out").read_bytes())
    assert outputs == [expected, expected]
    print("I/O: all 3 examples via stdin and input argument; grading-file discovery with closed stdin; identical repeated output passed")


if __name__ == "__main__":
    main()
