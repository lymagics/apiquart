"""Sphinx configuration for the apiquart documentation."""

from importlib.metadata import PackageNotFoundError, version as _version

project = "apiquart"
author = "apiquart contributors"

try:
    release = _version("apiquart")
except PackageNotFoundError:  # pragma: no cover - docs built from a source tree
    release = "0.0.0"

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.intersphinx",
]

intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
    "quart": ("https://quart.palletsprojects.com/en/latest/", None),
    "pydantic": ("https://docs.pydantic.dev/latest/", None),
}

html_theme = "furo"
html_title = f"apiquart {release}"
