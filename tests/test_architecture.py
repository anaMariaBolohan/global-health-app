"""Automated architectural dependency-rule checks (Lab 3, Task 3.4)."""

from __future__ import annotations

import ast
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent / "app"

FORBIDDEN_IN_LOWER_LAYERS = ("fastapi", "app.controllers", "app.dependencies")


def imported_modules(path: Path) -> set[str]:
    """Names of the modules imported by one Python file."""
    modules: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def _violates(module_name: str, forbidden: tuple[str, ...]) -> bool:
    return any(
        module_name == prefix or module_name.startswith(f"{prefix}.")
        for prefix in forbidden
    )


def _lower_layer_files() -> list[Path]:
    files = [APP_DIR / "domain.py"]
    files.extend(sorted((APP_DIR / "repositories").glob("*.py")))
    files.extend(sorted((APP_DIR / "services").glob("*.py")))
    files.extend(sorted((APP_DIR / "ml").glob("*.py")))
    return files


def test_lower_layers_never_import_presentation_or_fastapi() -> None:
    """domain, repositories, and services must not depend on fastapi, controllers, or dependencies."""
    violations: list[str] = []
    for path in _lower_layer_files():
        for mod in sorted(imported_modules(path)):
            if _violates(mod, FORBIDDEN_IN_LOWER_LAYERS):
                rel = path.relative_to(APP_DIR.parent)
                violations.append(f"{rel} imports forbidden module '{mod}'")

    assert not violations, "Dependency rule violated:\n" + "\n".join(violations)


def test_domain_and_repositories_never_import_services() -> None:
    """Dependencies point strictly downward: domain and repositories must not import services."""
    files = [APP_DIR / "domain.py", *sorted((APP_DIR / "repositories").glob("*.py"))]
    violations: list[str] = []
    for path in files:
        for mod in sorted(imported_modules(path)):
            if _violates(mod, ("app.services",)):
                rel = path.relative_to(APP_DIR.parent)
                violations.append(f"{rel} imports upper layer '{mod}'")

    assert not violations, "Downward dependency rule violated:\n" + "\n".join(violations)
