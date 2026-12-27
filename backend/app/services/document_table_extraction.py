
from pathlib import Path
from statistics import median
from typing import Any
import unicodedata

import pymupdf


# ---------------------------------------------------------------------------
# Extraction and reconstruction settings
# ---------------------------------------------------------------------------

ROW_Y_TOLERANCE = 8.5
SUPERSCRIPT_Y_TOLERANCE = 1.2
SUPERSCRIPT_MAX_GAP = 8.0

# Maximum horizontal distance between word centres to consider them part
# of the same logical column.
COLUMN_CENTER_GAP = 44.0

# Reconstruct tables only when PyMuPDF's extracted grid is clearly fragmented
# or when it returns the entire table as one row.
MIN_COLUMNS_FOR_RECONSTRUCTION = 9

# A reconstructed table should have a reasonable number of logical columns.
MAX_RECONSTRUCTED_COLUMNS = 12


# ---------------------------------------------------------------------------
# Basic helpers
# ---------------------------------------------------------------------------

def _normalize_cell(value: Any) -> str:
    """Normalize a cell value without removing meaningful internal line breaks."""
    if value is None:
        return ""

    lines = [
        " ".join(line.split())
        for line in str(value).replace("\r", "\n").split("\n")
    ]

    return "\n".join(line for line in lines if line)


def _normalize_display_cell(value: Any) -> str:
    """
    Apply subject-independent cleanup to a reconstructed/display cell.

    This function deliberately does not interpret formulas, symbols, units,
    superscripts, subscripts, or domain-specific notation. It only applies
    Unicode canonical normalization and collapses layout whitespace.
    """
    if value is None:
        return ""

    normalized = unicodedata.normalize("NFC", str(value))
    return " ".join(normalized.split())


def _normalize_display_rows(
    rows: list[list[str]],
) -> list[list[str]]:
    """Normalize display cells without modifying the preserved raw rows."""
    return [
        [_normalize_display_cell(cell) for cell in row]
        for row in rows
    ]


def _get_raw_rows(table: Any) -> list[list[str]]:
    """
    Preserve the original rows returned by PyMuPDF.

    These rows are retained even when coordinate reconstruction is used.
    """
    extracted = table.extract() or []

    return [
        [_normalize_cell(cell) for cell in row]
        for row in extracted
    ]


def _get_table_bbox(table: Any) -> pymupdf.Rect:
    """Return the table bounding box as a PyMuPDF rectangle."""
    return pymupdf.Rect(table.bbox)


def _get_raw_column_count(raw_rows: list[list[str]]) -> int:
    """Return the largest number of cells in the original extracted rows."""
    if not raw_rows:
        return 0

    return max((len(row) for row in raw_rows), default=0)


def _has_multiline_cells(raw_rows: list[list[str]]) -> bool:
    """
    Return True when PyMuPDF has placed multiple visual lines inside a cell.

    This is a subject-independent signal that the extracted cell grid may
    have split or merged logical content. It is only a reason to attempt
    coordinate reconstruction; it does not itself change cell contents.
    """
    return any(
        isinstance(cell, str) and len(
            [line for line in cell.splitlines() if line.strip()]
        ) > 1
        for row in raw_rows
        for cell in row
    )


# ---------------------------------------------------------------------------
# Word extraction and row grouping
# ---------------------------------------------------------------------------

def _get_words(
    page: pymupdf.Page,
    bbox: pymupdf.Rect,
) -> list[tuple]:
    """Extract words inside the table bounding box."""
    words = page.get_text(
        "words",
        clip=bbox,
        sort=True,
    )

    return [
        word
        for word in words
        if len(word) >= 5 and str(word[4]).strip()
    ]


def _group_words_into_rows(
    words: list[tuple],
    tolerance: float = ROW_Y_TOLERANCE,
) -> list[list[tuple]]:
    """
    Group words into visual rows using their top Y coordinates.

    Using y0 instead of the vertical centre helps keep superscripts and
    wrapped text together without merging the preceding data row.
    """
    if not words:
        return []

    sorted_words = sorted(
        words,
        key=lambda word: (word[1], word[0]),
    )

    rows: list[list[tuple]] = []
    current_row: list[tuple] = []
    current_y_values: list[float] = []

    for word in sorted_words:
        y0 = float(word[1])

        if not current_row:
            current_row = [word]
            current_y_values = [y0]
            continue

        reference_y = median(current_y_values)

        if abs(y0 - reference_y) <= tolerance:
            current_row.append(word)
            current_y_values.append(y0)
        else:
            rows.append(
                sorted(current_row, key=lambda item: item[0])
            )
            current_row = [word]
            current_y_values = [y0]

    if current_row:
        rows.append(
            sorted(current_row, key=lambda item: item[0])
        )

    return rows


# ---------------------------------------------------------------------------
# Logical column inference
# ---------------------------------------------------------------------------

def _cluster_word_centres(
    words: list[tuple],
    max_gap: float = COLUMN_CENTER_GAP,
) -> list[list[tuple]]:
    """
    Cluster word centres horizontally.

    Words whose horizontal centres are close are treated as belonging to
    the same logical column. This helps collapse fragmented PyMuPDF cells.
    """
    if not words:
        return []

    sorted_words = sorted(
        words,
        key=lambda word: (word[0] + word[2]) / 2,
    )

    clusters: list[list[tuple]] = []
    current_cluster: list[tuple] = []
    current_centres: list[float] = []

    for word in sorted_words:
        centre = (float(word[0]) + float(word[2])) / 2

        if not current_cluster:
            current_cluster = [word]
            current_centres = [centre]
            continue

        reference_centre = median(current_centres)

        if abs(centre - reference_centre) <= max_gap:
            current_cluster.append(word)
            current_centres.append(centre)
        else:
            clusters.append(current_cluster)
            current_cluster = [word]
            current_centres = [centre]

    if current_cluster:
        clusters.append(current_cluster)

    return clusters


def _infer_column_boundaries(
    words: list[tuple],
    bbox: pymupdf.Rect,
) -> list[float]:
    """
    Infer logical columns from persistent horizontal whitespace.

    Words are merged into horizontal text bands when their X intervals
    overlap or have a small gap. Large gaps between these bands indicate
    potential logical column boundaries.
    """
    if not words:
        return []

    # Sort all word intervals by their left coordinate.
    intervals = sorted(
        (
            float(word[0]),
            float(word[2]),
        )
        for word in words
        if float(word[2]) > float(word[0])
    )

    if not intervals:
        return []

    # Merge overlapping or closely spaced word intervals.
    # This prevents normal spaces between words from becoming columns.
    WORD_GAP_TOLERANCE = 8.0

    merged_intervals = []

    current_start, current_end = intervals[0]

    for x0, x1 in intervals[1:]:
        gap = x0 - current_end

        if gap <= WORD_GAP_TOLERANCE:
            current_end = max(current_end, x1)
        else:
            merged_intervals.append(
                (current_start, current_end)
            )
            current_start = x0
            current_end = x1

    merged_intervals.append(
        (current_start, current_end)
    )

    # Large gaps between text bands indicate column boundaries.
    boundaries = [float(bbox.x0)]

    for index in range(len(merged_intervals) - 1):
        left_end = merged_intervals[index][1]
        right_start = merged_intervals[index + 1][0]

        gap = right_start - left_end

        if gap > WORD_GAP_TOLERANCE:
            boundaries.append(
                (left_end + right_start) / 2
            )

    boundaries.append(float(bbox.x1))

    column_count = len(boundaries) - 1

    if column_count < 2:
        return []

    if column_count > MAX_RECONSTRUCTED_COLUMNS:
        return []

    return boundaries



def _assign_words_to_columns(
    words: list[tuple],
    boundaries: list[float],
) -> list[list[tuple]]:
    """Assign words to logical columns using their horizontal centres."""
    if len(boundaries) < 3:
        return []

    columns = [[] for _ in range(len(boundaries) - 1)]

    for word in words:
        centre_x = (float(word[0]) + float(word[2])) / 2

        assigned_index = None

        for index in range(len(boundaries) - 1):
            left = boundaries[index]
            right = boundaries[index + 1]

            if left <= centre_x < right:
                assigned_index = index
                break

        # Include a word exactly on the rightmost boundary.
        if assigned_index is None and centre_x <= boundaries[-1]:
            assigned_index = len(columns) - 1

        if assigned_index is not None:
            columns[assigned_index].append(word)

    return columns


# ---------------------------------------------------------------------------
# Cell text reconstruction
# ---------------------------------------------------------------------------

def _join_cell_words(words: list[tuple]) -> str:
    """
    Reconstruct cell text while preserving separate horizontal text blocks.

    This handles:
    - Wrapped text within a cell.
    - Multiple text blocks within the same logical cell.
    - Superscripts and subscripts in chemical formulae.
    """
    if not words:
        return ""

    BLOCK_GAP_TOLERANCE = 12.0
    LINE_Y_TOLERANCE = 2.5

    sorted_words = sorted(
        words,
        key=lambda word: (
            float(word[0]),
            float(word[1]),
        ),
    )

    # Step 1: Group horizontally connected words into text blocks.
    blocks = []
    current_block = []
    current_right = None

    for word in sorted_words:
        x0 = float(word[0])
        x1 = float(word[2])

        if not current_block:
            current_block = [word]
            current_right = x1
            continue

        horizontal_gap = x0 - current_right

        if horizontal_gap <= BLOCK_GAP_TOLERANCE:
            current_block.append(word)
            current_right = max(current_right, x1)
        else:
            blocks.append(current_block)
            current_block = [word]
            current_right = x1

    if current_block:
        blocks.append(current_block)

    # Step 2: Reconstruct each block in visual reading order.
    reconstructed_blocks = []

    for block in blocks:
        block_words = sorted(
            block,
            key=lambda word: (
                float(word[1]),
                float(word[0]),
            ),
        )

        visual_lines = []
        current_line = []
        current_y_values = []

        for word in block_words:
            y0 = float(word[1])

            if not current_line:
                current_line = [word]
                current_y_values = [y0]
                continue

            reference_y = median(current_y_values)

            if abs(y0 - reference_y) <= LINE_Y_TOLERANCE:
                current_line.append(word)
                current_y_values.append(y0)
            else:
                visual_lines.append(
                    sorted(current_line, key=lambda item: item[0])
                )
                current_line = [word]
                current_y_values = [y0]

        if current_line:
            visual_lines.append(
                sorted(current_line, key=lambda item: item[0])
            )

        # Step 3: Join words within each visual line.
        reconstructed_lines = []

        for visual_line in visual_lines:
            line_text = ""
            previous_word = None

            for word in visual_line:
                x0, y0, x1, y1, raw_text = word[:5]

                text = str(raw_text).strip()

                if not text:
                    continue

                if previous_word is None:
                    line_text = text
                    previous_word = word
                    continue

                previous_x1 = float(previous_word[2])
                previous_y0 = float(previous_word[1])

                horizontal_gap = float(x0) - previous_x1
                vertical_shift = abs(float(y0) - previous_y0)

                is_superscript_or_subscript = (
                    vertical_shift >= SUPERSCRIPT_Y_TOLERANCE
                    and horizontal_gap <= SUPERSCRIPT_MAX_GAP
                )

                if is_superscript_or_subscript:
                    line_text += text
                else:
                    if horizontal_gap > 1.0:
                        line_text += " "

                    line_text += text

                previous_word = word

            if line_text.strip():
                reconstructed_lines.append(line_text.strip())

        if reconstructed_lines:
            reconstructed_blocks.append(
                " ".join(reconstructed_lines)
            )

    # Step 4: Join distinct blocks from left to right.
    return " ".join(reconstructed_blocks)


def _row_to_cells(
    row_words: list[tuple],
    boundaries: list[float],
) -> list[str]:
    """Convert one visual row into logical cell strings."""
    columns = _assign_words_to_columns(
        row_words,
        boundaries,
    )

    return [
        _join_cell_words(column_words)
        for column_words in columns
    ]


# ---------------------------------------------------------------------------
# Header identification
# ---------------------------------------------------------------------------

def _is_header_row(row: list[str]) -> bool:
    """
    Identify a likely header row.

    Leading rows containing only alphabetic text are treated as possible
    headers. Rows containing numeric values or chemical formula digits are
    treated as data rows.
    """
    non_empty_cells = [
        cell.strip()
        for cell in row
        if cell and cell.strip()
    ]

    if not non_empty_cells:
        return False

    combined_text = " ".join(non_empty_cells)

    if any(character.isdigit() for character in combined_text):
        return False

    alphabetic_count = sum(
        character.isalpha()
        for character in combined_text
    )

    return alphabetic_count >= 4


def _extract_header_rows(
    rows: list[list[str]],
) -> tuple[list[str], list[list[str]]]:
    """
    Combine consecutive leading header rows into one header.

    The remaining rows are returned as data rows.
    """
    if not rows:
        return [], []

    header_rows = []
    data_start_index = 0

    for row in rows:
        if not any(cell.strip() for cell in row):
            data_start_index += 1
            continue

        if _is_header_row(row):
            header_rows.append(row)
            data_start_index += 1
        else:
            break

    if not header_rows:
        return [], rows

    column_count = max(
        (len(row) for row in header_rows),
        default=0,
    )

    headers = []

    for column_index in range(column_count):
        parts = []

        for row in header_rows:
            if column_index < len(row):
                value = row[column_index].strip()

                if value and value not in parts:
                    parts.append(value)

        headers.append(" ".join(parts))

    data_rows = rows[data_start_index:]

    return headers, data_rows


# ---------------------------------------------------------------------------
# Table reconstruction
# ---------------------------------------------------------------------------

def _reconstruct_table(
    page: pymupdf.Page,
    table: Any,
    raw_rows: list[list[str]],
) -> tuple[list[str], list[list[str]], bool]:
    """
    Reconstruct a table from its word coordinates.

    Reconstruction is attempted when PyMuPDF returns a single extracted row
    or a highly fragmented column grid.
    """
    raw_column_count = _get_raw_column_count(raw_rows)

    should_reconstruct = (
        len(raw_rows) == 1
        or raw_column_count >= MIN_COLUMNS_FOR_RECONSTRUCTION
        or _has_multiline_cells(raw_rows)
    )

    if not should_reconstruct:
        return [], raw_rows, False

    bbox = _get_table_bbox(table)
    words = _get_words(page, bbox)

    if not words:
        return [], raw_rows, False

    boundaries = _infer_column_boundaries(
        words,
        bbox,
    )

    if len(boundaries) < 3:
        return [], raw_rows, False

    visual_rows = _group_words_into_rows(words)

    reconstructed_rows = []

    for visual_row in visual_rows:
        cells = _row_to_cells(
            visual_row,
            boundaries,
        )

        if any(cell.strip() for cell in cells):
            reconstructed_rows.append(cells)

    if not reconstructed_rows:
        return [], raw_rows, False

    headers, data_rows = _extract_header_rows(
        reconstructed_rows
    )

    return headers, data_rows, True


# ---------------------------------------------------------------------------
# Output formatting
# ---------------------------------------------------------------------------

def _rows_to_text(
    headers: list[str],
    rows: list[list[str]],
) -> str:
    """Convert headers and data rows into readable table text."""
    output_rows = []

    if headers:
        output_rows.append(headers)

    output_rows.extend(rows)

    formatted_rows = []

    for row in output_rows:
        formatted_cells = [
            cell.strip() if cell and cell.strip() else "[empty]"
            for cell in row
        ]

        formatted_rows.append(
            " | ".join(formatted_cells)
        )

    return "\n".join(formatted_rows)


def _get_fallback_headers_and_rows(
    raw_rows: list[list[str]],
) -> tuple[list[str], list[list[str]]]:
    """Use original extracted rows when reconstruction is not performed."""
    return [], raw_rows


# ---------------------------------------------------------------------------
# Public extraction function
# ---------------------------------------------------------------------------


def extract_pdf_tables(file_path: str | Path) -> dict[str, Any]:
    """
    Extract tables from a PDF.

    Returns:
        {
            "metadata": {
                "file_name": str,
                "page_count": int,
                "table_count": int
            },
            "tables": [
                {
                    "page_number": int,
                    "table_index": int,
                    "source_order": int,
                    "raw_rows": list,
                    "headers": list,
                    "rows": list,
                    "table_content": dict,
                    "text": str,
                    "reconstruction_used": bool,
                    "bounding_box": dict
                }
            ]
        }
    """
    pdf_path = Path(file_path)

    if not pdf_path.exists():
        raise FileNotFoundError(
            f"PDF file does not exist: {pdf_path}"
        )

    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError(
            "Table extraction supports PDF files only."
        )

    extracted_tables: list[dict[str, Any]] = []

    with pymupdf.open(pdf_path) as pdf:
        total_pages = len(pdf)

        for page_index, page in enumerate(pdf):
            page_tables = page.find_tables()

            for table in page_tables.tables:
                table_index = len(extracted_tables) + 1
                raw_rows = _get_raw_rows(table)

                headers, rows, reconstruction_used = (
                    _reconstruct_table(
                        page=page,
                        table=table,
                        raw_rows=raw_rows,
                    )
                )

                if not reconstruction_used:
                    headers, rows = (
                        _get_fallback_headers_and_rows(
                            raw_rows
                        )
                    )

                # Keep raw_rows untouched. Apply only generic, subject-
                # independent cleanup to the readable representation.
                headers = [
                    _normalize_display_cell(cell)
                    for cell in headers
                ]
                rows = _normalize_display_rows(rows)

                table_text = _rows_to_text(
                    headers,
                    rows,
                )

                column_count = max(
                    len(headers),
                    max(
                        (len(row) for row in rows),
                        default=0,
                    ),
                )

                bbox = _get_table_bbox(table)

                table_content = {
                    "raw_rows": raw_rows,
                    "headers": headers,
                    "rows": rows,
                    "column_count": column_count,
                }

                extracted_tables.append(
                    {
                        "page_number": page_index + 1,
                        "table_index": table_index,

                        # Use one-based ordering.
                        "source_order": len(extracted_tables) + 1,

                        "raw_rows": raw_rows,
                        "headers": headers,
                        "rows": rows,

                        "table_content": table_content,
                        "text": table_text,

                        "reconstruction_used": (
                            reconstruction_used
                        ),

                        "bounding_box": {
                            "x0": float(bbox.x0),
                            "y0": float(bbox.y0),
                            "x1": float(bbox.x1),
                            "y1": float(bbox.y1),
                        },
                    }
                )

    return {
        "metadata": {
            "file_name": pdf_path.name,
            "page_count": total_pages,
            "table_count": len(extracted_tables),
        },
        "tables": extracted_tables,
    }

