"""Pure native pivot layout and profile checks. No board IDs, credentials or writes."""
from __future__ import annotations

from copy import deepcopy

from _shared.errors import UsageError
from .dashboard_write_adapters import find_component_node


def _need(condition, message):
    if not condition:
        raise UsageError(message)


def grid(schema, ident):
    root = schema["componentsTree"]
    node = find_component_node(schema, ident)
    _need(len(root) == 1 and root[0]["componentName"] == "Page" and node in root[0]["children"]
          and node["componentName"] == "RootContentNew" and node["props"]["layoutMode"] == "magnetic",
          "Expected a top-level magnetic grid.")
    slots = node["props"]["layout"]
    ids = {c["id"] for c in node["children"]}
    _need(len(slots) == len(ids) == len(node["children"]) and {l["i"] for l in slots} == {".$" + k for k in ids},
          "Grid items and children must match.")
    end = 0
    for slot in sorted(slots, key=lambda v: v["y"]):
        _need(slot["x"] == 0 and slot["w"] == 20 and type(slot["h"]) is int and slot["h"] > 0
              and slot["y"] == end and slot.get("static") is not True, "Expected a single full-width stack.")
        end += slot["h"]
    return node


def template(source, node_id, *, expected_slots):
    node = find_component_node(source, node_id)
    props = node["props"]
    _need(node["componentName"] == "SingleTabs" and not props["hideTab"] and props["tabPosition"] == "left"
          and len(props["list"]) == expected_slots and not node["hidden"] and not node["isLocked"]
          and props["componentOtherConfig"]["componentPaddingType"] == "wide", "Unexpected source tab count or style.")
    for tab in props["list"]:
        slot = tab["children"]
        _need(slot["type"] == "JSSlot" and len(slot["value"]) == len(tab["layouts"]) == 1
              and slot["value"][0]["componentName"] == "PivotTable"
              and tab["layouts"][0]["i"] == ".$" + slot["value"][0]["id"]
              and tab["layouts"][0]["w"] == 10, "Unsupported nested tab layout.")
    return node


def pivot_slots(children, labels, keys, *, height):
    """Wrap distinct pivot copies in ordered, full-width slots without changing unit bindings."""
    count = len(children)
    _need(count > 0 and count == len(labels) == len(keys) and type(height) is int and height > 0,
          "Expected one label and key per pivot and a positive slot height.")
    for values in (keys, labels, [c["id"] for c in children],
                   [c["props"]["settings"]["unitId"] for c in children]):
        _need(all(isinstance(v, str) and v.strip() for v in values) and len(set(values)) == count,
              "Missing or duplicate tab identity, label or pivot.")
    slots = []
    node_ids = {c["id"] for c in children}
    for node, label, key in zip(children, labels, keys, strict=True):
        _need(node["componentName"] == "PivotTable" and "node_" + key not in node_ids,
              "Invalid pivot or conflicting slot ID.")
        child = deepcopy(node)
        child["props"]["settings"]["isShowComponentName"] = False
        slot = dict(type="JSSlot", value=[child], title="标签项内容插槽", name="slot_" + key, id="node_" + key)
        layout = dict(w=10, h=height, x=0, y=0, i=".$" + child["id"], moved=False, static=False)
        slots.append(dict(label=label, key=key, children=slot, layouts=[layout]))
    return slots


def verify_pivot_tabs(profile, *, container_id, title, labels, unit_ids, slot_sizes=None):
    """Match ordered labels and exact unit -> component -> slot -> container membership."""
    nodes = profile["components"]
    containers = [node for node in nodes if node["component_id"] == container_id]
    _need(len(containers) == 1 and containers[0]["component_type"] == "SingleTabs"
          and containers[0]["title"] == title, "Tab container identity or title changed.")
    slots = containers[0]["config"]["slots"]
    if slot_sizes is None:
        slot_sizes = [1] * len(unit_ids)
    _need(slots and len(slots) == len(unit_ids) == len(slot_sizes)
          and [s["label"] for s in slots] == list(labels), "Tab count or order changed.")
    _need(all(isinstance(s["component_ids"], list) for s in slots), "Invalid slot member list.")
    members = [cid for s in slots for cid in s["component_ids"]]
    for identifiers in (unit_ids, [s["key"] for s in slots], members):
        _need(all(isinstance(v, str) and v.strip() for v in identifiers)
              and len(set(identifiers)) == len(identifiers), "Tab bindings must be unique.")
    attached = [n["component_id"] for n in nodes if n.get("container_id") == container_id]
    _need(sorted(attached) == sorted(members), "Tab contents and container membership disagree.")
    for slot, uid, size in zip(slots, unit_ids, slot_sizes, strict=True):
        found = [node for node in nodes if node.get("unit_id") == uid]
        _need(len(found) == 1 and found[0]["component_type"] in ("u_pivot", "PivotTable")
              and found[0]["container_id"] == container_id
              and found[0]["tab_id"] == slot["key"] and len(slot["component_ids"]) == size
              and found[0]["component_id"] in slot["component_ids"], "Unexpected pivot or slot membership.")
