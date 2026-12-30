import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pydicom
from pydicom.dataset import FileMetaDataset
from pydicom.uid import CTImageStorage, ExplicitVRLittleEndian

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
        ds.SOPClassUID = CTImageStorage
        ds.SOPInstanceUID = "1.2.3"
        ds.PatientID = "old"
        ds.AccessionNumber = "old"
        ds.save_as(self.src / "a.dcm")
        self.original = (self.src / "a.dcm").read_bytes()

    def tearDown(self):
        self.assertEqual((self.src / "a.dcm").read_bytes(), self.original)

    def run_main(self, dest):
        argv = ["restamp.py", "--pid", "P1", "--acc", "A1", str(self.src), str(dest)]
        with mock.patch("sys.argv", argv), mock.patch("builtins.print"):
            try:
                restamp.main()
            except SystemExit as e:
                return e.code
        return 0

    def test_writes_copy_and_leaves_no_temp_files(self):
        self.assertEqual(self.run_main(self.dest), 0)
        self.assertEqual(os.listdir(self.dest), ["a.dcm"])
        ds = pydicom.dcmread(self.dest / "a.dcm", force=True)
        self.assertEqual((ds.PatientID, ds.AccessionNumber), ("P1", "A1"))

    def test_rejects_same_folder(self):
        self.dest.symlink_to(self.src)
        for dest in (self.src, self.dest):
            self.assertIn("same folder", self.run_main(dest))

    def test_keeps_existing_target(self):
        self.dest.mkdir()
        (self.dest / "a.dcm").symlink_to(self.src / "a.dcm")
        self.assertEqual(self.run_main(self.dest), 1)
        self.assertTrue((self.dest / "a.dcm").is_symlink())

    def test_failed_save_or_publish_leaves_nothing(self):
        def partial_save(ds, path, *args, **kwargs):
            Path(path).write_bytes(b"partial")
            raise OSError("disk full")

        with mock.patch.object(pydicom.Dataset, "save_as", partial_save):
            self.assertEqual(self.run_main(self.dest), 1)
        self.assertEqual(os.listdir(self.dest), [])

        with mock.patch("restamp.os.replace", side_effect=OSError("boom")):
            self.assertEqual(self.run_main(self.dest), 1)
        self.assertEqual(os.listdir(self.dest), [])

    def test_non_dicom_is_skipped_without_failure(self):
        (self.src / "notes.txt").write_text("hello notes")
        (self.src / "Thumbs.db").write_bytes(bytes(range(256)) * 16)
        (self.src / "empty").touch()
        self.assertEqual(self.run_main(self.dest), 0)
        self.assertEqual(os.listdir(self.dest), ["a.dcm"])

    def test_dicom_with_and_without_header_is_accepted(self):
        ds = pydicom.dcmread(self.src / "a.dcm", force=True)
        ds.save_as(self.src / "b.dcm", enforce_file_format=False)
        ds.file_meta.MediaStorageSOPClassUID = CTImageStorage
        ds.file_meta.MediaStorageSOPInstanceUID = ds.SOPInstanceUID
        ds.save_as(self.src / "c.dcm", enforce_file_format=True)
        self.assertNotEqual((self.src / "b.dcm").read_bytes()[128:132], b"DICM")
        self.assertEqual((self.src / "c.dcm").read_bytes()[128:132], b"DICM")
        self.assertEqual(self.run_main(self.dest), 0)
        self.assertEqual(len(os.listdir(self.dest)), 3)

    def test_headerless_file_without_identifiers_is_skipped(self):
        ds = pydicom.dcmread(self.src / "a.dcm", force=True)
        del ds.SOPInstanceUID
        ds.save_as(self.src / "b.dcm")
        self.assertEqual(self.run_main(self.dest), 0)
        self.assertEqual(os.listdir(self.dest), ["a.dcm"])

    def test_header_without_data_fails(self):
        (self.src / "b.dcm").write_bytes(bytes(128) + b"DICM")
        self.assertEqual(self.run_main(self.dest), 1)
        self.assertEqual(os.listdir(self.dest), ["a.dcm"])

    def test_file_with_header_is_read_once(self):
        (self.src / "b.dcm").write_bytes(bytes(128) + b"DICM" + self.original)
        with mock.patch("restamp.pydicom.dcmread", wraps=pydicom.dcmread) as read:
            self.assertIsNotNone(restamp.read_dicom(self.src / "b.dcm"))
        self.assertEqual(read.call_count, 1)

    def test_unreadable_file_fails_but_others_continue(self):
        real_read = pydicom.dcmread

        def read(path, *args, **kwargs):
            if str(path).endswith("0.dcm"):
                raise PermissionError("denied")
            return real_read(path, *args, **kwargs)

        (self.src / "0.dcm").touch()
        with mock.patch("restamp.pydicom.dcmread", read):
            self.assertEqual(self.run_main(self.dest), 1)
        self.assertEqual(os.listdir(self.dest), ["a.dcm"])


if __name__ == "__main__":
    unittest.main()
