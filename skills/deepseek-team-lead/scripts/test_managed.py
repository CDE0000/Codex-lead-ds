# test_managed.py
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import managed


class TestManagedAtomic(unittest.TestCase):
    def test_create_update_delete(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "data.bin"

            managed.atomic(p, None, b"one")  # 创建
            self.assertEqual(p.read_bytes(), b"one")

            managed.atomic(p, b"one", b"two")  # 修改
            self.assertEqual(p.read_bytes(), b"two")

            managed.atomic(p, b"two", None)  # 删除
            self.assertFalse(p.exists())

    def test_conflict(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "data.bin"
            p.write_bytes(b"actual")

            with self.assertRaises(ValueError):  # 内容与 old 不一致
                managed.atomic(p, b"expected", b"next")
            self.assertEqual(p.read_bytes(), b"actual")

            missing = Path(tmp) / "missing.bin"
            with self.assertRaises(ValueError):  # old 非 None 但文件不存在
                managed.atomic(missing, b"expected", b"next")
            self.assertFalse(missing.exists())


if __name__ == "__main__":
    unittest.main()
