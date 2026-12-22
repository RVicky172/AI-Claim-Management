"""The agent: load → extract → check → compare → report, with one way back from check to extract. Built with LangGraph.

Only this file knows LangGraph. Its state lives during one request and is stored nowhere.
"""

import asyncio
import operator
import time
from collections.abc import Awaitable, Callable, Sequence
from typing import Annotated, Any, Literal, Protocol, TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from ai_pre_adjudication.compare import Claimed, compare
from ai_pre_adjudication.documents import Document, Reference
from ai_pre_adjudication.errors import model_unavailable
from ai_pre_adjudication.facts import Facts, Reading, Seen, Step, to_facts

SECOND_CALL_NEEDS = 10.0  # seconds left, otherwise it is not worth starting


class Reader(Protocol):
    model: str
    prompt_version: str

    async def read(self, claim_type: str, documents: list[Document], deadline: float) -> Reading: ...


class Store(Protocol):
    async def fetch(self, references: Sequence[Reference]) -> list[Document]: ...


class State(TypedDict, total=False):
    claim_type: str
    references: Sequence[Reference]
    claimed: Claimed | None
    deadline: float
    documents: list[Document]
    attempts: int
    seen: Seen | None
    facts: Facts
    trace: Annotated[list[Step], operator.add]


type Work = Callable[[State], Awaitable[dict[str, Any]]]


class Agent:
    def __init__(self, store: Store, reader: Reader) -> None:
        self._store, self._reader = store, reader
        graph = StateGraph(State)
        steps: dict[str, Work] = {
            "load": self._load,
            "extract": self._extract,
            "check": self._check,
            "compare": self._compare,
            "report": self._report,
        }
        for name, work in steps.items():
            graph.add_node(name, _traced(name, work))  # type: ignore[call-overload]  # its types want a named `state`
        graph.add_edge(START, "load")
        graph.add_edge("load", "extract")
        graph.add_edge("extract", "check")
        graph.add_conditional_edges("check", _after_check, ["extract", "compare"])
        graph.add_edge("compare", "report")
        graph.add_edge("report", END)
        self._graph = graph.compile()

    async def run(
        self, claim_type: str, references: Sequence[Reference], claimed: Claimed | None, deadline: float
    ) -> Facts:
        """`deadline` is a time of the event loop. Raises a Problem if there is no usable answer."""
        start: State = {
            "claim_type": claim_type,
            "references": references,
            "claimed": claimed,
            "deadline": deadline,
            "attempts": 0,
            "trace": [],
        }
        # LangSmith comes with LangGraph and would send every step, documents included, to an outside service if
        # an environment variable said so. This wins over the variables.
        with tracing_context(enabled=False):
            end = await self._graph.ainvoke(start)
        facts: Facts = end["facts"]
        return facts.model_copy(update={"trace": end["trace"]})

    async def _load(self, state: State) -> dict[str, Any]:
        return {"documents": await self._store.fetch(state["references"])}

    async def _extract(self, state: State) -> dict[str, Any]:
        """Gets the documents and the type of claim only, never what the claimant said."""
        reading = await self._reader.read(state["claim_type"], state["documents"], state["deadline"])
        return {
            "seen": reading.seen,
            "attempts": state["attempts"] + 1,
            "tokens": (reading.input_tokens, reading.output_tokens),
        }

    async def _check(self, state: State) -> dict[str, Any]:
        if state["seen"] is not None:
            return {}
        left = state["deadline"] - asyncio.get_running_loop().time()
        if state["attempts"] > 1 or left < SECOND_CALL_NEEDS:
            raise model_unavailable()
        return {"result": "WRONG_FORM"}

    async def _compare(self, state: State) -> dict[str, Any]:
        assert state["seen"] is not None  # checked by the step before
        facts = to_facts(state["seen"], self._reader.model, self._reader.prompt_version)
        claimed = state["claimed"]
        return {"facts": facts.model_copy(update={"comparison": compare(claimed, facts) if claimed else []})}

    async def _report(self, state: State) -> dict[str, Any]:
        """Checks the whole answer once more before it leaves."""
        return {"facts": Facts.model_validate(state["facts"].model_dump())}


def _after_check(state: State) -> Literal["extract", "compare"]:
    return "extract" if state["seen"] is None else "compare"


def _traced(name: str, work: Work) -> Work:
    """Adds one line to the trace: numbers and fixed words only, never text from a document."""

    async def step(state: State) -> dict[str, Any]:
        started = time.perf_counter()
        update = await work(state)
        tokens = update.pop("tokens", (None, None))
        result = update.pop("result", "OK")
        # The step itself counts an extraction; check belongs to the extraction before it.
        attempt = update.get("attempts", state["attempts"]) if name in ("extract", "check") else 1
        line = Step(
            step=name,
            attempt=attempt,
            result=result,
            duration_ms=round((time.perf_counter() - started) * 1000),
            input_tokens=tokens[0],
            output_tokens=tokens[1],
        )
        return {**update, "trace": [line]}

    return step
