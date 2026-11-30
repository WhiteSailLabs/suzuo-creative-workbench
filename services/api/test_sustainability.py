import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app import sustainability
from app.main import app, store
from app.sustainability import (
    SustainabilityUnavailable, assembly_mode, assess_project, load_dataset,
    normalize_verdict, render_markdown, split_process,
)

YT = "prj_yitong_display"

SAMPLE = {
    "updated": "test",
    "materials": [
        {"id": "m_al", "name": "再生铝", "category": "金属", "recyclability": "可回炉", "process": ["切割", "螺栓连接"], "limits": "需表面处理", "cost_level": "中", "sources": [{"title": "来源A", "url": "https://example.org/a"}]},
        {"id": "m_glue", "name": "胶合板", "process": ["开料", "胶粘"], "sources": []},
    ],
    "components": [
        {"id": "frame", "name": "框架", "function": "承重", "load": "承重", "baseline": {"material": "中纤板", "issue": "难回收"},
         "candidates": [{"material_id": "m_al", "verdict": "可行", "reason": "可拆装"}, {"material_id": "m_glue", "verdict": "not_recommended", "reason": "胶粘"}, {"material_id": "ghost", "verdict": "有条件可行", "reason": "x"}],
         "recommend": "m_al"},
        {"id": "panel", "name": "面板", "candidates": [{"material_id": "m_glue", "verdict": "weird", "reason": ""}]},
    ],
}


class SustainabilityLogicTests(unittest.TestCase):
    def test_verdicts_normalise_chinese_and_english(self):
        self.assertEqual(normalize_verdict("可行"), "feasible")
        self.assertEqual(normalize_verdict("有条件可行"), "conditional")
        self.assertEqual(normalize_verdict("Not Recommended"), "not_recommended")
        self.assertEqual(normalize_verdict("weird"), "unknown")

    def test_process_split_and_assembly_come_only_from_data(self):
        fab, conn = split_process(["CNC 铣削", "榫卯插接", "激光切割"])
        self.assertEqual(fab, ["CNC 铣削", "激光切割"])
        self.assertEqual(conn, ["榫卯插接"])
        self.assertTrue(assembly_mode(["螺栓连接"]).startswith("可拆装"))
        self.assertTrue(assembly_mode(["胶粘"]).startswith("不可拆"))
        self.assertTrue(assembly_mode(["卡扣连接", "胶粘"]).startswith("部分可拆"))
        self.assertIn("待确认", assembly_mode([]))
        self.assertEqual(assembly_mode(["现场切割/钻孔/卡扣组装（长说明）"]), "可拆装（数据提到：卡扣）")
        self.assertEqual(assembly_mode(["螺栓"], "现场吊装"), "现场吊装")

    def test_assess_builds_components_bom_and_construction(self):
        data = dict(SAMPLE, project_ids=[YT])
        result = assess_project(YT, data)
        self.assertEqual([c["id"] for c in result["components"]], ["frame", "panel"])
        frame = result["components"][0]
        self.assertEqual([c["verdict"] for c in frame["candidates"]], ["feasible", "not_recommended", "conditional"])
        self.assertEqual(frame["candidates"][0]["material"]["sources"][0]["url"], "https://example.org/a")
        self.assertEqual(len(result["bom"]), 1)
        self.assertEqual(result["bom"][0]["material"], "再生铝")
        self.assertEqual(result["bom"][0]["replaces"], "中纤板")
        self.assertEqual(result["bom"][0]["quantity"], "")  # no invented quantities
        build = result["construction"][0]
        self.assertEqual(build["fabrication"], ["切割"])
        self.assertEqual(build["connections"], ["螺栓连接"])
        self.assertTrue(build["assembly"].startswith("可拆装"))
        self.assertTrue(any("ghost" in w for w in result["warnings"]))
        self.assertTrue(any("面板" in w and "推荐" in w for w in result["warnings"]))

    def test_components_without_connections_use_connector_component(self):
        data = {"materials": [{"id": "ply", "name": "胶合板", "process": ["CNC铣削"]}, {"id": "al", "name": "铝", "process": ["卡扣组装"]}],
                "components": [{"id": "panel", "name": "背板", "candidates": [{"material_id": "ply", "verdict": "可行"}], "recommend": "ply"},
                               {"id": "connector", "name": "连接件", "candidates": [{"material_id": "al", "verdict": "可行"}], "recommend": "al"}]}
        panel = assess_project(YT, data)["construction"][0]
        self.assertEqual(panel["connections"], [])
        self.assertEqual(panel["connection_via"], "连接件")
        self.assertTrue(panel["assembly"].startswith("可拆装（数据提到：卡扣）"))

    def test_project_scope(self):
        with self.assertRaises(SustainabilityUnavailable):
            assess_project("prj_suzhou_incense", SAMPLE)
        self.assertTrue(assess_project(YT, SAMPLE)["components"])  # default scope when project_ids absent

    def test_markdown_export(self):
        md = render_markdown(assess_project(YT, dict(SAMPLE, demo=True)), "测试项目")
        self.assertIn("# 测试项目 · 材料清单与施工说明", md)
        self.assertIn("演示占位数据", md)
        self.assertIn("| 框架 | 再生铝 |", md)
        self.assertIn("拆装方式：可拆装", md)
        self.assertIn("[来源A](https://example.org/a)", md)

    def test_load_dataset_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SustainabilityUnavailable):
                load_dataset(Path(tmp) / "missing.json")
            broken = Path(tmp) / "broken.json"
            broken.write_text("{", encoding="utf-8")
            with self.assertRaises(SustainabilityUnavailable):
                load_dataset(broken)

    def test_packaged_dataset_is_consistent(self):
        data = load_dataset()
        result = assess_project(YT, data)
        self.assertTrue(result["components"])
        self.assertEqual(result["warnings"], [])
        if data.get("demo"):
            self.assertIn("演示", data.get("note", ""))


class SustainabilityApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_get_assessment(self):
        response = self.client.get(f"/api/workbench/projects/{YT}/sustainability")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["project_id"], YT)
        self.assertTrue(body["bom"])
        self.assertTrue(body["construction"])

    def test_other_projects_and_unknown_projects(self):
        self.assertEqual(self.client.get("/api/workbench/projects/prj_suzhou_incense/sustainability").status_code, 404)
        self.assertEqual(self.client.get("/api/workbench/projects/nope/sustainability").status_code, 404)

    def test_exports(self):
        md = self.client.get(f"/api/workbench/projects/{YT}/sustainability/export?format=md")
        self.assertEqual(md.status_code, 200)
        self.assertIn("attachment", md.headers["content-disposition"])
        self.assertIn("材料清单（BOM）", md.text)
        js = self.client.get(f"/api/workbench/projects/{YT}/sustainability/export?format=json")
        self.assertEqual(js.status_code, 200)
        self.assertEqual(json.loads(js.text)["project_id"], YT)
        self.assertEqual(self.client.get(f"/api/workbench/projects/{YT}/sustainability/export?format=pdf").status_code, 422)

    def test_reads_replacement_file_without_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.json"
            path.write_text(json.dumps(SAMPLE, ensure_ascii=False), encoding="utf-8")
            original = sustainability.DATA_FILE
            sustainability.DATA_FILE = path
            try:
                body = self.client.get(f"/api/workbench/projects/{YT}/sustainability").json()
            finally:
                sustainability.DATA_FILE = original
            self.assertEqual(body["updated"], "test")


class YitongProjectTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_project_listed_and_loadable(self):
        names = [p["id"] for p in self.client.get("/api/workbench/projects").json()]
        self.assertIn(YT, names)
        workspace = self.client.get(f"/api/workbench/projects/{YT}").json()
        self.assertEqual(workspace["project"]["name"], "邑通 · 花窗陈列架")
        self.assertEqual(workspace["project"]["candidate_version_id"], "version_yt_v3")
        self.assertEqual(len(workspace["versions"]), 3)

    def test_missing_glb_is_hidden_present_glb_is_kept(self):
        glb = Path(__file__).resolve().parents[2] / "mock-data" / YT / "files" / "yt_model.glb"
        v3 = next(v for v in store.workspaces[YT]["versions"] if v["id"] == "version_yt_v3")
        kinds = [a["kind"] for a in v3["artifacts"]]
        self.assertEqual("model_glb" in kinds, glb.is_file())

    def test_demo_file_route(self):
        self.assertEqual(self.client.get(f"/api/workbench/projects/{YT}/files/does_not_exist.png").status_code, 404)
        self.assertIn(self.client.get(f"/api/workbench/projects/{YT}/files/..%2Fdata%2Fworkspace.json").status_code, (400, 404))
        self.assertIn(self.client.get(f"/api/workbench/projects/{YT}/files/.hidden").status_code, (400, 404))
        probe = Path(__file__).resolve().parents[2] / "mock-data" / YT / "files" / "_unittest_probe.txt"
        probe.write_text("ok", encoding="utf-8")
        try:
            response = self.client.get(f"/api/workbench/projects/{YT}/files/_unittest_probe.txt")
        finally:
            probe.unlink()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.text, "ok")


if __name__ == "__main__":
    unittest.main()
