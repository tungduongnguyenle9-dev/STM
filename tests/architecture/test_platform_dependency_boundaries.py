"""Dependency rules for LLM, tool, and orchestration components."""

import unittest
from pathlib import Path

from tests.architecture.test_dependency_boundaries import imported_modules

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = PROJECT_ROOT / "src"


class PlatformDependencyBoundaryTests(unittest.TestCase):
    def test_llm_domain_has_no_outer_dependency(self) -> None:
        forbidden = (
            "agent_llm.application",
            "agent_llm.bootstrap",
            "agent_llm.configuration",
            "agent_llm.infrastructure",
            "openai",
        )
        for path in (SRC_ROOT / "agent_llm" / "domain").glob("*.py"):
            imports = imported_modules(path)
            self.assertFalse(any(name.startswith(forbidden) for name in imports))

    def test_llm_application_has_no_concrete_provider_dependency(self) -> None:
        forbidden = ("agent_llm.infrastructure", "openai")
        root = SRC_ROOT / "agent_llm" / "application"
        for path in root.rglob("*.py"):
            imports = imported_modules(path)
            self.assertFalse(any(name.startswith(forbidden) for name in imports))

    def test_orchestration_does_not_import_infrastructure(self) -> None:
        root = SRC_ROOT / "agent_orchestration"
        for path in root.rglob("*.py"):
            imports = imported_modules(path)
            self.assertFalse(
                any(".infrastructure" in name for name in imports),
                f"{path.name} imports infrastructure: {imports}",
            )

    def test_openai_sdk_is_confined_to_openai_adapter(self) -> None:
        allowed = SRC_ROOT / "agent_llm" / "infrastructure" / "openai"
        for path in SRC_ROOT.rglob("*.py"):
            imports = imported_modules(path)
            if any(name == "openai" or name.startswith("openai.") for name in imports):
                self.assertTrue(path.is_relative_to(allowed), str(path))

    def test_core_llm_factory_has_no_concrete_provider_dependency(self) -> None:
        factory = SRC_ROOT / "agent_llm" / "bootstrap" / "factory.py"
        imports = imported_modules(factory)
        self.assertFalse(any(".infrastructure" in name for name in imports))

    def test_fastapi_is_confined_to_web_delivery_adapter(self) -> None:
        allowed = SRC_ROOT / "agent_web"
        for path in SRC_ROOT.rglob("*.py"):
            imports = imported_modules(path)
            imports_fastapi = any(
                name == "fastapi" or name.startswith("fastapi.")
                for name in imports
            )
            if imports_fastapi:
                self.assertTrue(path.is_relative_to(allowed), str(path))
