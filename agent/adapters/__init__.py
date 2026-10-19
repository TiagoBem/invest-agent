"""Source adapters. Each adapter: URL builder(s), a pure parser returning
Observations (raises AdapterError on unexpected structure, never fills values),
and its contract id in agent.core.contracts."""


class AdapterError(Exception):
    pass
