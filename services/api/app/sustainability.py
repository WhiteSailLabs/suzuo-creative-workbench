"""Sustainable material & construction assessment for display props.

All conclusions come from ``data/sustainable_materials.json``. This module only
normalises, joins and re-arranges that data (component -> candidates -> BOM ->
construction notes); it never invents quantities, prices or ratings.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DATA_FILE = Path(__file__).resolve().parent / "data" / "sustainable_materials.json"
# Projects that ship with a sustainability dataset when the file itself does not
# declare ``project_ids``.
DEFAULT_PROJECT_IDS = ("prj_yitong_display",)

VERDICT_LABELS = {"feasible": "可行", "conditional": "有条件可行", "not_recommended": "不建议"}
_VERDICT_ALIASES = {
    "feasible": "feasible", "可行": "feasible", "recommended": "feasible", "ok": "feasible",
    "conditional": "conditional", "有条件可行": "conditional", "conditionally_feasible": "conditional", "条件可行": "conditional",
    "not_recommended": "not_recommended", "不建议": "not_recommended", "infeasible": "not_recommended", "不可行": "not_recommended",
}
# Keywords used to sort a material's ``process`` steps into connection methods
# versus fabrication steps. Purely lexical; nothing is added that the data lacks.
CONNECTION_KEYWORDS = ("连接", "插接", "榫", "卯", "螺", "卡扣", "扣接", "磁吸", "铰", "挂接", "吊挂", "粘", "胶", "焊", "铆", "拼接", "插销")
DETACHABLE_KEYWORDS = ("插接", "榫", "卯", "螺", "卡扣", "扣接", "磁吸", "铰", "挂接", "吊挂", "插销")
PERMANENT_KEYWORDS = ("粘", "胶", "焊", "铆")


class SustainabilityUnavailable(LookupError):
    pass


def load_dataset(path: Path | None = None) -> dict[str, Any]:
    """Read the dataset on each call so replacing the JSON needs no restart."""
    target = path or DATA_FILE
    if not target.is_file():
        raise SustainabilityUnavailable("可持续材料数据文件不存在")
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SustainabilityUnavailable(f"可持续材料数据无法解析：{exc}") from exc
    if not isinstance(data, dict):
        raise SustainabilityUnavailable("可持续材料数据格式错误")
    return data


def supports_project(data: dict[str, Any], project_id: str) -> bool:
    project_ids = data.get("project_ids") or DEFAULT_PROJECT_IDS
    return project_id in project_ids


def normalize_verdict(value: Any) -> str:
    key = str(value or "").strip().lower().replace(" ", "_").replace("-", "_")
    return _VERDICT_ALIASES.get(key, "unknown")


def _as_list(value: Any) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value if str(item).strip()]
    return [str(value)]


def split_process(steps: list[str]) -> tuple[list[str], list[str]]:
    fabrication, connections = [], []
    for step in steps:
        (connections if any(word in step for word in CONNECTION_KEYWORDS) else fabrication).append(step)
    return fabrication, connections


def _hits(steps: list[str], keywords: tuple[str, ...]) -> list[str]:
    found: list[str] = []
    for step in steps:
        for word in keywords:
            if word in step and word not in found:
                found.append(word)
    return found


def assembly_mode(connections: list[str], explicit: Any = None) -> str:
    """Classify detachability from the connection keywords present in the data."""
    if explicit:
        return str(explicit)
    if not connections:
        return "数据未给出连接方式，拆装方式待确认"
    detachable = _hits(connections, DETACHABLE_KEYWORDS)
    permanent = _hits(connections, PERMANENT_KEYWORDS)
    if detachable and not permanent:
        return "可拆装（数据提到：" + "、".join(detachable) + "）"
    if detachable and permanent:
        return "部分可拆（可拆：" + "、".join(detachable) + "；不可拆：" + "、".join(permanent) + "）"
    if permanent:
        return "不可拆（数据提到：" + "、".join(permanent) + "），拆除后材料分离需评估"
    return "拆装方式待确认"


def _material_view(material: dict[str, Any] | None, material_id: str) -> dict[str, Any]:
    if not material:
        return {"id": material_id, "name": material_id, "missing": True, "process": [], "sources": []}
    view = dict(material)
    view["process"] = _as_list(material.get("process"))
    view["sources"] = [s for s in material.get("sources") or [] if isinstance(s, dict)]
    return view


def assess_project(project_id: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
    data = data if data is not None else load_dataset()
    if not supports_project(data, project_id):
        raise SustainabilityUnavailable("该项目暂无可持续材料与施工数据")
    materials = {m["id"]: m for m in data.get("materials") or [] if isinstance(m, dict) and m.get("id")}
    warnings: list[str] = []
    components, bom, construction = [], [], []
    for component in data.get("components") or []:
        if not isinstance(component, dict):
            continue
        cid = component.get("id") or component.get("name") or "component"
        candidates = []
        for candidate in component.get("candidates") or []:
            mid = candidate.get("material_id", "")
            material = _material_view(materials.get(mid), mid)
            if material.get("missing"):
                warnings.append(f"构件「{component.get('name', cid)}」引用了不存在的材料 {mid}")
            verdict = normalize_verdict(candidate.get("verdict"))
            candidates.append({
                "material_id": mid, "material_name": material.get("name", mid),
                "verdict": verdict, "verdict_label": VERDICT_LABELS.get(verdict, "待判断"),
                "verdict_raw": candidate.get("verdict"), "reason": candidate.get("reason", ""),
                "material": material,
            })
        recommend_id = component.get("recommend") or ""
        recommend = next((c for c in candidates if c["material_id"] == recommend_id), None)
        if recommend_id and recommend is None:
            material = _material_view(materials.get(recommend_id), recommend_id)
            recommend = {"material_id": recommend_id, "material_name": material.get("name", recommend_id), "verdict": "unknown", "verdict_label": "待判断", "verdict_raw": None, "reason": "", "material": material}
        if recommend is None:
            warnings.append(f"构件「{component.get('name', cid)}」未给出推荐材料")
        baseline = component.get("baseline") or {}
        components.append({
            "id": cid, "name": component.get("name", cid), "function": component.get("function", ""),
            "load": component.get("load", ""), "baseline": baseline,
            "candidates": candidates, "recommend": recommend_id or None,
        })
        if recommend is None:
            continue
        material = recommend["material"]
        steps = _as_list(material.get("process"))
        fabrication, connections = split_process(steps)
        connections = _as_list(component.get("connection")) or connections
        bom.append({
            "component_id": cid, "component": component.get("name", cid),
            "material_id": recommend["material_id"], "material": recommend["material_name"],
            "category": material.get("category", ""), "recyclability": material.get("recyclability", ""),
            "cost_level": material.get("cost_level", ""), "verdict": recommend["verdict"], "verdict_label": recommend["verdict_label"],
            "replaces": baseline.get("material", ""), "quantity": component.get("quantity", ""),
            "eco_note": material.get("eco_note", ""),
        })
        construction.append({
            "component_id": cid, "component": component.get("name", cid),
            "function": component.get("function", ""), "load": component.get("load", ""),
            "material": recommend["material_name"],
            "fabrication": fabrication, "connections": connections,
            "assembly": assembly_mode(connections, component.get("assembly")),
            "limits": material.get("limits", ""), "reason": recommend.get("reason", ""),
        })
    # Components whose material data carries no connection method are joined via
    # the dataset's dedicated connector component, if one exists.
    connector = next((item for item in construction if item["component_id"] == "connector" or "连接" in item["component"]), None)
    if connector and connector["connections"]:
        for item in construction:
            if item is connector or item["connections"] or item["assembly"] != assembly_mode([]):
                continue
            item["connection_via"] = connector["component"]
            item["assembly"] = f"{connector['assembly']}；经「{connector['component']}」构件连接（数据未给出本构件材料自身的连接方式）"
    return {
        "project_id": project_id, "updated": data.get("updated", ""),
        "demo": bool(data.get("demo")), "note": data.get("note", ""),
        "components": components, "bom": bom, "construction": construction,
        "materials": list(materials.values()), "warnings": warnings,
    }


def _cell(value: Any) -> str:
    text = "、".join(value) if isinstance(value, list) else str(value or "—")
    return text.replace("|", "\\|").replace("\n", " ") or "—"


def render_markdown(result: dict[str, Any], project_name: str = "") -> str:
    lines = [f"# {project_name or result['project_id']} · 材料清单与施工说明", ""]
    if result.get("demo"):
        lines += ["> ⚠️ 演示占位数据（demo），不可作为采购或施工依据。", ""]
    if result.get("note"):
        lines += [f"> {result['note']}", ""]
    lines += [f"数据更新：{result.get('updated') or '未注明'}", "", "## 一、材料清单（BOM）", "",
              "| 构件 | 推荐材料 | 类别 | 替代原材料 | 结论 | 可回收性 | 成本档 | 数量 |", "|---|---|---|---|---|---|---|---|"]
    for row in result["bom"]:
        lines.append("| " + " | ".join(_cell(row[k]) for k in ("component", "material", "category", "replaces", "verdict_label", "recyclability", "cost_level", "quantity")) + " |")
    lines += ["", "## 二、施工说明", ""]
    for item in result["construction"]:
        lines += [f"### {item['component']}", "",
                  f"- 功能：{_cell(item['function'])}；荷载：{_cell(item['load'])}",
                  f"- 材料：{item['material']}",
                  f"- 加工工艺：{_cell(item['fabrication'])}",
                  f"- 连接方式：{_cell(item['connections'])}",
                  f"- 拆装方式：{item['assembly']}",
                  f"- 限制与注意：{_cell(item['limits'])}",
                  f"- 选择理由：{_cell(item['reason'])}", ""]
    lines += ["## 三、构件候选材料对比", ""]
    for component in result["components"]:
        baseline = component.get("baseline") or {}
        lines += [f"### {component['name']}", "", f"原方案：{_cell(baseline.get('material'))}（问题：{_cell(baseline.get('issue'))}）", "",
                  "| 候选材料 | 结论 | 理由 |", "|---|---|---|"]
        for c in component["candidates"]:
            lines.append(f"| {_cell(c['material_name'])} | {c['verdict_label']} | {_cell(c['reason'])} |")
        lines.append("")
    sources = [(m.get("name", m.get("id")), s) for m in result["materials"] for s in m.get("sources") or []]
    lines += ["## 四、来源", ""]
    lines += [f"- {name}：[{s.get('title') or s.get('url')}]({s.get('url', '')})" for name, s in sources] or ["- 数据未提供来源链接"]
    if result.get("warnings"):
        lines += ["", "## 数据提示", ""] + [f"- {w}" for w in result["warnings"]]
    return "\n".join(lines) + "\n"
