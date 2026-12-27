
import pymupdf


PDF_PATH = (
    "storage/documents/"
    "3f31c3bbef6340ab8b33c72f15350f42.pdf"
)

TARGET_PAGES = [2, 11, 16]

STRATEGIES = [
    "lines",
    "lines_strict",
    "text",
]


def main():

    print("\nTABLE DETECTION STRATEGY COMPARISON")
    print("=" * 60)

    with pymupdf.open(PDF_PATH) as pdf:

        for page_number in TARGET_PAGES:

            page = pdf[page_number - 1]

            print("\n" + "=" * 60)
            print("PAGE:", page_number)
            print("=" * 60)

            for strategy in STRATEGIES:

                print("\nSTRATEGY:", strategy)
                print("-" * 60)

                finder = page.find_tables(
                    strategy=strategy
                )

                print(
                    "Tables detected:",
                    len(finder.tables)
                )

                for index, table in enumerate(
                    finder.tables,
                    start=1,
                ):

                    rows = table.extract()

                    row_count = len(rows)

                    column_count = max(
                        (
                            len(row)
                            for row in rows
                        ),
                        default=0,
                    )

                    print(
                        f"\nTable {index}:"
                    )

                    print("Rows:", row_count)
                    print("Columns:", column_count)
                    print("Bounding box:", table.bbox)

                    for row in rows:
                        print(row)

    print("\nSTRATEGY COMPARISON COMPLETED")


if __name__ == "__main__":
    main()
