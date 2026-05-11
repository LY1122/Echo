"""NetworkX adapter implementing GraphStore.

Per-tenant graphs partition by `(user_id, pet_id)` namespace prefixed into the
node id. Production drop-in: write `Neo4jGraphStore(GraphStore)` keeping
identical method shapes.
"""
from __future__ import annotations

import pickle
from pathlib import Path

import networkx as nx

from ..config import settings
from ..core import get_logger
from ..core.interfaces import GraphStore
from ..core.schemas import GraphEdge, GraphNode

logger = get_logger(__name__)


def _ns(user_id: str, pet_id: str, node_id: str) -> str:
    return f"{user_id}::{pet_id}::{node_id}"


class NetworkXGraphStore(GraphStore):
    def __init__(self, persist_path: str | None = None) -> None:
        self._path = Path(persist_path or settings.graph_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._g: nx.MultiDiGraph = self._load()
        logger.info(
            "graph_initialized", path=str(self._path),
            nodes=self._g.number_of_nodes(), edges=self._g.number_of_edges(),
        )

    def _load(self) -> nx.MultiDiGraph:
        if self._path.exists():
            try:
                with self._path.open("rb") as f:
                    g = pickle.load(f)
                if isinstance(g, nx.MultiDiGraph):
                    return g
            except Exception as e:  # pragma: no cover
                logger.warning("graph_load_failed", error=str(e))
        return nx.MultiDiGraph()

    def persist(self) -> None:
        with self._path.open("wb") as f:
            pickle.dump(self._g, f)
        logger.info(
            "graph_persisted", path=str(self._path),
            nodes=self._g.number_of_nodes(), edges=self._g.number_of_edges(),
        )

    def add_node(self, node: GraphNode) -> None:
        nid = _ns(node.user_id, node.pet_id, node.node_id)
        self._g.add_node(
            nid,
            node_type=node.node_type,
            label=node.label,
            user_id=node.user_id,
            pet_id=node.pet_id,
            **(node.properties or {}),
        )

    def add_edge(self, edge: GraphEdge) -> None:
        s = _ns(edge.user_id, edge.pet_id, edge.src)
        d = _ns(edge.user_id, edge.pet_id, edge.dst)
        self._g.add_edge(s, d, key=edge.edge_type, edge_type=edge.edge_type, **(edge.properties or {}))

    def neighbors(
        self,
        node_id: str,
        edge_types: list[str] | None = None,
        hops: int = 1,
    ) -> list[GraphNode]:
        if node_id not in self._g:
            return []
        out: list[GraphNode] = []
        seen = {node_id}
        frontier = [node_id]
        for _ in range(hops):
            next_frontier: list[str] = []
            for n in frontier:
                for _, dst, data in self._g.out_edges(n, data=True):
                    if edge_types and data.get("edge_type") not in edge_types:
                        continue
                    if dst in seen:
                        continue
                    seen.add(dst)
                    next_frontier.append(dst)
                for src, _, data in self._g.in_edges(n, data=True):
                    if edge_types and data.get("edge_type") not in edge_types:
                        continue
                    if src in seen:
                        continue
                    seen.add(src)
                    next_frontier.append(src)
            frontier = next_frontier
        for nid in seen - {node_id}:
            d = self._g.nodes[nid]
            out.append(
                GraphNode(
                    node_id=nid.split("::", 2)[-1],
                    node_type=d.get("node_type", "Pet"),
                    label=d.get("label", nid),
                    user_id=d.get("user_id", ""),
                    pet_id=d.get("pet_id", ""),
                    properties={k: v for k, v in d.items() if k not in {"node_type", "label", "user_id", "pet_id"}},
                )
            )
        return out

    def find_by_type_and_label(
        self, user_id: str, pet_id: str, node_type: str, label: str
    ) -> GraphNode | None:
        for nid, data in self._g.nodes(data=True):
            if (
                data.get("user_id") == user_id
                and data.get("pet_id") == pet_id
                and data.get("node_type") == node_type
                and data.get("label") == label
            ):
                return GraphNode(
                    node_id=nid.split("::", 2)[-1],
                    node_type=node_type,
                    label=label,
                    user_id=user_id,
                    pet_id=pet_id,
                )
        return None

    def diaries_mentioning(self, user_id: str, pet_id: str, label: str) -> list[str]:
        diary_ids: set[str] = set()
        for nid, data in self._g.nodes(data=True):
            if (
                data.get("user_id") == user_id
                and data.get("pet_id") == pet_id
                and data.get("label") == label
            ):
                # find diary entries pointing into this label node
                for src, _ in self._g.in_edges(nid):
                    src_data = self._g.nodes[src]
                    if src_data.get("node_type") == "DiaryEntry":
                        diary_ids.add(src_data.get("label", src))
        return sorted(diary_ids)

    def grounding_whitelist(self, user_id: str, pet_id: str) -> dict[str, list[str]]:
        out: dict[str, set[str]] = {
            "Place": set(),
            "Activity": set(),
            "Person": set(),
            "Emotion": set(),
        }
        for _, data in self._g.nodes(data=True):
            if data.get("user_id") != user_id or data.get("pet_id") != pet_id:
                continue
            t = data.get("node_type")
            if t in out:
                out[t].add(data.get("label"))
        return {k: sorted(v) for k, v in out.items()}

    def to_dict(self, user_id: str, pet_id: str) -> dict:
        nodes = []
        edges = []
        for nid, data in self._g.nodes(data=True):
            if data.get("user_id") != user_id or data.get("pet_id") != pet_id:
                continue
            nodes.append(
                {
                    "id": nid.split("::", 2)[-1],
                    "type": data.get("node_type"),
                    "label": data.get("label"),
                }
            )
        for s, d, data in self._g.edges(data=True):
            sd = self._g.nodes[s]
            dd = self._g.nodes[d]
            if (
                sd.get("user_id") != user_id
                or sd.get("pet_id") != pet_id
                or dd.get("user_id") != user_id
                or dd.get("pet_id") != pet_id
            ):
                continue
            edges.append(
                {
                    "src": s.split("::", 2)[-1],
                    "dst": d.split("::", 2)[-1],
                    "type": data.get("edge_type"),
                }
            )
        return {"nodes": nodes, "edges": edges}

    def export_html(self, user_id: str, pet_id: str, output_path: str) -> str:
        try:
            from pyvis.network import Network
        except ImportError:
            return ""
        net = Network(height="600px", width="100%", directed=True, notebook=False, cdn_resources="remote")
        # subgraph for this tenant
        sub: nx.MultiDiGraph = self._g.__class__()
        for nid, data in self._g.nodes(data=True):
            if data.get("user_id") == user_id and data.get("pet_id") == pet_id:
                sub.add_node(nid, **data)
        for s, d, data in self._g.edges(data=True):
            if s in sub.nodes and d in sub.nodes:
                sub.add_edge(s, d, **data)
        # render
        color_by_type = {
            "Pet": "#f5a623",
            "Date": "#7ed6df",
            "Place": "#6ab04c",
            "Activity": "#eb4d4b",
            "Emotion": "#be2edd",
            "Person": "#22a6b3",
            "Photo": "#dff9fb",
            "DiaryEntry": "#95a5a6",
        }
        for nid, data in sub.nodes(data=True):
            net.add_node(
                nid,
                label=data.get("label", nid),
                title=f"{data.get('node_type')}: {data.get('label')}",
                color=color_by_type.get(data.get("node_type", ""), "#bdc3c7"),
            )
        for s, d, data in sub.edges(data=True):
            net.add_edge(s, d, title=data.get("edge_type", ""))
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        net.write_html(output_path, notebook=False, open_browser=False)
        return output_path


_singleton: NetworkXGraphStore | None = None


def get_graph_store() -> GraphStore:
    global _singleton
    if _singleton is None:
        _singleton = NetworkXGraphStore()
    return _singleton
