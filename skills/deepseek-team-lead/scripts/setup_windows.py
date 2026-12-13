"""First-use and management wizard. This entry point needs only Python 3.12 + Tk."""

import argparse
import json
import os
from pathlib import Path
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from provision import Setup, MODES, project_path

NAVY, INK, BLUE, MUTED = "#142940", "#172e45", "#135bd4", "#455e76"
LIGHT, WHITE, RED = "#edf4fc", "#ffffff", "#ae2633"


def reason(exc):
    if type(exc) is ValueError:
        return str(exc)
    if isinstance(exc, PermissionError):
        return "没有写入权限。请检查当前用户的配置目录。"
    return "操作未完成，请检查网络、依赖和配置文件。错误类型 " + type(exc).__name__


class Wizard:
    def __init__(self, win, setup):
        self.win, self.setup = win, setup
        self.success = False
        self.cleanup_note = ""
        self.busy = False
        self.events = queue.Queue()
        self.scale = min(
            win.winfo_fpixels("1i") / 96, win.winfo_screenheight() / 675, win.winfo_screenwidth() / 850
        )
        win.title("DeepSeek 协作向导  ·  Codex")
        win.configure(bg=WHITE)
        win.geometry(f"{self.px(816)}x{self.px(612)}")
        win.resizable(False, False)
        win.protocol("WM_DELETE_WINDOW", self.close)
        self.side = tk.Frame(win, bg=NAVY, width=self.px(206))
        self.side.pack(fill="y", side="left")
        self.side.pack_propagate(False)
        panel = tk.Frame(win, bg=WHITE)
        panel.pack(expand=True, fill="both", padx=self.px(32), pady=self.px(26))
        self.footer = tk.Frame(panel, bg=WHITE)
        self.footer.pack(side="bottom", fill="x")
        self.notice = self.label(panel, "", 14, MUTED)
        self.notice.pack(side="bottom", fill="x", pady=self.px(10))
        self.body = tk.Frame(panel, bg=WHITE)
        self.body.pack(fill="both", expand=True)
        old = setup.prev
        self.mode = tk.StringVar(
            value=old.get("resume", "project")
            if old.get("mode") == "paused"
            else old.get("mode", "project")
        )
        self.directory = tk.StringVar(value=old.get("project", str(setup.project)))
        self.effort = tk.StringVar(value=old.get("effort", "high"))
        self.budget = tk.StringVar(value=str(old.get("budget", 65536)))
        self.start()
        win.update_idletasks()
        win.geometry(
            f"+{(win.winfo_screenwidth() - win.winfo_width()) // 2}+{(win.winfo_screenheight() - win.winfo_height()) // 2}"
        )

    def px(self, n):
        return round(n * self.scale)

    def font(self, n, bold=False):
        return ("Microsoft YaHei UI", -self.px(n), "bold" if bold else "normal")

    def label(self, parent, text, size=15, color=INK, bold=False):
        return tk.Label(
            parent,
            text=text,
            font=self.font(size, bold),
            fg=color,
            bg=parent["bg"],
            anchor="w",
            justify="left",
            wraplength=self.px(535),
            bd=0,
        )

    def line(self, text, size=15, color=MUTED, bold=False, space=12):
        self.label(self.body, text, size, color, bold).pack(fill="x", pady=(self.px(space), 0))

    def button(self, title, action, primary=False, left=False):
        btn = tk.Button(
            self.footer,
            text=title,
            command=action,
            font=self.font(15, primary),
            bg=BLUE if primary else LIGHT,
            fg=WHITE if primary else INK,
            bd=0,
            activebackground="#c6ddfa",
            relief="flat",
            cursor="hand2",
            padx=self.px(16),
            pady=self.px(8),
        )
        btn.pack(side="left" if left else "right", padx=3)
        return btn

    def page(self, step, title):
        for frame in (self.side, self.body, self.footer):
            for child in frame.winfo_children():
                child.destroy()
        self.notice.config(text="", fg=MUTED)
        for title_text, color, size, pad in [
            ("CODEX", "#76d7cf", 14, 32),
            ("DeepSeek 协作", WHITE, 20, 5),
        ]:
            self.label(self.side, title_text, size, color, True).pack(
                anchor="w", padx=self.px(21), pady=(self.px(pad), 0)
            )
        for i, stage in enumerate(("检查环境", "验证密钥", "选择范围", "确认结果")):
            active = i == step
            item = self.label(
                self.side, f"  {i + 1:02}    {stage}", 16, WHITE if active else "#b4ccdc", active
            )
            item.config(bg="#244865" if active else NAVY, pady=self.px(11))
            item.pack(fill="x", padx=self.px(13), pady=(self.px(44 if i == 0 else 6), 0))
        self.label(self.side, "FLASH   /   MCP", 13, "#9cbbd2", True).pack(
            side="bottom", pady=self.px(30)
        )
        self.line(title, 25, INK, True, 0)

    def close(self):
        if not self.busy:
            self.win.destroy()

    def work(self, label, job, next_page):
        if self.busy:
            return
        self.busy = True
        self.notice.config(text=label, fg=BLUE)
        for b in self.footer.winfo_children():
            b.config(state="disabled")

        def worker():
            try:
                self.events.put(("done", job()))
            except Exception as exc:
                self.events.put(("error", reason(exc)))

        def poll():
            try:
                kind, result = self.events.get_nowait()
            except queue.Empty:
                self.win.after(80, poll)
                return
            if kind == "info":
                self.notice.config(text=result)
                self.win.after(70, poll)
                return
            self.busy = False
            for b in self.footer.winfo_children():
                b.config(state="normal")
            if kind == "error":
                self.notice.config(text=result, fg=RED)
            else:
                next_page(result)

        threading.Thread(target=worker, daemon=True).start()
        self.win.after(80, poll)

    def start(self):
        x = self.setup
        self.page(0, "管理协作设置" if x.prev or x.legacy else "连接 Codex 与 DeepSeek")
        self.line("Codex 负责拆解、审核和交付。DeepSeek 接收必要的脱敏文本，按 API 实际使用量计费。")
        self.line("运行环境", 16, INK, True, 24)
        self.line("Python 3.12  ·  Tk     已就绪", 15, BLUE)
        self.line("Codex CLI     " + ("已找到" if x.cli else "未找到，请检查 PATH"))
        self.line("MCP 服务     " + ("复用已有注册" if x.external else "使用向导管理的独立环境"))
        self.line(
            "协作范围     " + MODES.get(x.prev.get("mode"), "已有项目规则" if x.legacy else "待选择")
        )
        if x.legacy:
            self.line("已识别旧版项目规则。只有最终确认后才会替换该规则块，卸载时会恢复原文。", 14)
        elif not x.external:
            self.line(
                "继续后将按需从 PyPI 安装依赖并运行离线测试。取消会保留已下载的运行环境，方便下次继续。",
                14,
            )
        self.line("用户配置目录  " + str(x.home), 13, MUTED)
        if x.prev.get("mode") == "paused":
            self.line("点「检查并继续」可以恢复或改选生效范围。", 14, BLUE)

        def prepare():
            self.work(
                "正在检查环境…",
                lambda: x.prepare(lambda msg: self.events.put(("info", msg))),
                self.key_page,
            )

        self.button("检查并继续", prepare, True)
        if x.prev:
            self.button("卸载设置", self.remove, left=True)
            if x.prev.get("mode") != "paused":
                self.button("暂停协作", self.pause)
        self.button("取消", self.close)

    def key_page(self, existing):
        self.page(1, "验证 DeepSeek 密钥")
        self.line(
            "沿用本机已保存的密钥，或输入新密钥进行替换。"
            if existing
            else "请输入自己的 DeepSeek 官方 API Key。请勿把密钥发到聊天或仓库。"
        )
        self.line("API Key" + ("    ·    留空沿用" if existing else ""), 15, INK, True, 28)
        entry = tk.Entry(
            self.body,
            show="●",
            font=("Consolas", -self.px(18)),
            relief="flat",
            bg=LIGHT,
            fg=INK,
            highlightthickness=1,
            highlightbackground="#b3c6de",
        )
        entry.pack(fill="x", ipady=self.px(10), pady=self.px(10))
        entry.focus_set()
        self.line(
            "只向 api.deepseek.com 查询可用模型，不生成付费回答。通过验证后，点「保存并验证」才会把新密钥按 Windows 当前用户加密保存。",
            14,
        )
        self.line("DeepSeek V4.1 Flash   ·   原生 1M 上下文", 16, BLUE, True, 24)
        self.line("服务端管理上下文上限，密钥验证不代表账户余额充足。", 14)

        def validate():
            value = entry.get()
            entry.delete(0, "end")

            def accepted(_):
                self.scope(existing)

            self.work("正在验证模型访问权限…", lambda: self.setup.validate_key(value), accepted)

        self.button("验证并继续", validate, True)
        self.button("取消", self.close, left=True)

    def scope(self, existing):
        x = self.setup
        self.page(2, "恢复并选择范围" if x.prev.get("mode") == "paused" else "选择协作范围")
        self.line("设置保存到用户指令文件，不改动项目文件。新选择将替换先前的范围。", 14)
        for name, desc in [
            ("manual", "仅在明确要求时派工"),
            ("project", "仅限下方目录和子目录"),
            ("global", "所有项目默认允许派工"),
        ]:
            radio = tk.Radiobutton(
                self.body,
                text=MODES[name] + "     " + desc,
                variable=self.mode,
                value=name,
                font=self.font(16, True),
                fg=INK,
                bg=WHITE,
                activebackground=LIGHT,
                selectcolor=WHITE,
                anchor="w",
                padx=6,
                pady=self.px(5),
            )
            radio.pack(fill="x", pady=(self.px(8), 0))
            if name == "project":
                row = tk.Frame(self.body, bg=LIGHT)
                row.pack(fill="x", padx=self.px(12))

                def choose():
                    folder = filedialog.askdirectory(
                        parent=self.win, mustexist=True, initialdir=self.directory.get()
                    )
                    if folder:
                        self.directory.set(folder)
                        self.mode.set("project")

                tk.Button(
                    row, text="更改目录", command=choose, font=self.font(14), bg=LIGHT, fg=BLUE, bd=0
                ).pack(side="right", padx=5)
                field = tk.Entry(
                    row,
                    textvariable=self.directory,
                    state="readonly",
                    readonlybackground=LIGHT,
                    relief="flat",
                    font=self.font(14),
                )
                field.pack(side="left", fill="x", expand=True, ipady=self.px(7), padx=6)
                field.xview_moveto(1)
        self.line("DeepSeek Flash    ·    思考已开启", 15, INK, True, 18)
        if x.external:
            self.line("沿用已有服务的思考强度和输出预算。", 14)
        else:
            row = tk.Frame(self.body, bg=WHITE)
            row.pack(fill="x", pady=self.px(8))
            for text, var, values in [
                ("强度", self.effort, ("low", "high", "max")),
                (
                    "输出预算",
                    self.budget,
                    ("4096", "8192", "16384", "32768", "65536", "131072", "393216"),
                ),
            ]:
                self.label(row, text, 14).pack(side="left")
                ttk.Combobox(
                    row, textvariable=var, values=values, state="readonly", width=9, font=self.font(14)
                ).pack(side="left", padx=10, ipady=3)
        self.line("默认派工允许将任务必需的脱敏文本交给 DeepSeek 并产生费用。手动模式须明确要求。", 14)

        def save():
            mode = self.mode.get()
            if mode == "project":
                try:
                    x.project = project_path(self.directory.get())
                except ValueError as e:
                    self.notice.config(text=str(e), fg=RED)
                    return
            if mode == "global" or x.legacy or (existing and x.pending):
                details = "生效范围  " + MODES[mode]
                if mode == "global":
                    details += "\n所有项目均可默认外发脱敏任务并产生费用。"
                if x.legacy:
                    details += "\n将替换已有的 CodexDeepSeek 规则，原文会留存以便卸载恢复。"
                if existing and x.pending:
                    details += "\n新密钥会替换本机共用的 DeepSeek 密钥。"
                if not messagebox.askokcancel("确认设置", details, parent=self.win):
                    return
            self.apply(mode)

        self.button("保存并验证", save, True)
        self.button("上一步", lambda: self.key_page(existing))
        self.button("取消", self.close, left=True)

    def apply(self, mode):
        effort, budget = self.effort.get(), int(self.budget.get())
        self.work(
            "正在保存并检查新会话指令…",
            lambda: self.setup.apply(mode, effort, budget),
            lambda _: self.finish(mode),
        )

    def pause(self):
        if messagebox.askokcancel(
            "暂停协作", "暂停后，重新打开向导可恢复。已发送的请求不会撤销。", parent=self.win
        ):
            self.setup.project = Path(self.setup.prev["project"])
            self.apply("paused")

    def remove(self):
        purge = False
        if self.setup.prev.get("entry"):
            msg = "将恢复原规则并移除向导注册。是否同时清理向导独立环境"
            if self.setup.prev.get("owned_key"):
                msg += "和由向导新建、未被替换的共用密钥（会影响使用它的其他程序）"
            choice = messagebox.askyesnocancel(
                "卸载设置",
                msg + "？\n\n是 · 同时清理\n否 · 仅卸载设置\n取消 · 保持原状",
                default="cancel",
                parent=self.win,
            )
            if choice is None:
                return
            purge = choice
        elif not messagebox.askokcancel(
            "卸载设置", "恢复此前的规则，保留原有 MCP 服务、共享密钥和技能文件。", parent=self.win
        ):
            return

        def done(note):
            self.cleanup_note = note or (
                "已清理向导专属运行环境。保留技能文件。" if purge else "已保留运行环境、密钥与技能文件。"
            )
            self.finish("removed")

        self.work("正在恢复原配置…", lambda: self.setup.uninstall(purge), done)

    def finish(self, mode):
        self.success = True
        self.page(3, {"removed": "已恢复原配置", "paused": "协作已暂停"}.get(mode, "协作设置已保存"))
        if mode == "removed":
            self.line("已移除向导管理的配置。" + self.cleanup_note)
        else:
            self.line("生效范围     " + MODES[mode], 18, BLUE, True, 26)
            if mode == "project":
                self.line(str(self.setup.project))
            if mode != "paused":
                self.line("已验证 DeepSeek 访问权限及 MCP 工具。")
            self.line("Codex 新会话指令检查通过。")
            self.line(
                {
                    "manual": "需要时输入 $deepseek-team-lead 并说明任务。",
                    "paused": "再次打开向导，选择检查并继续，即可恢复之前的范围。",
                }.get(mode, "在选定范围内直接描述任务即可，无需每次点名调用技能。")
            )
        self.line("请新开 Codex 对话使用更新后的设置。", 16, INK, True, 26)
        self.button("完成", self.close, True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, default=Path.cwd())
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--check", action="store_true")
    flags.add_argument("--ensure", action="store_true")
    args = parser.parse_args()
    if os.name != "nt" or sys.version_info[:2] != (3, 12):
        raise SystemExit("Use Python 3.12 with Tk on Windows.")
    try:
        setup = Setup(args.project)
        result = setup.summary()
    except Exception as exc:
        if not args.check:
            messagebox.showerror("无法读取配置", reason(exc))
        raise SystemExit(reason(exc)) from None
    if args.check or (args.ensure and result["ready"]):
        print(json.dumps(result))
        return
    from ctypes import windll

    windll.user32.SetProcessDPIAware()
    win = tk.Tk()
    app = Wizard(win, setup)
    win.mainloop()
    if not app.success:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
