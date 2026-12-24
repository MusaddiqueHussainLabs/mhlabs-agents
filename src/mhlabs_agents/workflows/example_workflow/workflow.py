from langgraph.graph import StateGraph, START, END

from mhlabs_agents.shared.workflows.base_workflow import BaseWorkflow
from mhlabs_agents.shared.constants import (
    WORKFLOW_EXAMPLE,
    AGENT_EXAMPLE_RESEARCH,
    AGENT_EXAMPLE_WRITER,
    NODE_EXAMPLE_RESEARCH,
    NODE_EXAMPLE_WRITER,
    NODE_AGGREGATOR,
)
from mhlabs_agents.workflows.example_workflow.nodes import (
    make_example_research_node,
    make_example_writer_node,
    make_aggregator_node,
)


class ExampleWorkflow(BaseWorkflow):
    @property
    def workflow_name(self) -> str:
        return WORKFLOW_EXAMPLE

    @property
    def description(self) -> str:
        return "Runs example research followed by drafting a written summary from the findings."

    def _build_graph(self) -> StateGraph:
        from mhlabs_agents.shared.workflows.base_workflow import WorkflowState

        graph = StateGraph(WorkflowState)

        graph.add_node(
            NODE_EXAMPLE_RESEARCH,
            make_example_research_node(self._agents[AGENT_EXAMPLE_RESEARCH]),
        )
        graph.add_node(
            NODE_EXAMPLE_WRITER,
            make_example_writer_node(self._agents[AGENT_EXAMPLE_WRITER]),
        )
        graph.add_node(NODE_AGGREGATOR, make_aggregator_node())

        graph.add_edge(START, NODE_EXAMPLE_RESEARCH)
        graph.add_edge(NODE_EXAMPLE_RESEARCH, NODE_EXAMPLE_WRITER)
        graph.add_edge(NODE_EXAMPLE_WRITER, NODE_AGGREGATOR)
        graph.add_edge(NODE_AGGREGATOR, END)

        return graph
