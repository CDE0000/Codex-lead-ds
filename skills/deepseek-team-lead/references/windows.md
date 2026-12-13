# DeepSeek 协作向导 · Windows

## 开始使用

安装技能后，在目标项目新开 Codex 对话，输入「使用 $deepseek-team-lead 打开协作向导」。也可双击技能文件夹中的 `scripts\wizard.cmd`，在选择范围时指定实际工作目录。

需要 Windows、可通过 PATH 调用的 Codex CLI 和 Python 3.12（含 Tk 与 venv）。启动程序优先使用 Codex 自带的 Python，再查找 Python 启动器和系统安装。找不到兼容版本时，请安装 [Python 3.12](https://www.python.org/downloads/windows/) 并包含 Tcl/Tk。可通过 `py -3.12 scripts\setup_windows.py` 直接启动。安装技能只会复制文件，首次明确使用技能时由 Codex 调用向导。

1. **检查环境**。单击「检查并继续」。新安装从 PyPI 下载锁定依赖，使用独立运行环境并执行离线测试。已有兼容的服务会复用。同名服务不兼容时停止，保留现有配置。
2. **验证密钥**。仅在本机密码框填写自己的 DeepSeek API Key。已有密钥时留空沿用。向导只向 `api.deepseek.com/models` 查询模型，不生成付费回答。新密钥通过验证后暂存为密文，最后保存才写入磁盘。
3. **选择范围**。选「手动调用」「当前项目」或「全部项目」。当前项目包括选中的目录及其子目录，重新选择会替换此前的范围。全部项目会扩大外发范围，保存前再次确认。向导新建的服务支持调整思考强度和默认输出预算，默认 Flash、high、65,536 tokens。已有外部服务沿用自己的参数。
4. **保存并验证**。确认注册、模型访问和新会话的指令加载情况。验证失败时尝试恢复原文件。开启新对话使用更新后的设置。取消时不会提交新密钥或规则，已下载的依赖可以复用。

## 启动参数

从工作项目运行以下 PowerShell 命令。示例使用个人技能安装位置。若技能装在其他位置，请按实际路径替换。

```powershell
$homeDir = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { "$HOME\.codex" }
$dir = Join-Path $homeDir 'skills\deepseek-team-lead\scripts'
$project = (Get-Location).Path
& "$dir\wizard.cmd" --project $project --check
& "$dir\wizard.cmd" --project $project --ensure
```

- `--check` 仅打印本地结构状态，不联网。若 `mode` 是 `paused`，保持暂停。若为 `existing`，遵循已有协作规则。
- `--ensure` 在未初始化时显示窗口，已配置时直接返回。管理设置时不加上述两个开关。退出码 2 表示用户取消。
- 可执行 PowerShell 脚本的环境也可用 `launch.ps1 -Project $project -Check` 或 `-Ensure`。无需修改执行策略。

## 配置、暂停与卸载

设置保存在当前用户的 `CODEX_HOME`（默认 `~/.codex`）。向导只在用户指令文件 `AGENTS.md` 或优先使用的 `AGENTS.override.md` 中维护自己的规则块。项目范围由指令中的绝对路径限定，并非文件系统权限隔离。向导不会改动项目内的文件。已有旧版 CodexDeepSeek 规则须确认后才迁移，原文保留用于卸载恢复。

- MCP 注册在 `config.toml`，设置保存在 `deepseek-team-lead.json`。不要公开这些用户文件。向导引用技能目录中的程序，请先卸载配置再移动或删除该目录。
- 使用 Windows 当前用户加密存储 `%LOCALAPPDATA%\CodexDeepSeek\credential.dpapi`。同一账户的应用可能解密。没有密钥文件时可使用服务进程可见的 `DEEPSEEK_API_KEY`。验证失败时检查网络、模型权限和密钥。验证成功不代表余额充足。
- 「暂停协作」保留上次范围。向导创建的服务会拒绝新的派工。复用的旧服务只通过新会话指令暂停，不会中断已发送的请求。再次打开向导，单击「检查并继续」并保存即可恢复。
- 「卸载设置」移除向导注册并恢复先前规则。可选择清理向导专属运行目录，以及由向导新建且未被其他程序替换的密钥。已有服务、已有密钥及技能文件不自动删除。若主动替换了已有密钥，卸载不会恢复旧密钥。需要撤销密钥请前往 [DeepSeek 平台](https://platform.deepseek.com/api_keys)。
- 若检测到规则被手工更改或出现重复标记，向导会停止覆盖。请先备份文件并核对向导管理的内容。

## 验证和备用调用

对于向导新建的服务，在 PowerShell 7 使用以下命令。已有服务请沿用原运行环境和客户端路径。

```powershell
$python = Join-Path $homeDir 'runtimes\deepseek-team-lead-wizard\Scripts\python.exe'
& $python -B "$dir\client.py" list
& $python -B "$dir\client.py" status
```

已授权的派工对象可用 UTF-8 JSON 经标准输入传给同一客户端的 `delegate` 或 `delegate_parallel`。参考 [派工示例](dispatch.md)。每次派工或返工都可能产生费用。HTTP 401 检查密钥，402 检查余额，429 降低并发。不要重复提交结果未知的付费请求。

在 `scripts` 目录运行 `& $python -B -m unittest test_bridge test_managed test_wizard -v` 可执行离线测试。长文本用例检查字符传输，未对线上百万 token 窗口做满载压测。
