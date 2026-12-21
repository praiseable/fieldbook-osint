"""Compatibility launcher for the dedicated SerpApi paste dialog."""
import runpy
from pathlib import Path
runpy.run_path(str(Path(__file__).with_name("provider_entry.pyw")),run_name="__main__")
