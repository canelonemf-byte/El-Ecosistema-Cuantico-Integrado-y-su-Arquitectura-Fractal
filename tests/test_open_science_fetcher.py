"""Pruebas unitarias offline para open_science_fetcher.py (sin llamadas de red)."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from src.bots.open_science_fetcher import (
    CSV_COLUMNS,
    deduplicate_records,
    export_verified_csv,
    parse_arxiv_response,
    parse_openalex_response,
)

MOCK_OPENALEX_JSON = json.dumps({
    "results": [
        {
            "id": "W1000001",
            "doi": "10.48550/arXiv.2401.00001",
            "title": "Magnon condensates in Bi:YIG thin films",
            "publication_year": 2024,
            "primary_location": {
                "license": "cc-by",
                "landing_page_url": "doi:10.48550/arXiv.2401.00001",
            },
            "authorships": [{"author": {"display_name": "A. Researcher"}}],
        },
        {
            "id": "W1000002",
            "doi": "10.1000/xyz.999",
            "title": "Ambiguous license nanophotonics study",
            "publication_year": 2025,
            "primary_location": {
                "license": "",
                "landing_page_url": "doi:10.1000/xyz.999",
            },
            "authorships": [{"author": {"display_name": "B. Author"}}],
        },
    ]
})

MOCK_ARXIV_XML = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>arxiv:2401.00001v1</id>
    <published>2024-01-05T10:00:00Z</published>
    <title>Magnon condensates in Bi:YIG thin films</title>
    <author><name>A. Researcher</name></author>
  </entry>
  <entry>
    <id>arxiv:2502.00002v1</id>
    <published>2025-02-10T12:00:00Z</published>
    <title>Variational quantum circuits for metamaterials</title>
    <author><name>C. Scientist</name></author>
    <arxiv:license>arxiv.org/licenses/nonexclusive-distrib/1.0/</arxiv:license>
  </entry>
</feed>
"""


class TestOpenScienceFetcher(unittest.TestCase):
    def test_deduplication_and_license_marking(self) -> None:
        oa_records = parse_openalex_response(MOCK_OPENALEX_JSON)
        ax_records = parse_arxiv_response(MOCK_ARXIV_XML)

        merged = deduplicate_records(ax_records + oa_records)
        self.assertEqual(len(merged), 3)

        by_id = {r["id_persistente"]: r for r in merged}
        self.assertEqual(
            by_id["10.1000/xyz.999"]["estado_verificacion"],
            "PENDIENTE_REVISION_LICENCIA",
        )
        self.assertEqual(
            by_id["10.1000/xyz.999"]["etiqueta_evidencia"],
            "[NO_CONFIRMADO: licencia_abierta]",
        )
        self.assertEqual(
            by_id["10.48550/arxiv.2401.00001"]["estado_verificacion"],
            "VERIFICADO_ABIERTA",
        )
        self.assertEqual(
            by_id["arXiv:2502.00002"]["estado_verificacion"],
            "VERIFICADO_ABIERTA",
        )

    def test_export_verified_csv_columns(self) -> None:
        records = deduplicate_records(parse_openalex_response(MOCK_OPENALEX_JSON))
        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_path = Path(tmp_dir) / "data" / "fuentes_abiertas_verificadas.csv"
            export_verified_csv(records, csv_path)
            self.assertTrue(csv_path.exists())

            with csv_path.open("r", encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                self.assertEqual(reader.fieldnames, CSV_COLUMNS)
                self.assertEqual(len(list(reader)), 2)


if __name__ == "__main__":
    unittest.main()
