import importlib.util
import logging
from pathlib import Path

from broflixx.providers.base import Provider

log = logging.getLogger(__name__)


def load_providers(directory: Path | None = None) -> list[Provider]:
    """Load Provider subclasses from each Python file; isolate bad modules."""
    directory = directory or Path(__file__).parent
    found: list[Provider] = []
    for path in sorted(directory.glob("*.py")):
        if path.name.startswith("_") or path.name in {"base.py", "discovery.py"}:
            continue
        try:
            spec = importlib.util.spec_from_file_location(f"broflixx.dynamic_{path.stem}", path)
            if not spec or not spec.loader:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            for value in vars(module).values():
                if isinstance(value, type) and issubclass(value, Provider) and value is not Provider:
                    found.append(value())
        except Exception as exc:  # provider failures must not take down the app
            log.warning("Skipping provider %s: %s", path.name, exc)
    return found
