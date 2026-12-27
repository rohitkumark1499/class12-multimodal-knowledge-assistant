
from pathlib import Path

from app.services.document_table_extraction import extract_pdf_tables
from collections import Counter
import unicodedata

PDF_PATH = Path(
    "storage/documents/"
    "3f31c3bbef6340ab8b33c72f15350f42.pdf"
)

EXPECTED_TABLE_PAGES = [2, 2, 11, 16]

EXPECTED_DATA_ROW_COUNTS = [4, 4, 5, 6]

EXPECTED_KEYWORDS = {
    1: [
        "Yellow",
        "Purple",
        "Green",
        "Violet",
        "electrolyte",
    ],
    2: [
        "CoCl",
        "AgCl",
        "Yellow",
        "Purple",
    ],
    3: [
        "Tetrahedral",
        "Square planar",
        "Trigonal bipyramidal",
        "Octahedral",
    ],
    4: [
        "Ultraviolet",
        "visible region",
        "Yellow",
        "Violet",
    ],
}

def _character_inventory(rows: list[list[str]]) -> Counter:
    """
    Count non-whitespace characters across table cells.

    This checks whether reconstruction loses or duplicates
    extracted characters, without assuming any subject-specific
    meaning for the content.
    """
    characters = []

    for row in rows:
        for cell in row:
            normalized = unicodedata.normalize("NFC", cell)

            characters.extend(
                char.casefold()
                for char in normalized
                if not char.isspace()
            )

    return Counter(characters)


def validate_content_integrity(table: dict) -> None:
    table_index = table["table_index"]

    raw_rows = table["raw_rows"]
    reconstructed_rows = table["rows"]
    headers = table["headers"]

    reconstructed_content = []

    if headers:
        reconstructed_content.append(headers)

    reconstructed_content.extend(reconstructed_rows)

    raw_inventory = _character_inventory(raw_rows)
    reconstructed_inventory = _character_inventory(
        reconstructed_content
    )

    missing = raw_inventory - reconstructed_inventory
    duplicated = reconstructed_inventory - raw_inventory

    check(
        f"Table {table_index}: no extracted characters lost",
        not missing,
    )

    check(
        f"Table {table_index}: no extracted characters duplicated",
        not duplicated,
    )

    check(
        f"Table {table_index}: Unicode normalization is stable",
        all(
            unicodedata.is_normalized("NFC", cell)
            for row in reconstructed_content
            for cell in row
        ),
    )

    if missing:
        print("Missing character counts:", dict(missing))

    if duplicated:
        print("Additional character counts:", dict(duplicated))

def check(name: str, condition: bool) -> None:
    if not condition:
        raise AssertionError(f"FAILED: {name}")

    print(f"PASSED: {name}")


def validate_table_structure(table: dict) -> None:
    table_index = table["table_index"]

    raw_rows = table["raw_rows"]
    rows = table["rows"]
    headers = table["headers"]
    table_content = table["table_content"]
    text = table["text"]

    check(
        f"Table {table_index}: valid table index",
        table_index > 0,
    )

    check(
        f"Table {table_index}: valid page number",
        table["page_number"] > 0,
    )

    check(
        f"Table {table_index}: valid source order",
        table["source_order"] > 0,
    )

    check(
        f"Table {table_index}: raw rows are a list",
        isinstance(raw_rows, list),
    )

    check(
        f"Table {table_index}: reconstructed rows are a list",
        isinstance(rows, list),
    )

    check(
        f"Table {table_index}: headers are a list",
        isinstance(headers, list),
    )

    check(
        f"Table {table_index}: table content is a dictionary",
        isinstance(table_content, dict),
    )

    check(
        f"Table {table_index}: raw rows preserved",
        table_content["raw_rows"] == raw_rows,
    )

    check(
        f"Table {table_index}: reconstructed rows preserved",
        table_content["rows"] == rows,
    )

    check(
        f"Table {table_index}: headers preserved",
        table_content["headers"] == headers,
    )

    check(
        f"Table {table_index}: readable text is not empty",
        isinstance(text, str) and bool(text.strip()),
    )

    check(
        f"Table {table_index}: data rows are not empty",
        len(rows) > 0,
    )

    check(
        f"Table {table_index}: all data rows are lists",
        all(isinstance(row, list) for row in rows),
    )

    check(
        f"Table {table_index}: all cells are strings",
        all(
            isinstance(cell, str)
            for row in rows
            for cell in row
        ),
    )

    check(
        f"Table {table_index}: column count is valid",
        table_content["column_count"] > 0,
    )

    expected_rows = []

    if headers:
        expected_rows.append(headers)

    expected_rows.extend(rows)

    expected_text = "\n".join(
        " | ".join(
            cell.strip() if cell.strip() else "[empty]"
            for cell in row
        )
        for row in expected_rows
    )

    check(
        f"Table {table_index}: readable text matches table rows",
        text == expected_text,
    )

    bbox = table["bounding_box"]

    check(
        f"Table {table_index}: valid bounding box",
        (
            bbox["x0"] < bbox["x1"]
            and bbox["y0"] < bbox["y1"]
        ),
    )


def validate_expected_content(table: dict) -> None:
    table_index = table["table_index"]

    searchable_text = table["text"].lower()

    for keyword in EXPECTED_KEYWORDS[table_index]:
        check(
            f"Table {table_index}: contains '{keyword}'",
            keyword.lower() in searchable_text,
        )


def main() -> None:
    print("\nPDF TABLE EXTRACTION VALIDATION")
    print("=" * 55)

    check(
        "PDF file exists",
        PDF_PATH.exists() and PDF_PATH.is_file(),
    )

    result = extract_pdf_tables(PDF_PATH)

    metadata = result["metadata"]
    tables = result["tables"]

    print("\nSUMMARY")
    print("=" * 55)

    print("PDF:", metadata["file_name"])
    print("Pages:", metadata["page_count"])
    print("Tables detected:", metadata["table_count"])

    check(
        "Metadata table count matches extracted tables",
        metadata["table_count"] == len(tables),
    )

    check(
        "Expected four tables detected",
        len(tables) == 4,
    )

    actual_pages = [
        table["page_number"]
        for table in tables
    ]

    check(
        "Expected table pages detected",
        actual_pages == EXPECTED_TABLE_PAGES,
    )

    for table in tables:
        table_index = table["table_index"]

        print("\n" + "-" * 55)
        print("TABLE:", table_index)
        print("PAGE:", table["page_number"])
        print("SOURCE ORDER:", table["source_order"])
        print("RECONSTRUCTION USED:", table["reconstruction_used"])
        print("RAW ROW COUNT:", len(table["raw_rows"]))
        print("DATA ROW COUNT:", len(table["rows"]))
        print("HEADER COUNT:", len(table["headers"]))
        print(
            "COLUMN COUNT:",
            table["table_content"]["column_count"],
        )
        print("BOUNDING BOX:", table["bounding_box"])

        print("\nHEADERS")
        for header in table["headers"]:
            print(header)

        print("\nRAW ROWS")
        for row in table["raw_rows"]:
            print(row)

        print("\nRECONSTRUCTED DATA ROWS")
        for row in table["rows"]:
            print(row)

        print("\nREADABLE TABLE TEXT")
        print(table["text"])

        validate_table_structure(table)
        validate_expected_content(table)
        validate_content_integrity(table)

        expected_rows = EXPECTED_DATA_ROW_COUNTS[
            table_index - 1
        ]

        check(
            f"Table {table_index}: expected data row count",
            len(table["rows"]) == expected_rows,
        )

    print("\n" + "=" * 55)
    print("ALL TABLE EXTRACTION CHECKS PASSED")


if __name__ == "__main__":
    main()
