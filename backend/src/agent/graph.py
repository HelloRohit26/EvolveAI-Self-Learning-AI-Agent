"""EVOLVE AI LangGraph workflows.

Solve phase:  retrieve_memory -> planner -> executor -> evaluate --(fail, retries left)--> planner
                                                             \--(pass / out of retries)--> finalize
Learn phase:  reflect -> learn -> store_memory

`build_graph()` runs both phases (CLI, benchmark). The API runs the solve phase
to answer quickly and the learn phase in the background.
"""
from langgraph.graph import END, START, StateGraph

from src.agent.nodes import AgentNodes, AgentServices
from src.agent.state import AgentState


def _add_solve(workflow: StateGraph, nodes: AgentNodes) -> None:
    workflow.add_node("retrieve_memory", nodes.retrieve_memory)
    workflow.add_node("planner", nodes.planner)
    workflow.add_node("executor", nodes.executor)
    workflow.add_node("evaluate", nodes.evaluate)
    workflow.add_node("finalize", nodes.finalize)
    workflow.add_edge(START, "retrieve_memory")
    workflow.add_edge("retrieve_memory", "planner")
    workflow.add_edge("planner", "executor")
    workflow.add_edge("executor", "evaluate")
    workflow.add_conditional_edges(
        "evaluate", nodes.route_after_evaluate, {"retry": "planner", "finalize": "finalize"}
    )


def _add_learn(workflow: StateGraph, nodes: AgentNodes, entry: str) -> None:
    workflow.add_node("reflect", nodes.reflect)
    workflow.add_node("learn", nodes.learn)
    workflow.add_node("store_memory", nodes.store_memory)
    workflow.add_edge(entry, "reflect")
    workflow.add_edge("reflect", "learn")
    workflow.add_edge("learn", "store_memory")
    workflow.add_edge("store_memory", END)


def build_graph(services: AgentServices | None = None):
    """Full loop: solve + learn."""
    nodes = AgentNodes(services or AgentServices.create())
    workflow = StateGraph(AgentState)
    _add_solve(workflow, nodes)
    _add_learn(workflow, nodes, entry="finalize")
    return workflow.compile()


def build_solve_graph(services: AgentServices):
    nodes = AgentNodes(services)
    workflow = StateGraph(AgentState)
    _add_solve(workflow, nodes)
    workflow.add_edge("finalize", END)
    return workflow.compile()


def build_learn_graph(services: AgentServices):
    nodes = AgentNodes(services)
    workflow = StateGraph(AgentState)
    _add_learn(workflow, nodes, entry=START)
    return workflow.compile()
