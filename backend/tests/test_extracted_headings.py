from pathlib import Path

from app.services.document_extraction import extract_pdf_document


PDF_PATH = Path(
    "storage/documents/36c5933f4649419482b8a2cc92330463.pdf"
)


def main():
    result = extract_pdf_document(PDF_PATH)

    print("\nEXTRACTED NUMBERED HEADINGS")
    print("=" * 80)

    headings = []

    for record in result["records"]:
        text = record["text"].strip()

        section_title = record.get("section_title")

        if section_title and section_title not in headings:
            headings.append(section_title)
            print(
                f"Page {record['page_number']:>3} | "
                f"{section_title}"
            )

    print("\nHEADING SUMMARY")
    print("=" * 80)

    for heading in headings:
        print(heading)

    print(f"\nTotal unique headings: {len(headings)}")


if __name__ == "__main__":
    main()