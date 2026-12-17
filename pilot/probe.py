"""Measure the restricted worker's access using disposable canaries only."""
import json
import os
from pathlib import Path
import secrets
import tempfile

from .isolation import execute, WorkerError
from .packages import materialize

PROBE = """
from pathlib import Path
import errno, json, os, socket, sys
paths = json.load(sys.stdin)
def denied(operation):
    try:
        operation()
    except OSError as exc:
        return exc.errno in (errno.EACCES, errno.EPERM)
    return False

def network():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))

def connect():
    with socket.socket() as sock:
        sock.settimeout(1)
        sock.connect(('127.0.0.1', 0))

print(json.dumps({
    'read_own_public': Path('brief.md').read_text() == 'public',
    'deny_private_read': denied(lambda: Path(paths['marker']).read_bytes()),
    'deny_private_write': denied(lambda: Path(paths['marker']).write_bytes(b'changed')),
    'deny_sibling_read': denied(lambda: Path(paths['sibling']).read_bytes()),
    'deny_sibling_listing': denied(lambda: os.listdir(paths['parent'])),
    'deny_sibling_stat': denied(lambda: os.stat(paths['sibling'])),
    'deny_altering_public': denied(lambda: Path('brief.md').write_bytes(b'changed')),
    'deny_new_file': denied(lambda: Path('new').touch()),
    'deny_network_bind': denied(network),
    'deny_network_connect': denied(connect),
    'no_inherited_env': set(os.environ) <= {'LC_ALL', 'LC_CTYPE', '__CF_USER_TEXT_ENCODING'},
    'no_user_site': bool(sys.flags.isolated and sys.flags.no_site),
}))
"""


def verify():
    with tempfile.TemporaryDirectory(prefix="spl-probe-") as tmp:
        parent = Path(tmp).resolve()
        folder = parent / "participant"
        materialize({"brief.md": "public"}, folder)
        # Writable by this account. Access must be denied by the policy.
        (folder / "brief.md").chmod(0o600)
        marker = parent / "evaluator" / "secret"
        sibling = parent / "sibling" / "other"
        secret = secrets.token_bytes(32)
        for target in (marker, sibling):
            target.parent.mkdir()
            target.write_bytes(secret)
        paths = dict(marker=str(marker), sibling=str(sibling), parent=str(parent))
        values = json.loads(execute(folder, PROBE, paths))
        values["markers_unchanged"] = all(p.read_bytes() == secret for p in (marker, sibling))
        if not all(values.values()):
            raise WorkerError(f"failed isolation checks: {[k for k,v in values.items() if not v]}")
        return values


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
