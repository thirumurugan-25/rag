import sys

import pdfplumber

with pdfplumber.open(sys.argv[1]) as pdf:
    for number, page in enumerate(pdf.pages, 1):
        tables = page.extract_tables()
        print("page", number, "tables found:", len(tables))
        for table in tables:
            for row in table:
                print("   ", row)
