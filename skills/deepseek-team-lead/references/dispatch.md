# 并行派工和单项返工

以下为虚构示例。将第一段 JSON 交给 `delegate_parallel`。两个执行端分别交付源码文本，文件由 Codex 审核后写入。

```json
{
  "jobs": [
    {
      "task": "返回 defect_rate.py 完整源码。定义 defect_rate(defective, total)，两个参数为整数，计算不良率。",
      "acceptance": "返回浮点比例，范围 0 到 1，保留原精度。total 小于等于零、defective 小于零或超过 total 时抛 ValueError。只给实现。"
    },
    {
      "task": "返回 test_defect_rate.py 的 pytest 源码，从 defect_rate 导入 defect_rate(defective, total)，验证不良率。两个参数均为整数。",
      "acceptance": "核验 (0,4)、(4,4)、(1,3) 的浮点比例，不能舍入。(0,0)、(0,-1)、(-1,3)、(5,3) 要抛 ValueError。只给测试。"
    }
  ]
}
```

假设测试通过审核，但实现对非法输入没有校验。仅向 `delegate` 提交实现返工。

```json
{
  "task": "修复 defect_rate.py，保留函数签名，只返回完整实现。",
  "acceptance": "两个参数为整数。正常时返回未舍入的浮点比例。总数非正、不良数为负或不良数超过总数时均抛 ValueError。",
  "previous": "def defect_rate(defective, total):\n    return defective / total",
  "feedback": "输入 (0,0) 实际抛 ZeroDivisionError，(5,3) 实际返回 1.6666666666666667。两者均应抛 ValueError。请在除法前校验。"
}
```

Codex 审查两份源码，在隔离的工作目录运行 `python -m pytest -q`，另用独立样本核验比例单位和异常类型。记录真实结果。
