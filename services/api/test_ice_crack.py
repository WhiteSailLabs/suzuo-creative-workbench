import base64
import unittest

from fastapi.testclient import TestClient

from app.ice_crack import IceCrackParams, generate
from app.main import app


class IceCrackTests(unittest.TestCase):
    def test_default_parameters_reproduce_reference_output(self):
        # Reference readings from 出图/参数化/背板A_筋12.json produced by the original CLI script.
        stats = generate(IceCrackParams())["stats"]
        self.assertEqual(stats["holes"], 75)
        self.assertEqual(stats["open_ratio"], 0.714)
        self.assertEqual(stats["cut_length_m"], 44.73)

    def test_seed_is_deterministic_and_bar_reduces_open_ratio(self):
        a, b = generate(IceCrackParams(seed=3)), generate(IceCrackParams(seed=3))
        self.assertEqual(a["svg"], b["svg"])
        thick = generate(IceCrackParams(seed=3, bar=24))["stats"]
        self.assertLess(thick["open_ratio"], a["stats"]["open_ratio"])

    def test_outputs_are_svg_and_png(self):
        result = generate(IceCrackParams(w=400, h=600, cell_top=80, cell_bottom=120))
        self.assertRegex(result["svg"], r'^<svg xmlns="http://www.w3.org/2000/svg" width="400(\.0)?mm" height="600(\.0)?mm"')
        self.assertEqual(result["svg"].count("<path"), result["stats"]["holes"])
        png = base64.b64decode(result["preview_png"].split(",", 1)[1])
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")

    def test_large_tool_merges_small_cells(self):
        stats = generate(IceCrackParams(w=400, h=600, cell_top=60, cell_bottom=60, tool=40))["stats"]
        self.assertGreater(stats["merged_solid"], 0)

    def test_validation(self):
        for bad in (dict(w=50), dict(bar=0), dict(cell_top=10), dict(frame=500), dict(w=3000, h=3000, cell_top=30, cell_bottom=30)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                generate(IceCrackParams(**bad))

    def test_api(self):
        client = TestClient(app)
        ok = client.post("/api/workbench/projects/prj_yitong_display/patterns/ice-crack", json={"w": 400, "h": 600, "cell_top": 80, "cell_bottom": 120, "seed": 2})
        self.assertEqual(ok.status_code, 200)
        self.assertIn("holes", ok.json()["stats"])
        self.assertEqual(client.post("/api/workbench/projects/prj_yitong_display/patterns/ice-crack", json={"bar": 0}).status_code, 422)
        self.assertEqual(client.post("/api/workbench/projects/nope/patterns/ice-crack", json={}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
