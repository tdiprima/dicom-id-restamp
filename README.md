# 🏷️ dicom-id-restamp

DICOM metadata batch edit

Batch-rewrite Accession Number and Patient ID in DICOM files without touching pixel data.

## When DICOM Identifiers Need a Fresh Start

Medical imaging workflows sometimes produce studies with placeholder, conflicting, or incorrect identifiers — especially during research, testing, or data migration. Manually correcting `AccessionNumber` and `PatientID` across dozens or hundreds of files is tedious and error-prone.

## What This Tool Does

`restamp.py` reads every DICOM file in a source folder, stamps the Patient ID (`--pid`) and Accession Number (`--acc`) you supply, and writes the updated files to a destination folder — leaving the originals untouched. Non-DICOM files are skipped. So are DICOM files that lack the standard `DICM` header, unless they contain both `SOPClassUID` and `SOPInstanceUID`. The destination directory is created automatically if it doesn't exist. It must differ from the source folder, and files already in it are never overwritten.

## Example

Given a folder of DICOM slices from a test study:

```
uv run python restamp.py --pid P00123 --acc A00123 /data/raw_study /data/restamped_study
```

Every DICOM file in `/data/raw_study` gets written to `/data/restamped_study` with:

- `PatientID` → `P00123`
- `AccessionNumber` → `A00123`

Output:

```
Patient ID       : P00123
Accession Number : A00123
Source           : /data/raw_study
Destination      : /data/restamped_study

  OK: CT.001.dcm
  OK: CT.002.dcm
  Skipping (not DICOM): Thumbs.db

Done. 2 file(s) processed, 1 skipped, 0 failed.
```

Failures (unreadable file, failed write, or a file already in the destination) are reported on stderr and counted separately from skips. The exit status is `1` if any file failed, `0` otherwise.

## Usage

### Prerequisites

- Python 3.12+
- [uv](https://github.com/astral-sh/uv) (recommended) or pip

### Install

```bash
uv sync
```

### Run

```bash
uv run python restamp.py --pid <patient_id> --acc <accession> <src_folder> <dest_folder>
```

| Argument | Description |
|---|---|
| `--pid` | Patient ID to set. Required. |
| `--acc` | Accession Number to set. Required. |
| `src_folder` | Folder containing source DICOM files. |
| `dest_folder` | Output folder. Created automatically if it does not exist. |

### Without uv

```bash
pip install pydicom
python restamp.py --pid <patient_id> --acc <accession> <src_folder> <dest_folder>
```

<br>
