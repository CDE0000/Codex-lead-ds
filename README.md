# My Codex Skills

一组可独立安装的 Codex 技能。每个技能放在 `skills/` 下的独立目录，包含协作规则、使用示例和必要脚本。

## Codex 与 DeepSeek 协作

[deepseek-team-lead](skills/deepseek-team-lead/SKILL.md) 让 Codex 负责需求拆解、任务分配、独立复核和最终交付。DeepSeek 通过 MCP 接收脱敏的文本任务，返回实现或测试草稿。Codex 负责审查代码、运行测试，并对失败项定向返工。

| 能力 | 默认行为 |
| --- | --- |
| 常规开发 | 通过 `deepseek-flash` 派工，开启高强度思考 |
| 独立子任务 | 每批最多并行处理 6 项，分别验收 |
| 设计工作 | 由 Codex 主模型或获授权的同模型子代理处理 |
| 文件与命令 | DeepSeek 执行端仅接收文本，本地操作由 Codex 审核执行 |

## 扫描工单按胶系归档

[ccl-dispatch-form-triage](skills/ccl-dispatch-form-triage/SKILL.md) 处理纸质《调胶发工单》的扫描件归档：把混在一起的几十页拆成「一个胶系一份 PDF、份内按日期升序」，并强制输出来源可回溯的逐页清单。

核心不是 OCR，而是**不猜**：手写日期必须和批号内嵌日期互相印证，读不出的页挂起等人工裁决，绝不塞进排序里。

| 环节 | 做法 |
| --- | --- |
| 取数 | 印刷体胶系 + 手写日期 + 批号内嵌日期，三样同时提取 |
| 识别 | 逐页视觉识别；本地 OCR 只作第二意见 |
| 归组 | 按胶系分组，日期升序，同日按原页码 |
| 校验 | 图像哈希逐页比对，证明页序与页数无误 |
| 交付 | 胶系 PDF + 待确认 PDF + 逐页清单 CSV |

自带三个脚本（`prep.py` / `build.py` / `verify.py`）和一份虚构的扫描件生成器，`python tests/smoke.py` 可在无网络、无真实业务数据的前提下跑通全流程。

## 安装与使用

在 Codex 中发送以下请求即可安装技能。

> 使用 $skill-installer 安装 https://github.com/CDE0000/my-codex-skills/tree/main/skills/deepseek-team-lead

> 使用 $skill-installer 安装 https://github.com/CDE0000/my-codex-skills/tree/main/skills/ccl-dispatch-form-triage

如果已经配置兼容的 DeepSeek MCP 服务，可在新会话中调用技能。首次配置请参考 [Windows 部署和验证](skills/deepseek-team-lead/references/windows.md)。附带的部署脚本适用于 Windows、Python 3.12 和 Codex CLI。

归档技能只需 Python 与 `pymupdf`，不需要 API Key：

```bash
pip install pymupdf
```

示例请求

> 使用 $deepseek-team-lead 为不良率计算函数补充输入校验和边界测试。可以把虚构测试数据交给 DeepSeek，最后由 Codex 独立验证结果。

> 使用 $ccl-dispatch-form-triage 把这份 56 页的调胶发工单扫描件按胶系拆开，日期升序，识别不准的单独列出来。

[查看并行派工与返工示例](skills/deepseek-team-lead/references/dispatch.md) · [查看一次归档的完整复盘](skills/ccl-dispatch-form-triage/references/walkthrough.md)

## 数据和费用

- 安装技能不会自动启用外发。只有用户或项目授权的任务材料才可发送给 DeepSeek。
- 需要自行配置 API Key。请在本机设置，不要把密钥、凭据文件或私有项目配置提交到仓库。
- 每次真实派工和返工都可能产生费用。模型别名、上下文长度和价格以 [DeepSeek 官方说明](https://api-docs.deepseek.com/zh-cn/quick_start/pricing) 为准。
