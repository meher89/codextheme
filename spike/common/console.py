import sys


def use_utf8_output() -> None:
    """La console Windows utilise parfois l'ancien encodage cp1252 : accents et ▶ ✓ planteraient."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")
