"""Multi-agent research layer (M1 vertical slice).

Agents never produce numbers themselves: every quantity in an agent claim is a
reference to a deterministic tool output (agent.agents.tools). Agents receive a
point-in-time, licence-filtered evidence packet (agent.agents.evidence), answer
through a provider-neutral LLMProvider (agent.agents.providers), and their JSON
output is validated (agent.agents.validate) before it is accepted. Orchestration
is sequential with recorded dependencies (agent.agents.orchestrator)."""
