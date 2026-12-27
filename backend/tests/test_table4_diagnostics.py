
import pymupdf

PDF_PATH = (
    "storage/documents/"
    "3f31c3bbef6340ab8b33c72f15350f42.pdf"
)

with pymupdf.open(PDF_PATH) as pdf:
    page = pdf[15]

    bbox = pymupdf.Rect(
        51.60,
        424.76,
        509.54,
        542.72,
    )

    words = page.get_text(
        "words",
        clip=bbox,
        sort=True,
    )

    print("\nTABLE 4 WORD COORDINATES")
    print("=" * 80)

    for word in sorted(
        words,
        key=lambda item: (item[1], item[0]),
    ):
        x0, y0, x1, y1, text = word[:5]

        print(
            f"x0={x0:7.2f} "
            f"y0={y0:7.2f} "
            f"x1={x1:7.2f} "
            f"y1={y1:7.2f} "
            f"text={text}"
        )
