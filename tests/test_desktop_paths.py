import unittest
from fastapi import HTTPException

from app.desktop import _windows_path


class WindowsPathValidationTests(unittest.TestCase):
    def test_accepts_absolute_subfolder_path(self):
        self.assertEqual(_windows_path(r"E:\Projects\ULTRON"), r"E:\Projects\ULTRON")

    def test_rejects_drive_root(self):
        with self.assertRaises(HTTPException):
            _windows_path("C:\\")

    def test_rejects_relative_path(self):
        with self.assertRaises(HTTPException):
            _windows_path(r"Projects\ULTRON")

    def test_rejects_parent_traversal(self):
        with self.assertRaises(HTTPException):
            _windows_path(r"E:\Projects\..\Secrets")

    def test_rejects_dot_space_traversal(self):
        with self.assertRaises(HTTPException):
            _windows_path(r"E:\\Projects\\.. \\Secrets")

    def test_rejects_alternate_data_stream(self):
        with self.assertRaises(HTTPException):
            _windows_path(r"E:\\Projects\\notes.txt:secret")

    def test_rejects_unc_path(self):
        with self.assertRaises(HTTPException):
            _windows_path(r"\\server\share\folder")


if __name__ == "__main__":
    unittest.main()
