"""User-scoped bootstrap and reversible configuration for deepseek-team-lead."""

import json
import hashlib
import os
from pathlib import Path
import re
import shutil
import site
import subprocess
import tomllib
import venv

from managed import read, replace_block, commit

HERE = Path(__file__).resolve().parent
NAME = "deepseek-team-lead"
HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").resolve()
LOCAL = Path(os.environ["LOCALAPPDATA"]) / "CodexDeepSeek"
STATE = "deepseek-team-lead.json"
MODES = {"project": "当前项目", "manual": "手动调用", "global": "全部项目", "paused": "暂停协作"}
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def run(*args, cwd=HERE, timeout=75, message="运行检查失败"):
    try:
        proc = subprocess.run(
            list(map(str, args)),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            cwd=cwd,
            creationflags=FLAGS,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError(message + "，请检查路径、网络与运行权限。") from None
    if proc.returncode:
        raise ValueError(message + f"（退出码 {proc.returncode}）。")
    return proc.stdout.decode("utf-8", errors="replace")


def project_path(path):
    directory = Path(path).resolve()
    if not directory.is_dir() or directory == Path(directory.anchor):
        raise ValueError("请选择一个具体的项目文件夹。")
    if directory == HERE or directory == HERE.parent:
        raise ValueError("请选择工作项目，不要选择技能的安装目录。")
    return directory


def rule(mode, project):
    if mode == "manual":
        text = "仅在用户明确要求时使用 $deepseek-team-lead，其他任务不默认委派。"
    elif mode == "paused":
        text = "暂停 $deepseek-team-lead 协作，不向 DeepSeek 派工。仅在用户重新启用后恢复。"
    else:
        if mode == "project":
            scope = "「" + str(project_path(project)).replace(chr(92), "/") + "」"
            text = f"仅当前工作目录等于 {scope} 或位于该目录内时启用以下默认协作。其他项目须获单独授权。"
        elif mode == "global":
            text = "当前用户的所有项目默认启用以下协作。"
        else:
            raise ValueError("无法识别的协作范围。")
        text += (
            "\n使用 $deepseek-team-lead。用户允许按需将必要的脱敏文本交给 DeepSeek，按调用计费。"
            "Codex 负责拆解、审查、集成和独立验收。常规实现交 DeepSeek Flash，可并行。"
            "审美由主模型或同模型子代理负责。按授权选配技能，遵守用户当次限制和项目保密要求。"
        )
    return "\n<!-- ds-wizard:start -->\n" + text + "\n<!-- ds-wizard:end -->\n"


def registration(python, state):
    return (
        "\n# ds-wizard:start\n[mcp_servers.deepseek]\ncommand = "
        + json.dumps(str(python), ensure_ascii=False)
        + "\nargs = "
        + json.dumps(["-B", str(HERE / "bridge.py"), "--settings", str(state)], ensure_ascii=False)
        + "\nstartup_timeout_sec = 30\ntool_timeout_sec = 1200\n# ds-wizard:end\n"
    )


def config(raw):
    try:
        return tomllib.loads((raw or b"").decode("utf-8-sig")).get("mcp_servers", {}).get("deepseek")
    except Exception:
        raise ValueError("无法解析 config.toml，已停止写入。") from None


def updated(raw, old, new, marker, existed):
    data = replace_block(raw or b"", old.encode(), new.encode(), marker)
    return data if data or existed else None


class Setup:
    def __init__(self, project, home=HOME):
        self.home = home
        self.project = Path(project).resolve()
        self.cfg = home / "config.toml"
        self.state = home / STATE
        self.runtime = home / "runtimes" / "deepseek-team-lead-wizard"
        self.python = self.runtime / "Scripts" / "python.exe"
        self.key = LOCAL / "credential.dpapi"
        self.cli = shutil.which("codex")
        self.original = read(self.state)
        self.prev = json.loads(self.original) if self.original else {}
        self.agents = home / (
            "AGENTS.override.md" if (home / "AGENTS.override.md").is_file() else "AGENTS.md"
        )
        if self.prev.get("agents", self.agents.name) != self.agents.name:
            raise ValueError("用户指令文件优先级已改变，请先核对 AGENTS.override.md。")
        self.initial = read(self.cfg)
        self.service = config(self.initial)
        self.external = self.service is not None and not self.prev.get("entry")
        self.oldkey = None
        self.pending = None
        self.first_rules = read(self.agents)
        self.legacy = b"<!-- CodexDeepSeek:start -->" in (self.first_rules or b"")
        self.client = HERE / "client.py"
        if self.external:
            self.python = Path(self.service.get("command", ""))
            self.client = Path("missing-client")
            for arg in self.service.get("args", []):
                if Path(arg).name == "bridge.py":
                    self.client = Path(arg).with_name("client.py")

    def summary(self):
        mode = self.prev.get("mode")
        if mode is None and self.legacy and self.external:
            mode = "existing"
        ready = bool(
            mode
            and self.cli
            and self.service
            and self.service.get("enabled", True)
            and self.python.is_file()
            and self.client.is_file()
            and (self.key.is_file() or os.environ.get("DEEPSEEK_API_KEY"))
        )
        if self.prev and not self.external:
            ready = ready and self.prev["entry"] == registration(self.python, self.state)
        if self.prev:
            ready = ready and self.prev["rule"].encode() in (read(self.agents) or b"")
            ready = ready and self.prev["entry"].encode() in (self.initial or b"")
        return {
            "ready": ready,
            "mode": mode,
            "registered": self.service is not None,
            "scope_directory": self.prev.get("project", ""),
            "external": self.external,
        }

    def prepare(self, report):
        if not self.cli:
            raise ValueError("未找到 Codex CLI。请安装 Codex 并确认 codex 在 PATH 中。")
        if self.external:
            report("检查现有服务，保留原注册信息")
            if (
                self.prev.get("entry")
                or self.service.get("enabled") is False
                or not self.python.is_file()
                or self.python.name.lower() != "python.exe"
                or not self.client.is_file()
                or self.client.parent not in (LOCAL, HERE)
                or self.service.get("env")
            ):
                raise ValueError("已有其他 deepseek 服务，未覆盖。请先核对其程序、环境变量和启用状态。")
        else:
            report("创建独立 Python 运行环境")
            self.check_runtime()
            if not self.runtime.exists():
                self.runtime.mkdir(parents=True)
                (self.runtime / ".ds-wizard").write_bytes(b"deepseek-team-lead-v1")
            elif not self.owns_runtime():
                raise ValueError("运行目录已存在且不属于向导，请检查目录以免覆盖。")
            if not self.python.exists():
                venv.create(self.runtime, with_pip=True)
            lock = HERE / "requirements.lock"
            if read(self.runtime / "installed.lock") != lock.read_bytes():
                report("从 PyPI 安装锁定依赖，首次安装可能需要几分钟")
                run(
                    self.python,
                    "-m",
                    "pip",
                    "install",
                    "--disable-pip-version-check",
                    "--only-binary=:all:",
                    "--index-url",
                    "https://pypi.org/simple",
                    "-r",
                    lock,
                    timeout=600,
                    message="依赖安装失败，请检查 PyPI 连接和 Python 3.12",
                )
            run(self.python, "-m", "pip", "check", message="依赖检查失败")
            report("运行离线测试，检查并行派工和敏感信息拦截")
            run(
                self.python,
                "-B",
                "-m",
                "unittest",
                "test_bridge",
                "test_wizard",
                "test_managed",
                message="离线测试失败",
            )
            (self.runtime / "installed.lock").write_bytes(lock.read_bytes())
        report("检查 MCP 工具列表")
        tools = json.loads(run(self.python, "-B", self.client, "list", message="无法启动 MCP 客户端"))
        if not {"status", "delegate", "delegate_parallel"}.issubset(tools["tools"]):
            raise ValueError("现有 MCP 缺少必要工具。")
        site.addsitedir(str(self.python.parent.parent / "Lib" / "site-packages"))
        self.oldkey = read(self.key)
        return bool(self.oldkey or os.environ.get("DEEPSEEK_API_KEY"))

    def check_runtime(self):
        if (
            self.runtime.is_symlink()
            or self.runtime.is_junction()
            or self.runtime.resolve() != self.home.resolve() / "runtimes" / "deepseek-team-lead-wizard"
        ):
            raise ValueError("独立运行目录含重定向，请检查路径。")

    def owns_runtime(self):
        self.check_runtime()
        return read(self.runtime / ".ds-wizard") == b"deepseek-team-lead-v1"

    def validate_key(self, value):
        import httpx
        import win32crypt
        from credentials_local import list_models, read_key

        self.pending = None
        try:
            key = value.strip() or read_key()
            if not re.fullmatch(r"sk-[A-Za-z0-9_.-]{12,256}", key):
                raise ValueError("请输入有效的 DeepSeek 官方 API Key。")
            if "deepseek-flash" not in list_models(key):
                raise ValueError("当前账号没有 deepseek-flash，请核对模型权限。")
            if value.strip():
                self.pending = win32crypt.CryptProtectData(
                    key.encode("ascii"), "Codex DeepSeek", None, None, None, 1
                )
        except httpx.HTTPStatusError as e:
            raise ValueError(f"密钥验证失败（HTTP {e.response.status_code}），请检查账户。") from None
        except httpx.HTTPError:
            raise ValueError("无法连接 api.deepseek.com，请检查网络后重试。") from None

    def verify(self, mode):
        server = json.loads(run(self.cli, "mcp", "get", "deepseek", "--json", message="未识别 MCP 注册"))
        expected = config(read(self.cfg))
        if (
            not server["enabled"]
            or Path(server["transport"]["command"]) != self.python
            or server["transport"]["args"] != expected["args"]
        ):
            raise ValueError("Codex 读取的 MCP 与预期不同。")
        preview = run(
            self.cli,
            "debug",
            "prompt-input",
            "check-skill",
            cwd=self.project if self.project.is_dir() else self.home,
            message="Codex 无法检查新会话，请更新 CLI",
        )
        if "ds-wizard:start" not in preview or "ds-wizard:end" not in preview:
            raise ValueError("新会话未加载完整规则，请检查指令文件优先级及长度。")
        if mode != "paused":
            args = [] if self.external else ["--settings", self.state]
            data = json.loads(
                run(self.python, "-B", self.client, "status", *args, message="MCP 未通过密钥验证")
            )
            if not self.external:
                desired = json.loads(read(self.state))
                if (
                    data.get("output_budget") != desired["budget"]
                    or data.get("defaults", {}).get("reasoning_effort") != desired["effort"]
                    or data.get("paused")
                ):
                    raise ValueError("模型参数未按预期加载。")
            if not data.get("ok") or data.get("defaults", {}).get("model") != "deepseek-flash":
                raise ValueError("MCP 默认模型或鉴权未通过。")

    def apply(self, mode, effort="high", budget=65536):
        if mode not in MODES or effort not in ("low", "high", "max") or not 128 <= budget <= 393216:
            raise ValueError("请核对所选模式、思考强度及输出预算。")

        previous = self.prev
        rules = read(self.agents)
        text = rule(mode, self.project)
        entry = "" if self.external else registration(self.python, self.state)
        agents_existed = previous.get("agents_existed", rules is not None)
        cfg_existed = previous.get("cfg_existed", self.initial is not None)
        legacy = previous.get("legacy", "")
        if self.legacy:
            if (
                rules != self.first_rules
                or previous
                or rules.count(b"<!-- CodexDeepSeek:start -->") != 1
                or rules.count(b"<!-- CodexDeepSeek:end -->") != 1
            ):
                raise ValueError("旧规则重复或已改变，请核对原文件。")
            match = re.search(rb"<!-- CodexDeepSeek:start -->.*?<!-- CodexDeepSeek:end -->", rules, re.S)
            if not match or b"<!-- ds-wizard:" in rules:
                raise ValueError("旧规则不完整，请核对原文件。")
            legacy = match.group().decode("utf-8")
            target = rules.replace(match.group(), text.encode(), 1)
        else:
            target = updated(rules, previous.get("rule", ""), text, b"<!-- ds-wizard:", agents_existed)
        cfg = updated(self.initial, previous.get("entry", ""), entry, b"# ds-wizard:", cfg_existed)
        if not config(cfg):
            raise ValueError("MCP 配置未生效。")
        if read(self.cfg) != self.initial:
            raise ValueError("Codex 配置已改变，请重新打开向导。")
        key_hash = previous.get("owned_key")
        if self.pending and not self.external:
            if self.oldkey is None or hashlib.sha256(self.oldkey).hexdigest() == key_hash:
                key_hash = hashlib.sha256(self.pending).hexdigest()
            else:
                key_hash = None
        state = dict(
            owned_key=key_hash,
            legacy=legacy,
            mode=mode,
            project=str(self.project),
            rule=text,
            entry=entry,
            agents=self.agents.name,
            agents_existed=agents_existed,
            cfg_existed=cfg_existed,
            effort=effort,
            budget=budget,
            resume=previous.get("mode", "project") if mode == "paused" else mode,
        )
        changes = [
            (self.cfg, self.initial, cfg),
            (self.agents, rules, target),
            (self.state, self.original, json.dumps(state, ensure_ascii=False, indent=2).encode()),
        ]
        if self.pending:
            changes.append((self.key, self.oldkey, self.pending))
        commit(changes, lambda: self.verify(mode))

    def uninstall(self, purge=False):
        if not self.prev:
            raise ValueError("没有由此向导管理的配置。")
        p = self.prev
        rules = read(self.agents)
        target = updated(rules, p["rule"], p.get("legacy", ""), b"<!-- ds-wizard:", p["agents_existed"])
        cfg = updated(self.initial, p["entry"], "", b"# ds-wizard:", p["cfg_existed"])
        config(cfg)
        changes = [
            (self.agents, rules, target),
            (self.cfg, self.initial, cfg),
            (self.state, self.original, None),
        ]
        if purge and p["entry"] and not self.external:
            if config(cfg) is not None or not self.owns_runtime():
                raise ValueError("无法确认独立环境归属，未清理。可仅卸载配置。")
            if p.get("owned_key"):
                blob = read(self.key)
                if blob and hashlib.sha256(blob).hexdigest() == p["owned_key"]:
                    changes.append((self.key, blob, None))
        commit(changes, lambda: None)
        if purge and p["entry"] and not self.external:
            try:
                self.check_runtime()
                shutil.rmtree(self.runtime)
            except OSError:
                return "已卸载设置。运行文件正在使用，请关闭相关进程后检查独立运行目录。"
        return ""
