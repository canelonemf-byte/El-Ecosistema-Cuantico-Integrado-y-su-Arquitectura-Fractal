"""
BOT-GITHUB-05 / ORQ-01: Pipeline de consulta y trazabilidad de literatura científica abierta
(OpenAlex API CC0 y arXiv API).

Reglas de seguridad legal integradas:
- Almacena exclusivamente metadatos bibliográficos estructurados y enlaces oficiales.
- Nunca descarga ni copia textos completos protegidos por copyright.
- Marca `PENDIENTE_REVISION_LICENCIA` ante licencias vacías o ambiguas.
"""

from __future__ import annotations

import csv
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

OPENALEX_API_URL = "https://api.openalex.org/works"
ARXIV_API_URL = "http://export.arxiv.org/api/query"

CSV_COLUMNS = [
    "id_persistente",
    "fuente",
    "titulo",
    "autores",
    "anio",
    "licencia_detectada",
    "url_oficial",
    "estado_verificacion",
    "etiqueta_evidencia",
]

OPEN_LICENSE_KEYWORDS = (
    "cc0",
    "cc-by",
    "cc by",
    "public-domain",
    "pd",
    "mit",
    "apache",
    "arxiv.org/licenses/nonexclusive-distrib",
    "arxiv.org/licenses/assumed-1991-2003",
)

AMBIGUOUS_OR_RESTRICTIVE = (
    "unknown",
    "unspecified",
    "other",
    "all-rights-reserved",
    "copyright",
    "publisher-specific",
)


def normalize_doi(raw_doi: str | None) -> str:
    """Normaliza un DOI eliminando prefijos URL y espacios."""
    if not raw_doi:
        return ""
    doi = raw_doi.strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if doi.lower().startswith(prefix):
            doi = doi[len(prefix):]
    return doi.lower()


def normalize_arxiv_id(raw_id: str | None) -> str:
    """Extrae el identificador canónico de arXiv sin sufijo de versión."""
    if not raw_id:
        return ""
    clean = raw_id.strip().rstrip("/")
    if "/abs/" in clean:
        clean = clean.split("/abs/")[-1]
    if clean.lower().startswith("arxiv:"):
        clean = clean[6:]
    if "v" in clean:
        base, _, ver = clean.rpartition("v")
        if ver.isdigit() and base:
            clean = base
    return clean.lower()


def canonical_dedup_key(record: dict[str, str]) -> str:
    """Genera clave única para deduplicar entre OpenAlex y arXiv."""
    pid = record.get("id_persistente", "").strip().lower()
    if pid.startswith("10.48550/arxiv."):
        return f"arxiv:{pid.split('10.48550/arxiv.')[-1]}"
    if pid.startswith("arxiv:"):
        return f"arxiv:{normalize_arxiv_id(pid)}"
    if pid.startswith("10."):
        return f"doi:{pid}"
    return f"url:{record.get('url_oficial', '').strip().lower()}"


def evaluate_license(raw_license: str | None) -> tuple[str, str, str]:
    """
    Evalúa la licencia detectada.
    Retorna (licencia_normalizada, estado_verificacion, etiqueta_evidencia).
    """
    lic = (raw_license or "").strip()
    lic_lower = lic.lower()

    if not lic_lower or any(tok in lic_lower for tok in AMBIGUOUS_OR_RESTRICTIVE):
        return (
            lic if lic else "NO_DECLARADA",
            "PENDIENTE_REVISION_LICENCIA",
            "[NO_CONFIRMADO: licencia_abierta]",
        )

    if any(ok in lic_lower for ok in OPEN_LICENSE_KEYWORDS):
        return lic, "VERIFICADO_ABIERTA", "[HECHO]"

    return lic, "PENDIENTE_REVISION_LICENCIA", "[NO_CONFIRMADO: licencia_abierta]"


def _http_get_text(
    url: str,
    user_agent: str = "ProyectoCuanticoMultiescala/0.3 (OpenScienceBot)",
    timeout_s: float = 15.0,
) -> str:
    """Ejecuta GET HTTP con manejo de errores y User-Agent identificable."""
    req = urllib.request.Request(url, headers={"User-Agent": user_agent})
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Error HTTP {exc.code} al consultar {url}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Error de red al consultar {url}: {exc.reason}") from exc


def parse_openalex_response(raw_json: str) -> list[dict[str, str]]:
    """Convierte respuesta JSON de OpenAlex (CC0) en registros normalizados sin texto completo."""
    payload: dict[str, Any] = json.loads(raw_json)
    records: list[dict[str, str]] = []

    for work in payload.get("results", []):
        doi = normalize_doi(work.get("doi"))
        openalex_id = (work.get("id") or "").strip()
        id_persistente = doi if doi else openalex_id

        primary_loc = work.get("primary_location") or {}
        best_oa = work.get("best_oa_location") or {}
        raw_license = primary_loc.get("license") or best_oa.get("license") or ""
        lic_norm, estado, etiqueta = evaluate_license(raw_license)

        authorships = work.get("authorships") or []
        authors_list = [
            (a.get("author") or {}).get("display_name", "").strip()
            for a in authorships
            if (a.get("author") or {}).get("display_name")
        ]

        url_oficial = (
            primary_loc.get("landing_page_url")
            or (f"https://doi.org/{doi}" if doi else openalex_id)
        )

        records.append({
            "id_persistente": id_persistente,
            "fuente": "OpenAlex (CC0)",
            "titulo": " ".join((work.get("title") or "").split()),
            "autores": "; ".join(authors_list) if authors_list else "NO_ESPECIFICADO",
            "anio": str(work.get("publication_year") or ""),
            "licencia_detectada": lic_norm,
            "url_oficial": url_oficial,
            "estado_verificacion": estado,
            "etiqueta_evidencia": etiqueta,
        })
    return records


def parse_arxiv_response(raw_xml: str) -> list[dict[str, str]]:
    """Convierte respuesta Atom XML de arXiv en registros normalizados sin descargar PDF."""
    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "arxiv": "http://arxiv.org/schemas/atom",
    }
    root = ET.fromstring(raw_xml)
    records: list[dict[str, str]] = []

    for entry in root.findall("atom:entry", ns):
        raw_id = (entry.findtext("atom:id", default="", namespaces=ns) or "").strip()
        arxiv_id = normalize_arxiv_id(raw_id)
        doi_elem = entry.find("arxiv:doi", ns)
        doi = normalize_doi(doi_elem.text if doi_elem is not None else "")
        id_persistente = doi if doi else f"arXiv:{arxiv_id}"

        title = " ".join((entry.findtext("atom:title", default="", namespaces=ns) or "").split())
        published = (entry.findtext("atom:published", default="", namespaces=ns) or "").strip()
        anio = published[:4] if len(published) >= 4 else ""

        authors = [
            (a.findtext("atom:name", default="", namespaces=ns) or "").strip()
            for a in entry.findall("atom:author", ns)
        ]
        authors = [a for a in authors if a]

        lic_elem = entry.find("arxiv:license", ns)
        raw_license = lic_elem.text.strip() if lic_elem is not None and lic_elem.text else ""
        lic_norm, estado, etiqueta = evaluate_license(raw_license)

        records.append({
            "id_persistente": id_persistente,
            "fuente": "arXiv API",
            "titulo": title,
            "autores": "; ".join(authors) if authors else "NO_ESPECIFICADO",
            "anio": anio,
            "licencia_detectada": lic_norm,
            "url_oficial": f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else raw_id,
            "estado_verificacion": estado,
            "etiqueta_evidencia": etiqueta,
        })
    return records


def deduplicate_records(records: list[dict[str, str]]) -> list[dict[str, str]]:
    """
    Deduplica registros por DOI o arXiv ID canónico.
    Prioriza registros con licencia verificada abierta si hay colisión entre fuentes.
    """
    by_key: dict[str, dict[str, str]] = {}
    for rec in records:
        key = canonical_dedup_key(rec)
        if key not in by_key:
            by_key[key] = rec
        else:
            current = by_key[key]
            if (
                current.get("estado_verificacion") == "PENDIENTE_REVISION_LICENCIA"
                and rec.get("estado_verificacion") == "VERIFICADO_ABIERTA"
            ):
                by_key[key] = rec
    return list(by_key.values())


def fetch_openalex(query: str, per_page: int = 10, mailto: str = "") -> list[dict[str, str]]:
    """Consulta OpenAlex API respetando parámetros de búsqueda."""
    params = {"search": query, "per-page": str(per_page)}
    if mailto:
        params["mailto"] = mailto
    url = f"{OPENALEX_API_URL}?{urllib.parse.urlencode(params)}"
    return parse_openalex_response(_http_get_text(url))


def fetch_arxiv(query: str, max_results: int = 10) -> list[dict[str, str]]:
    """Consulta arXiv API respetando formato de búsqueda Atom."""
    params = {
        "search_query": f"all:{query}",
        "start": "0",
        "max_results": str(max_results),
    }
    url = f"{ARXIV_API_URL}?{urllib.parse.urlencode(params)}"
    return parse_arxiv_response(_http_get_text(url))


def export_verified_csv(records: list[dict[str, str]], output_path: Path) -> Path:
    """Exporta los metadatos deduplicados a CSV con las columnas obligatorias."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for rec in records:
            writer.writerow({col: rec.get(col, "") for col in CSV_COLUMNS})
    return output_path


def run_open_science_pipeline(
    keywords: list[str],
    output_csv: Path = Path("data/fuentes_abiertas_verificadas.csv"),
    max_per_source: int = 10,
    rate_limit_s: float = 3.0,
    mailto: str = "",
) -> list[dict[str, str]]:
    """
    Ejecuta consultas secuenciales en OpenAlex y arXiv con pausa de tasa (`time.sleep`),
    deduplica resultados y exporta el CSV de trazabilidad.
    """
    all_records: list[dict[str, str]] = []
    for idx, kw in enumerate(keywords):
        if idx > 0:
            time.sleep(rate_limit_s)
        all_records.extend(fetch_openalex(kw, per_page=max_per_source, mailto=mailto))
        time.sleep(rate_limit_s)
        all_records.extend(fetch_arxiv(kw, max_results=max_per_source))

    deduped = deduplicate_records(all_records)
    export_verified_csv(deduped, output_csv)
    return deduped


if __name__ == "__main__":
    default_keywords = [
        "magnon Bose-Einstein condensate Bi:YIG",
        "quantum metamaterials effective metric",
    ]
    results = run_open_science_pipeline(default_keywords, max_per_source=5)
    print(f"Registros deduplicados exportados: {len(results)}")
