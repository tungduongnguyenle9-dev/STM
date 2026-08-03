"""Static dependency-boundary tests from stm_architecture.md."""

import ast
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_ROOT = PROJECT_ROOT / "src" / "agent_stm"


def imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


class DependencyBoundaryTests(unittest.TestCase):
    def test_domain_does_not_depend_on_outer_layers(self) -> None:
        forbidden = (
            "agent_stm.application",
            "agent_stm.bootstrap",
            "agent_stm.configuration",
            "agent_stm.infrastructure",
        )
        for path in (PACKAGE_ROOT / "domain").glob("*.py"):
            with self.subTest(path=path.name):
                imports = imported_modules(path)
                self.assertFalse(
                    any(module.startswith(forbidden) for module in imports),
                    f"{path} imports an outer layer: {imports}",
                )

    def test_application_does_not_depend_on_infrastructure(self) -> None:
        forbidden = (
            "agent_stm.bootstrap",
            "agent_stm.configuration",
            "agent_stm.infrastructure",
        )
        for path in (PACKAGE_ROOT / "application").rglob("*.py"):
            with self.subTest(path=path.relative_to(PACKAGE_ROOT)):
                imports = imported_modules(path)
                self.assertFalse(
                    any(module.startswith(forbidden) for module in imports),
                    f"{path} imports infrastructure: {imports}",
                )

    def test_configuration_does_not_construct_infrastructure(self) -> None:
        forbidden = (
            "agent_stm.bootstrap",
            "agent_stm.infrastructure",
        )
        for path in (PACKAGE_ROOT / "configuration").rglob("*.py"):
            with self.subTest(path=path.relative_to(PACKAGE_ROOT)):
                imports = imported_modules(path)
                self.assertFalse(
                    any(module.startswith(forbidden) for module in imports),
                    f"{path} imports concrete infrastructure: {imports}",
                )

    def test_redis_client_is_constructed_only_in_redis_backend(self) -> None:
        backend = PACKAGE_ROOT / "infrastructure" / "redis" / "backend.py"
        for path in PACKAGE_ROOT.rglob("*.py"):
            with self.subTest(path=path.relative_to(PACKAGE_ROOT)):
                source = path.read_text(encoding="utf-8")
                self.assertNotIn("Redis.from_url(", source)
                if path != backend:
                    self.assertNotIn("Redis(**", source)

    def test_core_factory_has_no_concrete_backend_dependency(self) -> None:
        factory = PACKAGE_ROOT / "bootstrap" / "factory.py"
        imports = imported_modules(factory)
        self.assertFalse(
            any(
                module == "redis" or module.startswith("agent_stm.infrastructure")
                for module in imports
            ),
            f"Core factory imports a concrete backend: {imports}",
        )

    def test_top_level_package_does_not_import_redis_plugin(self) -> None:
        package_init = PACKAGE_ROOT / "__init__.py"
        imports = imported_modules(package_init)
        self.assertFalse(
            any(module.startswith("agent_stm.infrastructure") for module in imports),
            f"Top-level package imports concrete infrastructure: {imports}",
        )

    def test_repository_interface_does_not_expose_redis(self) -> None:
        interface = PACKAGE_ROOT / "application" / "interfaces" / "memory_repository.py"
        imports = imported_modules(interface)
        self.assertFalse(
            any(module.startswith("redis") for module in imports),
            f"Repository interface exposes Redis: {imports}",
        )
        self.assertNotIn(
            "redis",
            interface.read_text(encoding="utf-8").lower(),
        )

    def test_memory_manager_does_not_import_redis_adapter(self) -> None:
        manager = PACKAGE_ROOT / "application" / "memory_manager.py"
        imports = imported_modules(manager)
        self.assertNotIn(
            "agent_stm.infrastructure.redis.redis_memory_repository",
            imports,
        )
