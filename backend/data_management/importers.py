import csv
from decimal import Decimal, InvalidOperation
from io import TextIOWrapper
from pathlib import Path
from openpyxl import load_workbook

MAX_ROWS = 10000
MAX_FILE_BYTES = 5 * 1024 * 1024

class ImportFormatError(ValueError):
    pass


def read_upload(upload):
    if upload.size > MAX_FILE_BYTES:
        raise ImportFormatError("The uploaded file exceeds the 5 MB limit.")
    suffix = Path(upload.name).suffix.lower()
    rows = []
    if suffix == ".csv":
        try:
            text = TextIOWrapper(upload.file, encoding="utf-8-sig", newline="")
            reader = csv.DictReader(text)
            if not reader.fieldnames:
                raise ImportFormatError("The CSV file is empty or has no header row.")
            headers = {h.strip().lower() for h in reader.fieldnames if h}
            if not {"indicator_code", "value"}.issubset(headers):
                raise ImportFormatError("Required CSV columns: indicator_code,value. Optional: notes.")
            for line_number, row in enumerate(reader, start=2):
                rows.append({str(k or "").strip().lower(): (v or "").strip() for k, v in row.items()})
                if len(rows) > MAX_ROWS:
                    raise ImportFormatError(f"The file exceeds the {MAX_ROWS:,}-row limit.")
        except UnicodeDecodeError as exc:
            raise ImportFormatError("The CSV must be UTF-8 encoded.") from exc
    elif suffix == ".xlsx":
        try:
            workbook = load_workbook(upload, read_only=True, data_only=True)
            sheet = workbook.active
            iterator = sheet.iter_rows(values_only=True)
            header_row = next(iterator, None)
            if not header_row:
                raise ImportFormatError("The XLSX worksheet is empty.")
            headers = [str(v or "").strip().lower() for v in header_row]
            if not {"indicator_code", "value"}.issubset(set(headers)):
                raise ImportFormatError("Required XLSX columns: indicator_code,value. Optional: notes.")
            for cells in iterator:
                row = {headers[i]: ("" if i >= len(cells) or cells[i] is None else str(cells[i]).strip()) for i in range(len(headers)) if headers[i]}
                rows.append(row)
                if len(rows) > MAX_ROWS:
                    raise ImportFormatError(f"The file exceeds the {MAX_ROWS:,}-row limit.")
        except ImportFormatError:
            raise
        except Exception as exc:
            raise ImportFormatError("The XLSX workbook could not be read.") from exc
    else:
        raise ImportFormatError("Unsupported file type. Upload a .csv or .xlsx file.")

    if not rows:
        raise ImportFormatError("The file contains a header but no data rows.")
    parsed, errors, seen = [], [], set()
    for idx, row in enumerate(rows, start=2):
        code = str(row.get("indicator_code", "")).strip().upper()
        raw_value = str(row.get("value", "")).strip()
        notes = str(row.get("notes", "")).strip()
        if not code:
            errors.append(f"Row {idx}: indicator_code is required.")
            continue
        if code in seen:
            errors.append(f"Row {idx}: duplicate indicator code {code}.")
            continue
        seen.add(code)
        try:
            value = Decimal(raw_value)
            if not value.is_finite():
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            errors.append(f"Row {idx}: {code} has an invalid numeric value.")
            continue
        parsed.append({"indicator_code": code, "value": value, "notes": notes[:500]})
    if errors:
        raise ImportFormatError("Import validation failed:\n" + "\n".join(errors[:30]))
    return parsed
