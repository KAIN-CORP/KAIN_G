"""Structured communication, social network tracking, and group coordination."""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, List, Optional, Tuple


MESSAGE_TOPICS = (
    "resource_beacon",
    "hazard_warning",
    "assist_request",
    "cooperate_invite",
    "knowledge_share",
)


@dataclass
class StructuredMessage:
    id: str
    tick: int
    sender_id: str
    receiver_ids: List[str]
    topic: str
    payload: Dict[str, Any]
    convention_token: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "tick": self.tick,
            "sender_id": self.sender_id,
            "receiver_ids": self.receiver_ids,
            "topic": self.topic,
            "payload": self.payload,
            "convention_token": self.convention_token,
        }


class CommunicationNetwork:
    """
    Manages structured inter-organism signals, social edge weights, temporary groups,
    and emergent signaling conventions (without claiming natural language consciousness).
    """

    def __init__(self, max_log_size: int = 500):
        self.message_log: Deque[StructuredMessage] = deque(maxlen=max_log_size)
        self.total_messages: int = 0
        # Undirected social affinity edge: tuple(sorted([id1, id2])) -> weight
        self.social_edges: Dict[Tuple[str, str], float] = defaultdict(float)
        # Temporary cooperative groups: group_id -> metadata
        self.active_groups: Dict[str, Dict[str, Any]] = {}
        # Convention alignment counts: lineage_or_group -> topic -> token -> count
        self.conventions: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

    def send_message(
        self,
        tick: int,
        sender_id: str,
        receiver_ids: List[str],
        topic: str,
        payload: Dict[str, Any],
        convention_token: str,
    ) -> StructuredMessage:
        self.total_messages += 1
        msg = StructuredMessage(
            id=f"msg_{tick}_{self.total_messages}",
            tick=tick,
            sender_id=sender_id,
            receiver_ids=receiver_ids,
            topic=topic,
            payload=payload,
            convention_token=convention_token,
        )
        self.message_log.append(msg)
        self.conventions[topic][convention_token] += 1

        for rid in receiver_ids:
            if rid != sender_id:
                key = (min(sender_id, rid), max(sender_id, rid))
                self.social_edges[key] = min(10.0, self.social_edges[key] + 0.15)
        return msg

    def record_cooperation(self, tick: int, org_a: str, org_b: str, task_kind: str) -> str:
        key = (min(org_a, org_b), max(org_a, org_b))
        self.social_edges[key] = min(10.0, self.social_edges[key] + 0.45)
        grp_id = f"grp_{key[0][:6]}_{key[1][:6]}"
        self.active_groups[grp_id] = {
            "group_id": grp_id,
            "members": [key[0], key[1]],
            "purpose": task_kind,
            "formed_tick": self.active_groups.get(grp_id, {}).get("formed_tick", tick),
            "last_active_tick": tick,
        }
        return grp_id

    def prune_stale(self, current_tick: int, active_ids: set[str], max_idle_ticks: int = 80) -> None:
        self.active_groups = {
            gid: g
            for gid, g in self.active_groups.items()
            if (current_tick - g["last_active_tick"]) <= max_idle_ticks
            and all(m in active_ids for m in g["members"])
        }
        # Prune edges for dead organisms to keep memory bounded
        dead_keys = [k for k in self.social_edges if k[0] not in active_ids or k[1] not in active_ids]
        for k in dead_keys:
            del self.social_edges[k]

    def connections_for(self, organism_id: str, limit: int = 12) -> List[Dict[str, Any]]:
        out = []
        for (a, b), w in self.social_edges.items():
            if a == organism_id or b == organism_id:
                peer = b if a == organism_id else a
                out.append({"peer_id": peer, "weight": round(w, 3)})
        out.sort(key=lambda x: -x["weight"])
        return out[:limit]

    def network_snapshot(self, max_edges: int = 120) -> Dict[str, Any]:
        top_edges = sorted(self.social_edges.items(), key=lambda kv: -kv[1])[:max_edges]
        nodes = set()
        edges_list = []
        for (a, b), w in top_edges:
            nodes.add(a)
            nodes.add(b)
            edges_list.append({"source": a, "target": b, "weight": round(w, 3)})
        return {
            "total_messages": self.total_messages,
            "active_edge_count": len(self.social_edges),
            "active_groups": list(self.active_groups.values()),
            "nodes": sorted(nodes),
            "edges": edges_list,
            "recent_messages": [m.to_dict() for m in list(self.message_log)[-30:]],
            "conventions": {t: dict(toks) for t, toks in self.conventions.items()},
        }
