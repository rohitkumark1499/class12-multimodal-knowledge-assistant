
import re
import pymupdf

from pathlib import Path


NUMBERED_HEADING_PATTERN = re.compile(
    r"^\s*(\d+(?:\.\d+)+)\.?\s*(.*)$"
)

# These labels are retained as text but should not inherit
# numbered-section metadata.
NON_SECTION_LABELS = {
    "intext questions",
}


def _normalize_text(text: str) -> str:
    """Normalize whitespace for comparisons."""
    return re.sub(r"\s+", " ", text).strip()


def _is_bold(span: dict) -> bool:
    """Recognize bold, demi, semibold and similar font styles."""

    flags = span.get("flags", 0)
    font_name = span.get("font", "").lower()

    return bool(flags & 16) or any(
        style in font_name
        for style in ("bold", "demi", "semibold", "heavy", "black")
    )


def _get_line_bbox(line: dict) -> tuple | None:
    """Calculate the bounding box covering all spans in a line."""

    spans = line.get("spans", [])

    valid_boxes = [
        span.get("bbox")
        for span in spans
        if span.get("bbox") and len(span["bbox"]) == 4
    ]

    if not valid_boxes:
        return None

    return (
        min(box[0] for box in valid_boxes),
        min(box[1] for box in valid_boxes),
        max(box[2] for box in valid_boxes),
        max(box[3] for box in valid_boxes),
    )


def _get_line_text(line: dict) -> str:
    """Combine the text spans belonging to one line."""

    return _normalize_text(
        "".join(
            span.get("text", "")
            for span in line.get("spans", [])
        )
    )


def _overlap_ratio(box_a: tuple, box_b: tuple) -> float:
    """
    Calculate intersection relative to the smaller bounding box.

    This detects duplicated text whose bounding boxes are
    almost identical, including slightly shifted PDF text layers.
    """

    ax0, ay0, ax1, ay1 = box_a
    bx0, by0, bx1, by1 = box_b

    intersection_width = max(
        0,
        min(ax1, bx1) - max(ax0, bx0),
    )

    intersection_height = max(
        0,
        min(ay1, by1) - max(ay0, by0),
    )

    intersection = (
        intersection_width * intersection_height
    )

    area_a = max(0, ax1 - ax0) * max(0, ay1 - ay0)
    area_b = max(0, bx1 - bx0) * max(0, by1 - by0)

    smaller_area = min(area_a, area_b)

    if smaller_area <= 0:
        return 0.0

    return intersection / smaller_area


def _deduplicate_block_lines(block: dict) -> list:
    """
    Remove visually overlapping duplicate lines.

    If a complete line overlaps a shorter extracted fragment,
    prefer the line containing more text.
    """

    candidates = []

    for line in block.get("lines", []):
        text = _get_line_text(line)
        bbox = _get_line_bbox(line)

        if not text or bbox is None:
            continue

        candidates.append({
            "line": line,
            "text": text,
            "bbox": bbox,
        })

    # Process longer lines first so that a complete line such
    # as '5.3 Nomenclature' takes precedence over its fragments.
    candidates.sort(
        key=lambda item: (
            -len(item["text"]),
            item["bbox"][1],
            item["bbox"][0],
        )
    )

    kept = []

    for candidate in candidates:
        duplicate = False

        for existing in kept:
            overlap = _overlap_ratio(
                candidate["bbox"],
                existing["bbox"],
            )

            same_text = (
                candidate["text"].casefold()
                == existing["text"].casefold()
            )

            if same_text and overlap >= 0.50:
                duplicate = True
                break

            # A longer extracted line may contain shorter
            # fragments at the same visual location.
            if overlap >= 0.85:
                shorter = min(
                    candidate["text"],
                    existing["text"],
                    key=len,
                )
                longer = max(
                    candidate["text"],
                    existing["text"],
                    key=len,
                )

                if (
                    shorter.casefold() in longer.casefold()
                    and len(longer) > len(shorter)
                ):
                    duplicate = True
                    break

        if not duplicate:
            kept.append(candidate)

    # Restore reading order.
    kept.sort(
        key=lambda item: (
            item["bbox"][1],
            item["bbox"][0],
        )
    )

    return [item["line"] for item in kept]


def _collapse_repeated_fragment(text: str) -> str:
    """
    Collapse obvious repeated short fragments in heading text.

    Example:
        ofofofofof -> of
    """

    text = _normalize_text(text)

    match = re.fullmatch(
        r"(.{1,3})\1{2,}",
        text,
        flags=re.IGNORECASE,
    )

    if match:
        return match.group(1)

    return text


def _clean_heading_title(number: str, title: str) -> str:
    """Clean duplicated section numbers and repeated fragments."""

    title = _normalize_text(title)

    escaped_number = re.escape(number)

    title = re.sub(
        rf"^(?:{escaped_number}\s*)+",
        "",
        title,
        flags=re.IGNORECASE,
    )

    words = [
        _collapse_repeated_fragment(word)
        for word in title.split()
    ]

    title = " ".join(words)

    return title.strip(" .:-–—")


def detect_numbered_heading(block: dict) -> dict | None:
    """
    Detect numbered section headings using numbering and
    title typography.

    Supports:
    - Number and title on the same line.
    - Number and title on separate lines.
    - Multi-line titles.
    - Bold and distinctive larger heading fonts.

    Rejects numbered exercise prompts whose title is regular text.
    """

    if not isinstance(block, dict):
        return None

    lines = _deduplicate_block_lines(block)

    if not lines:
        return None

    heading_number = None
    title_parts = []
    title_spans = []

    for line_index, line in enumerate(lines):
        spans = line.get("spans", [])
        line_text = _get_line_text(line)

        if not line_text:
            continue

        if heading_number is None:
            match = NUMBERED_HEADING_PATTERN.fullmatch(line_text)

            if not match:
                return None

            heading_number = match.group(1)
            same_line_title = match.group(2).strip()

            if same_line_title:
                title_parts.append(same_line_title)

                # Exclude the number span from typography checks.
                for span in spans:
                    span_text = span.get("text", "").strip()

                    if (
                        span_text
                        and not re.fullmatch(
                            re.escape(heading_number) + r"\.?",
                            span_text,
                        )
                    ):
                        title_spans.append(span)

            else:
                # A number-only line can be followed by a title.
                continue

        else:
            title_parts.append(line_text)
            title_spans.extend(spans)

    if heading_number is None:
        return None

    section_name = _clean_heading_title(
        heading_number,
        " ".join(title_parts),
    )

    if not section_name:
        return None

    valid_title_spans = [
        span
        for span in title_spans
        if span.get("text", "").strip()
    ]

    if not valid_title_spans:
        return None

    all_title_spans_bold = all(
        _is_bold(span)
        for span in valid_title_spans
    )

    maximum_title_font_size = max(
        span.get("size", 0)
        for span in valid_title_spans
    )

    # Distinctive larger fonts support headings such as 5.3 and 5.4.
    large_heading_font = maximum_title_font_size >= 13

    if not all_title_spans_bold and not large_heading_font:
        return None

    return {
        "number": heading_number,
        "title": f"{heading_number} {section_name}",
        "path": heading_number,
    }


def extract_pdf_document(file_path: str | Path) -> dict:
    """
    Extract text and metadata from a PDF.

    Removes overlapping duplicate text lines, detects numbered
    headings and propagates section metadata to subsequent records.
    """

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"PDF file not found: {file_path}"
        )

    if not file_path.is_file():
        raise ValueError("The supplied path is not a file.")

    if file_path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported.")

    pdf = None

    try:
        pdf = pymupdf.open(file_path)

        if pdf.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported.")

        if pdf.page_count == 0:
            raise ValueError("PDF contains no pages.")

        metadata = pdf.metadata or {}

        pages = []
        records = []

        source_order = 0

        current_section_title = None
        current_section_path = None

        for page_index in range(pdf.page_count):
            page = pdf.load_page(page_index)

            page_number = page_index + 1
            page_height = page.rect.height

            page_dict = page.get_text("dict", sort=True)

            page_records = []

            for block in page_dict.get("blocks", []):

                if block.get("type") != 0:
                    continue

                # Remove overlapping duplicate lines before
                # building text or detecting a heading.
                clean_lines = _deduplicate_block_lines(block)

                text = "\n".join(
                    _get_line_text(line)
                    for line in clean_lines
                ).strip()

                if not text:
                    continue

                x0, y0, x1, y1 = block.get(
                    "bbox",
                    (0, 0, 0, 0),
                )

                normalized_text = _normalize_text(text).casefold()

                is_non_section_label = (
                    normalized_text in NON_SECTION_LABELS
                )

                # Intext Questions starts a separate, unnumbered content area.
                # Clear the previous section so exercise questions do not inherit it.
                if is_non_section_label:
                    current_section_title = None
                    current_section_path = None

                is_header_or_footer = (
                    y0 < 35
                    or y1 > page_height - 35
                )

                heading = None

                if not is_header_or_footer and not is_non_section_label:
                    heading = detect_numbered_heading({
                        "lines": clean_lines,
                    })

                if heading:
                    current_section_title = heading["title"]
                    current_section_path = heading["path"]

                source_order += 1

                # Decorative labels and running headers/footers
                # retain their text but receive no section metadata.
                exclude_section_metadata = (
                    is_header_or_footer
                    or is_non_section_label
                )

                record = {
                    "text": text,
                    "page_number": page_number,
                    "paragraph_index": len(page_records),
                    "source_order": source_order,
                    "element_type": "text",
                    "bounding_box": {
                        "x0": x0,
                        "y0": y0,
                        "x1": x1,
                        "y1": y1,
                    },
                    "chapter_title": None,
                    "section_title": (
                        None
                        if exclude_section_metadata
                        else current_section_title
                    ),
                    "section_path": (
                        None
                        if exclude_section_metadata
                        else current_section_path
                    ),
                }

                page_records.append(record)
                records.append(record)

            page_text = "\n\n".join(
                record["text"]
                for record in page_records
            )

            pages.append({
                "page_number": page_number,
                "text": page_text,
                "has_text": bool(page_text.strip()),
                "record_count": len(page_records),
            })

        return {
            "metadata": {
                "file_name": file_path.name,
                "title": metadata.get("title"),
                "author": metadata.get("author"),
                "subject": metadata.get("subject"),
                "page_count": pdf.page_count,
            },
            "pages": pages,
            "records": records,
        }

    finally:
        if pdf is not None:
            pdf.close()
