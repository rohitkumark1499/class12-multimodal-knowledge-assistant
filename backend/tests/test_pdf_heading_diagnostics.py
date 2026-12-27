
from pathlib import Path
import pymupdf


PDF_PATH = Path(
    "storage/documents/9eadf4e20b6e448984c5d41b411f954c.pdf"
)

OUTPUT_PATH = Path("storage/pdf_heading_diagnostics.txt")

TARGETS = {
    "5.3": ("5.3", "Nomenclature"),
    "5.4": ("5.4", "Isomerism"),
    "Intext Questions": ("Intext Questions",),
}


def get_block_text(block):
    return "\n".join(
        "".join(
            span.get("text", "")
            for span in line.get("spans", [])
        ).strip()
        for line in block.get("lines", [])
    ).strip()


def main():
    if not PDF_PATH.exists():
        raise FileNotFoundError(PDF_PATH.resolve())

    output = []

    pdf = pymupdf.open(PDF_PATH)

    try:
        for page_index in range(pdf.page_count):
            page = pdf.load_page(page_index)
            page_dict = page.get_text("dict", sort=True)

            for block_index, block in enumerate(
                page_dict.get("blocks", [])
            ):
                if block.get("type") != 0:
                    continue

                block_text = get_block_text(block)
                normalized = " ".join(block_text.split()).lower()

                for target_name, keywords in TARGETS.items():
                    if not all(
                        keyword.lower() in normalized
                        for keyword in keywords
                    ):
                        continue

                    output.append("\n" + "=" * 80)
                    output.append(
                        f"TARGET: {target_name} | "
                        f"PAGE: {page_index + 1} | "
                        f"BLOCK: {block_index}"
                    )
                    output.append(
                        f"BLOCK BBOX: {block.get('bbox')}"
                    )
                    output.append(f"BLOCK TEXT: {block_text}")

                    for line_index, line in enumerate(
                        block.get("lines", [])
                    ):
                        line_text = "".join(
                            span.get("text", "")
                            for span in line.get("spans", [])
                        ).strip()

                        output.append(
                            f"\nLINE {line_index}: {line_text}"
                        )

                        for span_index, span in enumerate(
                            line.get("spans", [])
                        ):
                            output.append(
                                f"  SPAN {span_index}: "
                                f"text={span.get('text')!r}, "
                                f"font={span.get('font')!r}, "
                                f"size={span.get('size')}, "
                                f"flags={span.get('flags')}, "
                                f"bbox={span.get('bbox')}"
                            )

        OUTPUT_PATH.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        OUTPUT_PATH.write_text(
            "\n".join(output),
            encoding="utf-8",
        )

        print("Diagnostics completed.")
        print(f"Output file: {OUTPUT_PATH.resolve()}")
        print(f"Matching blocks: {sum(line.startswith('TARGET:') for line in output)}")

    finally:
        pdf.close()


if __name__ == "__main__":
    main()
