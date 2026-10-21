"""Research context dispatch: which deterministic tool registry and evidence items a bundle provides.

kind "equity_company" (default, the AAPL pipeline bundle) -> ToolRegistry + evidence_items.
kind "precomputed" (daily report and other pipelines) -> outputs and evidence built deterministically
upstream and stored in the bundle; this module only wraps them."""
from .tools import ToolOutput, ToolRegistry


class PrecomputedTools:
    def __init__(self, bundle: dict):
        self.b = bundle
        self.TOOLS = dict(bundle["tool_catalog"])
        self.outputs = {}
        for d in bundle["tool_outputs"]:
            o = ToolOutput(**d)
            if o.tool not in self.TOOLS:
                raise ValueError(f"tool {o.tool} not in catalog")
            if o.output_id in self.outputs:
                raise ValueError(f"duplicate output {o.output_id}")
            self.outputs[o.output_id] = o

    def for_tools(self, tools):
        unknown = set(tools) - set(self.TOOLS)
        if unknown:
            raise ValueError(f"unknown tools {unknown}")
        return [o for o in self.outputs.values() if o.tool in tools]


def tools_for(bundle: dict):
    return PrecomputedTools(bundle) if bundle.get("kind") == "precomputed" else ToolRegistry(bundle)


def evidence_for(bundle: dict) -> list[dict]:
    if bundle.get("kind") == "precomputed":
        return list(bundle.get("evidence", []))
    from .evidence import evidence_items
    return evidence_items(bundle)
