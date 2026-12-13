# 在 Windows 上使用协作技能

## 复用现有服务

把完整的 `deepseek-team-lead` 文件夹放到个人技能目录 `~/.codex/skills/`，或相应的 `$CODEX_HOME/skills/`。在新会话调用 `$deepseek-team-lead`。已配置兼容服务时，使用 MCP 的 `status` 核实模型和默认参数。确认能找到 `delegate`、`delegate_parallel`，无需重复注册。

如果希望自动用于某个项目，经授权后将下面的示例并入该项目可编辑的指令文件。保留原有约束。

> 本项目默认使用 $deepseek-team-lead 协作。允许将任务必需的脱敏材料交给 DeepSeek，按实际调用计费。由 Codex 统筹、审查和交付。涉及审美和设计时沿用主模型。按需检索、审查和安装适用的 GitHub 技能。

## 首次部署 MCP

使用 Windows、Python 3.12（含 Tk）和可在终端调用的 Codex CLI。检查脚本来源，在技能安装位置的 `scripts` 目录运行。部署会下载锁定版本的 PyPI 依赖、运行离线测试，并在未注册时向 Codex 用户配置追加一个 `deepseek` 服务。保留安装目录，服务会直接引用其中的脚本。

```powershell
py -3.12 .\setup_windows.py
$homeDir = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { "$HOME\.codex" }
$python = Join-Path $homeDir 'runtimes\deepseek-team-lead\Scripts\python.exe'
& $python -B .\credentials_local.py
& $python -B .\client.py status
```

没有 `py` 启动器时用 Python 3.12 的完整路径执行第一行。已有其他服务时安装程序会保留原配置，使用原服务的 Python 环境。密钥窗口只向 DeepSeek 官方接口验证账户，保存在 Windows 用户目录下的 `%LOCALAPPDATA%\CodexDeepSeek\credential.dpapi`。勿将其放进仓库或聊天。相同 Windows 账户下的程序可能解密此文件。仅在没有该文件时读取进程变量 `DEEPSEEK_API_KEY`。

## 验证与恢复

- 当前会话未刷新 MCP 时，在上述目录运行 `& $python -B .\client.py list`。使用 PowerShell 7 的 UTF-8 管道将已授权的 JSON 传给 `& $python -B .\client.py delegate` 或 `delegate_parallel`，首次部署后的新会话可直接调用 MCP。
- `status` 仅查询模型，无法证明账户有足够余额。真实调用按 [官方规则](https://api-docs.deepseek.com/zh-cn/quick_start/pricing) 计费。测试时使用小型虚构任务。HTTP 401 检查密钥，402 检查余额，429 降低并发。超时后先确认结果再考虑重试。
- `& $python -B .\test_bridge.py -v` 离线验证长文本传输、脱敏和并行失败隔离。长度测试按字符计算，不代表已实测百万 token 上限。
- 仅在确认服务由此脚本注册且不再需要时运行 `codex mcp remove deepseek`。该操作不撤销或删除密钥。
