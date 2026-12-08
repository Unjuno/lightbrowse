import ast
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "lightbrowse"


def _runtime_import_graph() -> dict[str, set[str]]:
    paths = sorted(PACKAGE.glob("*.py"))
    modules = {path.stem for path in paths if path.name != "__init__.py"}
    graph = {module: set() for module in modules}

    for path in paths:
        if path.name == "__init__.py":
            continue
        source_module = path.stem
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            targets: set[str] = set()
            if isinstance(node, ast.ImportFrom):
                if node.level and node.module:
                    targets.add(node.module.split(".", 1)[0])
                elif node.level and not node.module:
                    targets.update(alias.name for alias in node.names)
                elif node.module == "lightbrowse":
                    targets.update(alias.name for alias in node.names)
                elif node.module and node.module.startswith("lightbrowse."):
                    targets.add(node.module.removeprefix("lightbrowse.").split(".", 1)[0])
            elif isinstance(node, ast.Import):
                targets.update(
                    alias.name.removeprefix("lightbrowse.").split(".", 1)[0]
                    for alias in node.names
                    if alias.name.startswith("lightbrowse.")
                )
            graph[source_module].update(target for target in targets if target in modules)
    return graph


def _find_cycles(graph: dict[str, set[str]]) -> list[tuple[str, ...]]:
    finished: set[str] = set()
    active: list[str] = []
    cycles: set[tuple[str, ...]] = set()

    def visit(module: str) -> None:
        if module in active:
            cycle = active[active.index(module):] + [module]
            cycles.add(tuple(cycle))
            return
        if module in finished:
            return
        active.append(module)
        for dependency in sorted(graph[module]):
            visit(dependency)
        active.pop()
        finished.add(module)

    for module in sorted(graph):
        visit(module)
    return sorted(cycles)


class ArchitectureBoundaryTests(unittest.TestCase):
    def test_runtime_modules_have_no_import_cycles(self):
        graph = _runtime_import_graph()
        cycles = _find_cycles(graph)
        self.assertFalse(cycles, f"Runtime import cycles: {cycles}")

    def test_shared_action_contracts_do_not_import_orchestration(self):
        source = (PACKAGE / "agent_loop_types.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        forbidden = {"agent_loop", "browser_actions"}
        dependencies = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level and node.module:
                dependencies.add(node.module.split(".", 1)[0])
        self.assertFalse(
            dependencies & forbidden,
            f"Shared action contracts depend on orchestration: {sorted(dependencies & forbidden)}",
        )

    def test_runtime_contract_consumers_import_types_without_loop_facade(self):
        offenders = []
        for path in PACKAGE.glob("*.py"):
            if path.name in {"__init__.py", "agent_loop.py"}:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.ImportFrom) or not node.level or node.module != "agent_loop":
                    continue
                names = {alias.name for alias in node.names}
                if names - {"AgentLoop"}:
                    offenders.append(f"{path.name}: {', '.join(sorted(names - {'AgentLoop'}))}")
        self.assertFalse(
            offenders,
            "Runtime modules import shared contracts through the loop facade: "
            + "; ".join(offenders),
        )

    def test_runtime_code_uses_goal_owner_modules_not_compatibility_facade(self):
        offenders = []
        for path in PACKAGE.glob("*.py"):
            if path.name in {"__init__.py", "live_goal_verifier.py"}:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    if node.module.endswith("live_goal_verifier"):
                        offenders.append(path.name)
                elif isinstance(node, ast.Import):
                    if any(alias.name.endswith("live_goal_verifier") for alias in node.names):
                        offenders.append(path.name)
        self.assertFalse(
            offenders,
            f"Runtime modules still import the compatibility facade: {sorted(offenders)}",
        )


if __name__ == "__main__":
    unittest.main()
