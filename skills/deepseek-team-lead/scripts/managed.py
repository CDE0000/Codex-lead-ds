"""Byte-preserving changes to Codex user files. Never rewrite a project checkout."""

from pathlib import Path
import os
import tempfile


def read(path):
    if path.is_symlink() or path.is_junction():
        raise ValueError("检测到链接，请先检查实际配置路径。")
    return path.read_bytes() if path.exists() else None


def atomic(path: Path, old: bytes | None, new: bytes | None):
    if read(path) != old:
        raise ValueError(f"{path.name} 已在其他窗口更改，请重新打开向导。")
    if new == old:
        return
    if new is None:
        path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(new)
            f.flush()
            os.fsync(f.fileno())
        except Exception:
            f.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        if read(path) != old:
            raise ValueError(f"{path.name} 已更新，请重试。")
        if old is None:
            temp.rename(path)  # Windows refuses to replace a file created concurrently
        else:
            temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def replace_block(raw, old, new, marker=b"<!-- ds-wizard:"):
    if raw.count(marker) != (2 if old else 0) or (old and raw.count(old) != 1):
        raise ValueError("向导管理的内容已被编辑或重复。请先核对配置，原文件已保留。")
    if old:
        return raw.replace(old, new, 1)
    return raw + new


def commit(changes, verify):
    applied = []
    try:
        for path, old, new in changes:
            if old != new:
                atomic(path, old, new)
                applied.append((path, old, new))
        verify()
    except Exception:
        failed = []
        for path, old, new in reversed(applied):
            try:
                atomic(path, new, old)
            except Exception:
                failed.append(path.name)
        if failed:
            raise ValueError("另有程序改动文件，需手动核对 " + "、".join(failed)) from None
        raise
