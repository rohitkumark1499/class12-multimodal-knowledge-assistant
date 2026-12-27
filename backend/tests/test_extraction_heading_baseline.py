from pathlib import Path

from app.services.document_extraction import extract_pdf_document


PDF_PATH = Path(
    "storage/documents/9eadf4e20b6e448984c5d41b411f954c.pdf"
)

TARGET_PAGES = {7, 8}


def main():
    print("=" * 90)
    print("EXTRACTION HEADING BASELINE")
    print("=" * 90)

    if not PDF_PATH.exists():
        raise FileNotFoundError(PDF_PATH)

    result = extract_pdf_document(PDF_PATH)

    matching_records = [
        record
        for record in result["records"]
        if record["page_number"] in TARGET_PAGES
    ]

    if not matching_records:
        raise AssertionError("No extraction records found for pages 7 and 8.")

    for record in matching_records:
        print("\n" + "-" * 90)
        print(f"Page          : {record.get('page_number')}")
        print(f"Paragraph     : {record.get('paragraph_index')}")
        print(f"Source order  : {record.get('source_order')}")
        print(f"Chapter title : {record.get('chapter_title')}")
        print(f"Section title : {record.get('section_title')}")
        print(f"Section path  : {record.get('section_path')}")
        print(f"Text          : {record.get('text')}")

    print("\n" + "=" * 90)
    print(f"Total records inspected: {len(matching_records)}")
    print("Baseline extraction completed.")
    print("=" * 90)


if __name__ == "__main__":
    main()