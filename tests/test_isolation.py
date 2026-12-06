import os
import socket
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from mcp_model_view.runner import isolated_command


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS process profile")
def test_mac_profile_limits_sockets_and_personal_home(tmp_path):
    with ExitStack() as stack:
        sockets = []
        for _ in range(2):
            sock = stack.enter_context(socket.socket())
            sock.bind(("127.0.0.1", 0))
            sock.listen()
            sockets.append(sock)
        unix = stack.enter_context(socket.socket(socket.AF_UNIX))
        socket_path = Path(stack.enter_context(TemporaryDirectory(dir="/tmp"))) / "s"
        unix.bind(str(socket_path))
        unix.listen()
        allowed, other = (s.getsockname()[1] for s in sockets)
        # Only read this project's own test source as the negative filesystem control.
        target = Path(__file__).resolve()
        code = """import os,socket,sys
p,q,path,private = sys.argv[1:]
socket.create_connection(('127.0.0.1',int(p)),timeout=1).close()
for connect in (lambda:socket.create_connection(('127.0.0.1',int(q)),timeout=1), lambda:socket.socket(socket.AF_UNIX).connect(path)):
    try: connect()
    except PermissionError: pass
    else: raise SystemExit('unexpected socket access')
if private:
    try: open(private,'rb').read(1)
    except PermissionError: pass
    else: raise SystemExit('unexpected home access')
"""
        subprocess.run(
            [
                *isolated_command(allowed),
                sys.executable,
                "-c",
                code,
                str(allowed),
                str(other),
                str(socket_path),
                str(target) if target.is_relative_to(Path.home()) else "",
            ],
            env={"HOME": str(tmp_path), "PATH": os.defpath},
            cwd=tmp_path,
            check=True,
        )
