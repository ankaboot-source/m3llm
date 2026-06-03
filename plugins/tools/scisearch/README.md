# SciSearch - OpenWebUI Plugin

Scientific paper search and PDF download plugin for OpenWebUI using scimesh and Sci-Hub mirror.

## Features

- **Search** papers across arXiv, OpenAlex, Semantic Scholar, Scopus, CrossRef
- **Get** paper metadata by DOI or arXiv ID
- **Citations** - Get citation graph (papers citing/cited by)
- **Download** PDFs via Open Access or Sci-Hub mirror (sci-hub.africa)
- **BibTeX** - Generate BibTeX citations

## Installation

`scimesh` is optional and provides enhanced search features if installed manually
(Python >= 3.12 required). The plugin works without it using OpenAlex and arXiv APIs.

1. Create a new Tool in OpenWebUI:
   - Go to **Workspace** → **Tools** → **+ Add Tool**
   - Paste the contents of `scisearch.py`

## Configuration (Valves)

| Valve | Default | Description |
|-------|---------|-------------|
| `scihub_mirror` | https://sci-hub.africa | Sci-Hub mirror URL |
| `default_providers` | openalex,arxiv | Default search providers |
| `max_results` | 10 | Maximum results |
| `openalex_api_key` | (empty) | OpenAlex API key (optional) |
| `semantic_scholar_api_key` | (empty) | Semantic Scholar API key (optional) |

## Available Tools

### `search_papers(query, max_results, providers, output_format)`
Search for scientific papers.

```python
# Basic search
search_papers("attention")

# Search with filters
search_papers("TITLE(transformer) AND AUTHOR(vaswani)")
search_papers("YEAR:2020", providers="arxiv")
search_papers("DOI:10.1038/nature14539")
```

### `get_paper(doi, output_format)`
Get metadata by DOI.

```python
get_paper("10.1038/nature14539")
get_paper("arXiv:1706.03762")
```

### `get_citations(doi, direction, max_results)`
Get citation graph.

```python
get_citations("10.1038/nature14539", direction="in")  # citing this paper
get_citations("10.1038/nature14539", direction="out") # cited by this paper
```

### `download_pdf(doi, use_scihub)`
Download PDF.

```python
download_pdf("10.1038/nature14539", use_scihub=True)
```

### `get_bibtex(doi)`
Get BibTeX citation.

```python
get_bibtex("10.1038/nature14539")
```

### `get_scihub_url(doi)`
Check Sci-Hub availability.

```python
get_scihub_url("10.1038/nature14539")
```

## Query Syntax

scimesh supports Scopus-style queries:

| Syntax | Example |
|--------|---------|
| `TITLE(...)` | `TITLE(attention)` |
| `AUTHOR(...)` | `AUTHOR(vaswani)` |
| `DOI(...)` | `DOI(10.1038/...)` |
| `YEAR:YYYY` | `YEAR:2020` |
| `ALL(...)` | `ALL(protein folding)` |

## Testing

```bash
# Run all tests
pytest -v

# Run unit tests only
pytest -v -m unit

# Run integration tests only
pytest -v -m integration

# Run with coverage
pytest --cov=scisearch --cov-report=html
```

## Requirements

- Python 3.11+
- scimesh
- requests
- pydantic

## License

MIT