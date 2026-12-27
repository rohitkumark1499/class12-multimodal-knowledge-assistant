
import pymupdf

PDF_PATH = (
    "storage/documents/"
    "3f31c3bbef6340ab8b33c72f15350f42.pdf"
)


def main():
    with pymupdf.open(PDF_PATH) as pdf:

        for page_number in [2, 11, 16]:

            page = pdf[page_number - 1]
            finder = page.find_tables()

            print("\n" + "=" * 75)
            print(f"PAGE {page_number}")
            print("=" * 75)

            for index, table in enumerate(
                finder.tables, start=1
            ):
                print(f"\nTABLE {index}")
                print("Bounding box:", table.bbox)
                print("Rows:", table.row_count)
                print("Columns:", table.col_count)

                print("\nCell boundaries:")

                for cell_index, cell in enumerate(
                    table.cells
                ):
                    if cell is not None:
                        print(
                            f"Cell {cell_index}: "
                            f"x0={cell[0]:.2f}, "
                            f"y0={cell[1]:.2f}, "
                            f"x1={cell[2]:.2f}, "
                            f"y1={cell[3]:.2f}"
                        )


if __name__ == "__main__":
    main()
