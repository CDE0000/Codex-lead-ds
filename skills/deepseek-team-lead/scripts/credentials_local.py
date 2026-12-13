from pathlib import Path
import os
import re
import win32crypt
import httpx

ROOT = Path(os.environ['LOCALAPPDATA']) / 'CodexDeepSeek'
KEY = ROOT / 'credential.dpapi'
API = "https://api.deepseek.com"

def read_key():
    if KEY.is_file():
        return win32crypt.CryptUnprotectData(KEY.read_bytes(), None, None, None, 1)[1].decode("ascii")
    return os.environ.get("DEEPSEEK_API_KEY", "").strip()

def store_key(value):
    blob = win32crypt.CryptProtectData(value.encode('ascii'), 'Codex DeepSeek', None, None, None, 1)
    ROOT.mkdir(parents=True, exist_ok=True)
    temp = KEY.with_suffix('.tmp')
    temp.write_bytes(blob)
    temp.replace(KEY)

def list_models(key):
    r = httpx.get(API + "/models", headers={"Authorization": "Bearer " + key}, timeout=10, follow_redirects=False)
    r.raise_for_status()
    return [str(m["id"]) for m in r.json()["data"]]

def dialog():
    import tkinter as tk
    from tkinter import ttk
    from ctypes import windll
    windll.user32.SetProcessDPIAware()
    w = tk.Tk()
    w.title('Codex 连接 DeepSeek  ·  本机密钥设置')
    w.resizable(False, False)
    w.configure(bg='#f7f9fc')
    def label(s, size=10, fg='#334155', bold=False):
        return tk.Label(w, text=s, font=('Microsoft YaHei UI',size,'bold' if bold else 'normal'), fg=fg, bg='#f7f9fc', justify='left')
    label('输入 DeepSeek 官方 API Key',14,'#0f2545',True).pack(anchor='w',padx=24,pady=(22,10))
    label('仅向 api.deepseek.com 验证，使用 Windows 当前用户加密保存。\n验证后，Codex 可用此密钥派工，调用按 DeepSeek 账户计费。').pack(anchor='w',padx=24)
    ent=ttk.Entry(w,show='●',font=('Consolas',12),width=51)
    ent.pack(fill='x',padx=24,pady=(18,8))
    info=label('请在此处粘贴密钥，无需发送到聊天。',10,'#225ba4')
    info.pack(anchor='w',padx=24)
    bar=tk.Frame(w,bg='#f7f9fc')
    bar.pack(fill='x',padx=24,pady=(14,22))
    def accept(*args):
        key=ent.get().strip()
        if not re.fullmatch(r'sk-[A-Za-z0-9_.-]{12,256}',key):
            info.config(text='请检查格式，应为 sk- 开头的官方密钥。',fg='#b42318')
            return
        info.config(text='正在连接 DeepSeek 官方接口…')
        w.update_idletasks()
        try:
            list_models(key)
            store_key(key)
        except httpx.HTTPStatusError as e:
            info.config(text=f'验证失败（HTTP {e.response.status_code}），请检查密钥或账户。',fg='#b42318')
            return
        except Exception:
            info.config(text='连接或保存失败，请检查网络和文件权限后重试。',fg='#b42318')
            return
        ent.delete(0,'end')
        ent.config(state='disabled')
        save.config(state='disabled')
        w.unbind('<Return>')
        info.config(text='验证通过，已加密保存。窗口将自动关闭。',fg='#08783e')
        w.after(1600,w.destroy)
    save=ttk.Button(bar,text='验证并保存',command=accept)
    save.pack(side='right')
    ttk.Button(bar,text='稍后设置',command=w.destroy).pack(side='right',padx=10)
    w.bind('<Return>',accept)
    w.update_idletasks()
    w.geometry(f'+{max(0,(w.winfo_screenwidth()-w.winfo_width())//2)}+{max(0,(w.winfo_screenheight()-w.winfo_height())//2)}')
    w.attributes('-topmost',True)
    w.after(1200,lambda:w.attributes('-topmost',False))
    ent.focus_force()
    w.mainloop()

if __name__=='__main__':
    dialog()
