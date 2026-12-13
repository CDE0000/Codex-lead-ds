# My Codex Skills

一组可独立安装的 Codex 技能。每个技能放在 `skills/` 下的独立目录，包含协作规则、使用示例和必要脚本。

## Codex 与 DeepSeek 协作

[deepseek-team-lead](skills/deepseek-team-lead/SKILL.md) 让 Codex 负责需求拆解、任务分配、独立复核和最终交付。DeepSeek 通过 MCP 接收脱敏的文本任务，返回实现或测试草稿。Codex 负责审查代码、运行测试，并对失败项定向返工。

| 能力 | 默认行为 |
| --- | --- |
| 常规开发 | 通过 `deepseek-flash` 派工，默认开启高强度思考 |
| 独立子任务 | 每批最多并行处理 6 项，分别验收 |
| 设计工作 | 由 Codex 主模型或获授权的同模型子代理处理 |
| 文件与命令 | DeepSeek 执行端仅接收文本，本地操作由 Codex 审核执行 |

## 安装与首次配置

### DeepSeek 协作向导

在 Codex 中发送以下请求即可安装技能。

> 使用 $skill-installer 安装 https://github.com/CDE0000/my-codex-skills/tree/main/skills/deepseek-team-lead

安装完成后，在目标项目中新开对话，发送下面的请求。

> 使用 $deepseek-team-lead 打开协作向导，为当前项目配置 DeepSeek。

Windows 向导依次检查环境、验证密钥、选择范围，并核验 Codex 新会话是否读到规则。可直接双击安装目录下的 `scripts/wizard.cmd`，手动选择项目文件夹。需要 Python 3.12（含 Tk）及 Codex CLI。安装技能文件本身不会执行部署脚本。

| 选择 | 后续使用 |
| --- | --- |
| 手动调用 | 明确要求使用技能时才派工 |
| 当前项目（默认选项） | 指定目录和子目录内直接描述任务 |
| 全部项目 | 所有项目默认启用，保存时需确认 |

以后可以说「打开 DeepSeek 协作向导」来修改设置、暂停、恢复或卸载配置。已完成初始化的日常任务跳过向导。详见 [Windows 向导及验证说明](skills/deepseek-team-lead/references/windows.md)。

## 示例请求

> 使用 $deepseek-team-lead 为不良率计算函数补充输入校验和边界测试。可以把虚构测试数据交给 DeepSeek，最后由 Codex 独立验证结果。

[查看并行派工与返工示例](skills/deepseek-team-lead/references/dispatch.md)

## 数据和费用

- 安装技能不会自动启用外发。只有用户或项目授权的任务材料才可发送给 DeepSeek。
- 需要自行配置 API Key。请在本机设置，不要把密钥、凭据文件或私有项目配置提交到仓库。
- 每次真实派工和返工都可能产生费用。模型别名、上下文长度和价格以 [DeepSeek 官方说明](https://api-docs.deepseek.com/zh-cn/quick_start/pricing) 为准。
