from langgraph.graph import END, START, StateGraph

from mhlabs_agents.shared.constants import NODE_AGGREGATOR
from mhlabs_agents.shared.workflows.base_workflow import BaseWorkflow, WorkflowState
from mhlabs_agents.shared.workflows.workflow_node import make_agent_node, make_aggregator_node


class SequentialWorkflow(BaseWorkflow):
    """
    Generic workflow that runs the agents named in its WorkflowDocument.nodes one after another,
    then the aggregator. Built from stored data, so a WorkflowSpec needs no subclass.
    """

    @property
    def workflow_name(self) -> str:
        return self._definition.workflow_name

    @property
    def description(self) -> str:
        return self._definition.description

    def _build_graph(self) -> StateGraph:
        graph = StateGraph(WorkflowState)
        nodes = [n for n in self._definition.nodes if n.enabled and n.agent_name and n.node_name != NODE_AGGREGATOR]
        previous: tuple[str, str] | None = None
        last: str = START  # type: ignore[assignment]
        for node in nodes:
            graph.add_node(
                node.node_name,
                make_agent_node(
                    self._agents[node.agent_name],
                    node.agent_name,
                    node.node_name,
                    self.workflow_name,
                    previous,
                ),
            )
            graph.add_edge(last, node.node_name)
            previous = (node.node_name, node.agent_name)
            last = node.node_name
        graph.add_node(NODE_AGGREGATOR, make_aggregator_node())
        graph.add_edge(last, NODE_AGGREGATOR)
        graph.add_edge(NODE_AGGREGATOR, END)
        return graph
