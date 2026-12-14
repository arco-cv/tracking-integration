"""Verifica se a tabela PROCEDA/OCOREN publicada coincide com o CSV."""

import csv
from html.parser import HTMLParser
from pathlib import Path


class OccurrenceTable(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.in_table_body = False
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tbody" and dict(attrs).get("id") == "ocorrencias-codigos":
            self.in_table_body = True
        elif self.in_table_body and tag == "tr":
            self.rows.append([])
        elif self.in_table_body and tag in ("td", "th"):
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if self.in_table_body and tag in ("td", "th") and self.cell is not None:
            self.rows[-1].append("".join(self.cell).strip())
            self.cell = None
        elif tag == "tbody":
            self.in_table_body = False


def main():
    docs = Path(__file__).resolve().parents[1] / "docs"
    with (docs / "ocoren_code_status.csv").open(encoding="utf-8", newline="") as file:
        reader = csv.reader(file, strict=True)
        header = next(reader, [])
        rows = list(reader)

    if len(header) != 2 or any(len(row) != 2 for row in rows):
        raise SystemExit("A tabela PROCEDA/OCOREN deve ter duas colunas.")
    if [row[0] for row in rows] != [f"{code:02}" for code in range(100)]:
        raise SystemExit("O CSV deve conter os códigos de 00 a 99 em sequência.")

    table = OccurrenceTable()
    table.feed((docs / "index.html").read_text(encoding="utf-8"))
    table.close()
    if table.rows != rows:
        raise SystemExit("A tabela no HTML diverge do CSV de códigos PROCEDA/OCOREN.")
    print("CSV e HTML contêm os mesmos 100 códigos PROCEDA/OCOREN.")


if __name__ == "__main__":
    main()
