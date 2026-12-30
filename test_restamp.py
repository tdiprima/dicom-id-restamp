import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pydicom
from pydicom.dataset import FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian

import restamp


class OverwriteProtectionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name, "src")
        self.dest = Path(tmp.name, "dest")
        self.src.mkdir()
        ds = pydicom.Dataset()
        ds.file_meta = FileMetaDataset()
        ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
        ds.PatientID = "old"
        ds.AccessionNumber = "old"
        ds.save_as(self.src / "a.dcm")
        self.original = (self.src / "a.dcm").read_bytes()

    def tearDown(self):
        self.assertEqual((self.src / "a.dcm").read_bytes(), self.original)

    def run_main(self, dest):
        argv = ["restamp.py", "--pid", "P1", "--acc", "A1", str(self.src), str(dest)]
        with mock.patch("sys.argv", argv), mock.patch("builtins.print"):
            restamp.main()

    def test_writes_copy_and_leaves_no_temp_files(self):
        self.run_main(self.dest)
        self.assertEqual(os.listdir(self.dest), ["a.dcm"])
        ds = pydicom.dcmread(self.dest / "a.dcm", force=True)
        self.assertEqual((ds.PatientID, ds.AccessionNumber), ("P1", "A1"))

    def test_rejects_same_folder(self):
        self.dest.symlink_to(self.src)
        for dest in (self.src, self.dest):
            with self.assertRaises(SystemExit):
                self.run_main(dest)

    def test_keeps_existing_target(self):
        self.dest.mkdir()
        (self.dest / "a.dcm").symlink_to(self.src / "a.dcm")
        self.run_main(self.dest)
        self.assertTrue((self.dest / "a.dcm").is_symlink())

    def test_failed_save_or_publish_leaves_nothing(self):
        def partial_save(ds, path, *args, **kwargs):
            Path(path).write_bytes(b"partial")
            raise OSError("disk full")

        with mock.patch.object(pydicom.Dataset, "save_as", partial_save):
            self.run_main(self.dest)
        self.assertEqual(os.listdir(self.dest), [])

        with mock.patch("restamp.os.replace", side_effect=OSError("boom")):
            self.run_main(self.dest)
        self.assertEqual(os.listdir(self.dest), [])


if __name__ == "__main__":
    unittest.main()
