from __future__ import annotations

import ast

from agentready.evidence.base import EvidenceBundle, EvidenceFact, EvidenceKind


class SourceCodeEvidenceProvider:
    name = "source_code"

    def collect(self, dataset) -> EvidenceBundle:
        facts = []
        for filename, text in dataset.source_files.items():
            tree = ast.parse(text, filename)
            functions = {node.name: node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
            for function, node in functions.items():
                for sub in ast.walk(node):
                    if not isinstance(sub, ast.Assign) or not isinstance(sub.value, ast.Subscript):
                        continue
                    # Deterministic fact: local/persisted field assigned from request input.
                    if isinstance(sub.value.value, ast.Name) and sub.value.value.id in {"request", "args", "payload"}:
                        key = _constant_slice(sub.value)
                        for target in sub.targets:
                            persisted = _target_field(target)
                            if key and persisted:
                                facts.append(EvidenceFact(provider=self.name, kind=EvidenceKind.FIELD_MAPPING, source_ref=f"{filename}:{sub.lineno}", text=f"{function}.{key} is assigned to persisted field {persisted}", subject_tool=function, source_field=key, target_field=persisted, confidence=.97, deterministic=True))
            # Join persisted aliases to lookup request fields without pretending this is a compiler.
            writes = [f for f in facts if f.source_ref.startswith(filename) and f.kind == EvidenceKind.FIELD_MAPPING]
            for lookup, node in functions.items():
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Compare):
                        names = [n for n in ast.walk(sub) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
                        request_fields = [_constant_slice(n) for n in ast.walk(sub) if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) and n.value.id in {"request", "args", "payload"}]
                        for write in writes:
                            if any(n.value == write.target_field for n in names):
                                for field in filter(None, request_fields):
                                    facts.append(EvidenceFact(provider=self.name, kind=EvidenceKind.VERIFICATION, source_ref=f"{filename}:{sub.lineno}", text=f"{write.subject_tool}.{write.source_field} -> persisted {write.target_field} -> {lookup}.{field}", subject_tool=write.subject_tool, source_field=write.source_field, target_tool=lookup, target_field=field, confidence=.94, deterministic=True))
        return EvidenceBundle(facts=facts)


def _constant_slice(node: ast.Subscript) -> str | None:
    return str(node.slice.value) if isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str) else None


def _target_field(node: ast.expr) -> str | None:
    if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
        return node.slice.value
    if isinstance(node, ast.Name):
        return node.id
    return None

