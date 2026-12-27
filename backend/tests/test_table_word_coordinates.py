
import pymupdf


PDF_PATH = (
    "storage/documents/"
    "3f31c3bbef6340ab8b33c72f15350f42.pdf"
)

TARGETS = {
    2: [
        (150, 280, 520, 380),
    ],
    11: [
        (180, 590, 530, 700),
    ],
    16: [
        (45, 420, 515, 550),
    ],
}


def main():

    with pymupdf.open(PDF_PATH) as pdf:

        for page_number, regions in TARGETS.items():

            page = pdf[page_number - 1]

            print("\n" + "=" * 70)
            print("PAGE:", page_number)
            print("=" * 70)

            words = page.get_text("words", sort=True)

            for region_index, region in enumerate(
                regions,
                start=1,
            ):

                x0, y0, x1, y1 = region

                selected_words = [
                    word
                    for word in words
                    if (
                        word[0] >= x0
                        and word[1] >= y0
                        and word[2] <= x1
                        and word[3] <= y1
                    )
                ]

                print("\nREGION:", region_index)
                print("Words found:", len(selected_words))

                for word in selected_words:

                    wx0, wy0, wx1, wy1, text = word[:5]

                    print(
                        f"y={wy0:7.2f} "
                        f"x={wx0:7.2f} "
                        f"text={text}"
                    )


if __name__ == "__main__":
    main()
