#!/usr/bin/env python3
"""
restamp.py - Re-stamp Accession Number and Patient ID in DICOM files.

Usage:
    uv run python restamp.py --pid <patient_id> --acc <accession> <src_folder> <dest_folder>

For every DICOM file found in <src_folder>:
  - Sets Patient ID        to the given value
  - Sets Accession Number  to the given value
  - Writes the modified file into <dest_folder> (preserving the filename).

The destination folder is created automatically if it does not exist.
It must differ from the source folder. Existing files are never overwritten.

Non-DICOM files are skipped. Failures go to stderr, and the exit status is 1
if any file failed.

Examples:
    uv run python restamp.py --pid patient1 --acc acc1 /data2/patient1 /data2/dest/patient1
    uv run python restamp.py --pid patient3 --acc acc3 /data2/patient3 /data2/dest/patient3
"""

import argparse
import os
import sys
import tempfile
from pathlib import Path

import pydicom
from pydicom.errors import InvalidDicomError


def is_dicom(filepath):
    """Return True if the file is DICOM, False if not. Raise if it cannot be read."""
    try:
        pydicom.dcmread(filepath, stop_before_pixels=True)
        return True
    except InvalidDicomError:
        pass

    # Some real DICOM files lack the header. force=True also accepts junk,
    # so require a tag that every DICOM image has.
    try:
        ds = pydicom.dcmread(filepath, stop_before_pixels=True, force=True)
        return "SOPClassUID" in ds
    except OSError:
        raise
    except Exception:
        return False


def process_file(src_path, dest_path, accession, patient_id):
    """Read a DICOM file, update the tags, and write to a new file at dest_path."""
    try:
        ds = pydicom.dcmread(src_path, force=True)
    except Exception as e:
        print(f"  FAILED: Could not read {src_path}: {e}", file=sys.stderr)
        return False

    ds.AccessionNumber = accession
    ds.PatientID = patient_id

    try:
        with tempfile.TemporaryDirectory(dir=os.path.dirname(dest_path)) as tmp_dir:
            tmp_path = os.path.join(tmp_dir, "restamped")
            ds.save_as(tmp_path)
            # Exclusive create claims the name; os.replace alone would overwrite.
            open(dest_path, "xb").close()
            try:
                os.replace(tmp_path, dest_path)
            except BaseException:
                os.unlink(dest_path)
                raise
    except FileExistsError:
        print(
            f"  FAILED: Destination already exists, not overwritten: {dest_path}",
            file=sys.stderr,
        )
        return False
    except Exception as e:
        print(f"  FAILED: Could not write {dest_path}: {e}", file=sys.stderr)
        return False

    return True


def main():
    parser = argparse.ArgumentParser(
        description="Re-stamp Accession Number and Patient ID in DICOM files.",
    )
    parser.add_argument("--pid", required=True, help="Patient ID to set")
    parser.add_argument("--acc", required=True, help="Accession Number to set")
    parser.add_argument("src", help="Source folder containing DICOM files")
    parser.add_argument("dest", help="Destination folder for modified files")

    args = parser.parse_args()

    accession = args.acc
    patient_id = args.pid
    src_folder = args.src
    dest_folder = args.dest

    # Validate source folder
    if not os.path.isdir(src_folder):
        sys.exit(f"ERROR: Source folder does not exist: {src_folder}")

    # Create destination folder if needed
    Path(dest_folder).mkdir(parents=True, exist_ok=True)

    # samefile also catches symlinks and different spellings of the same path
    if os.path.samefile(src_folder, dest_folder):
        sys.exit("ERROR: Source and destination are the same folder.")

    print(f"Patient ID       : {patient_id}")
    print(f"Accession Number : {accession}")
    print(f"Source           : {src_folder}")
    print(f"Destination      : {dest_folder}")
    print()

    processed = 0
    skipped = 0
    failed = 0

    for filename in sorted(os.listdir(src_folder)):
        src_path = os.path.join(src_folder, filename)

        if not os.path.isfile(src_path):
            continue

        try:
            dicom = is_dicom(src_path)
        except Exception as e:
            print(f"  FAILED: Could not read {src_path}: {e}", file=sys.stderr)
            failed += 1
            continue

        if not dicom:
            print(f"  Skipping (not DICOM): {filename}")
            skipped += 1
            continue

        dest_path = os.path.join(dest_folder, filename)

        if process_file(src_path, dest_path, accession, patient_id):
            print(f"  OK: {filename}")
            processed += 1
        else:
            failed += 1

    print()
    print(f"Done. {processed} file(s) processed, {skipped} skipped, {failed} failed.")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
