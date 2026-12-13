"""Run with Python 3.12. Register only when explicitly invoked and no deepseek entry exists."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib
import venv


def main():
    if os.name != "nt" or sys.version_info[:2] != (3, 12):
        raise SystemExit("Use Windows Python 3.12 with Tcl/Tk.")
    import tkinter  # verify the masked input dialog is supported
    cli = shutil.which("codex")
    if not cli:
        raise SystemExit("Codex CLI is required on PATH.")
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    cfg = home / "config.toml"
    current = tomllib.loads(cfg.read_text("utf-8-sig")) if cfg.exists() else {}
    servers = json.loads(subprocess.check_output([cli, "mcp", "list", "--json"]))
    if "deepseek" in current.get("mcp_servers", {}) or any(s["name"] == "deepseek" for s in servers):
        print("A deepseek server is already registered. Left it unchanged. Check its status in Codex.")
        return
    base = Path(__file__).resolve().parent
    root = home / "runtimes" / "deepseek-team-lead"
    py = root / "Scripts" / "python.exe"
    if not py.exists():
        venv.create(root, with_pip=True)
    def run(*args):
        subprocess.run([str(py), "-B", *args], cwd=base, check=True)
    run("-m", "pip", "install", "--disable-pip-version-check", "--only-binary=:all:",
        "--index-url", "https://pypi.org/simple", "-r", "requirements.lock")
    run("-m", "pip", "check")
    run("test_bridge.py")
    run("client.py", "list")
    data = cfg.read_bytes() if cfg.exists() else b""
    current = tomllib.loads(data.decode("utf-8-sig"))
    if "deepseek" in current.get("mcp_servers", {}):
        raise SystemExit("A deepseek configuration was added during setup. Existing entry retained.")
    entry = ("\n[mcp_servers.deepseek]\ncommand = " + json.dumps(str(py),ensure_ascii=False)
             + "\nargs = " + json.dumps(["-B", str(base / "bridge.py")],ensure_ascii=False)
             + "\nstartup_timeout_sec = 30\ntool_timeout_sec = 1200\n").encode("utf-8")
    tomllib.loads((data + entry).decode("utf-8-sig"))
    if (cfg.read_bytes() if cfg.exists() else b"") != data:
        raise SystemExit("Codex configuration changed. Check it before retrying.")
    with cfg.open("ab") as f:
        f.write(entry)
    checked = json.loads(subprocess.check_output([cli,"mcp","get","deepseek","--json"]))
    if not checked["enabled"] or checked["transport"]["args"][-1] != str(base / "bridge.py"):
        raise SystemExit("Inspect the new MCP registration.")
    print("Registered deepseek. Configure a local key with credentials_local.py, then check client.py status.")
    print("Runtime:", py)


if __name__ == "__main__":
    main()

