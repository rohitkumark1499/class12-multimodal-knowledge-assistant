import pymupdf

PDF_PATH = (
    "storage/documents/"
    "3f31c3bbef6340ab8b33c72f15350f42.pdf"
)

# Column boundaries based on the coordinates you supplied.
TABLE_CONFIG = {
    2: {
        "region": (150, 280, 520, 380),
        "column_boundaries": [260, 400],
    },
    11: {
        "region": (180, 590, 530, 700),
        "column_boundaries": [285, 390],
    },
    16: {
        "region": (45, 420, 515, 550),
        "column_boundaries": [160, 240, 380],
    },
}


def group_words_into_rows(words, tolerance=8.5):
    """
    Group words into logical rows.

    A row may contain:
    - normal text on the baseline
    - superscripts or subscripts
    - wrapped text within a cell

    The maximum vertical spread prevents adjacent data rows
    from being merged.
    """

    sorted_words = sorted(words, key=lambda word: (word[1], word[0]))
    rows = []

    for word in sorted_words:
        y = word[1]
        matching_row = None

        for row in rows:
            min_y = min(item[1] for item in row["words"])
            max_y = max(item[1] for item in row["words"])

            proposed_min = min(min_y, y)
            proposed_max = max(max_y, y)

            if proposed_max - proposed_min <= tolerance:
                matching_row = row
                break

        if matching_row is None:
            rows.append({
                "words": [word],
            })
        else:
            matching_row["words"].append(word)

    for row in rows:
        row["words"].sort(key=lambda word: (word[0], word[1]))

    rows.sort(
        key=lambda row: min(word[1] for word in row["words"])
    )

    return rows


def assign_words_to_columns(row_words, boundaries):
    """Assign words to columns using their horizontal coordinates."""

    columns = [[] for _ in range(len(boundaries) + 1)]

    for word in sorted(row_words, key=lambda item: item[0]):
        x = word[0]

        column_index = 0

        while (
            column_index < len(boundaries)
            and x >= boundaries[column_index]
        ):
            column_index += 1

        columns[column_index].append(word[4])

    return [" ".join(cell) for cell in columns]

def inspect_page_16_wrapped_text():
    with pymupdf.open(PDF_PATH) as pdf:
        page = pdf[15]

        words = page.get_text("words", sort=True)

        for word in words:
            x0, y0, x1, y1, text = word[:5]

            if (
                300 <= x0 <= 380
                and 490 <= y0 <= 515
            ):
                print(
                    f"text={text:<15} "
                    f"x0={x0:7.2f} "
                    f"y0={y0:7.2f} "
                    f"x1={x1:7.2f} "
                    f"y1={y1:7.2f}"
                )


def main():
    with pymupdf.open(PDF_PATH) as pdf:

        for page_number, config in TABLE_CONFIG.items():

            page = pdf[page_number - 1]
            x0, y0, x1, y1 = config["region"]

            words = [
                word
                for word in page.get_text("words", sort=True)
                if word[0] >= x0
                and word[1] >= y0
                and word[2] <= x1
                and word[3] <= y1
            ]

            rows = group_words_into_rows(words)

            print("\n" + "=" * 80)
            print(f"PAGE {page_number}")
            print("=" * 80)

            for row_index, row in enumerate(rows, start=1):

                cells = assign_words_to_columns(
                    row["words"],
                    config["column_boundaries"],
                )

                row_y = min(word[1] for word in row["words"])
                print(f"\nRow {row_index} | Y={row_y:.2f}")

                for column_index, cell in enumerate(cells, start=1):
                    print(f"  Column {column_index}: {cell}")


if __name__ == "__main__":
    main()
    inspect_page_16_wrapped_text()