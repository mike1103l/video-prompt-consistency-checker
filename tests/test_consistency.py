import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from consistency import build_anchor_sheet, check_consistency, fix_prompts  # noqa: E402


def test_outfit_color_change_chinese():
    shots = [
        "年轻女子，长发，穿红色连衣裙，坐在咖啡店里，暖色调，拿着咖啡杯",
        "年轻女子，长发，穿蓝色连衣裙，坐在咖啡店里，暖色调，拿着咖啡杯",
    ]
    r = check_consistency(shots)
    cats = {(i["shot"], i["category"]) for i in r["issues"] if i["severity"] == "high"}
    assert (2, "outfit_color") in cats, r
    assert r["score"] < 90


def test_hairstyle_change_english():
    shots = [
        "A young woman with long hair in a cream sweater, standing on a street, warm light",
        "A young woman with short hair in a cream sweater, standing on a street, warm light",
    ]
    r = check_consistency(shots)
    assert any(i["category"] == "hair_style" and i["severity"] == "high" for i in r["issues"]), r


def test_scene_jump_and_consistent_group():
    jump = check_consistency([
        "年轻女子，长发，白色毛衣，坐在咖啡店，暖光",
        "年轻女子，长发，白色毛衣，站在雪地里，冷色调，夜晚",
    ])
    assert any(i["category"] == "scene" for i in jump["issues"]), jump

    ok = check_consistency([
        "A young woman with long hair, cream sweater, sitting in a cafe, warm light, holding a coffee cup",
        "A young woman with long hair, cream sweater, sitting in a cafe, warm light, holding a coffee cup, smiling softly",
        "Close-up: young woman, long hair, cream sweater, cafe, warm light, coffee cup on table",
    ])
    assert ok["score"] >= 90, ok
    assert not [i for i in ok["issues"] if i["severity"] == "high"], ok


def test_anchor_and_fix():
    shots = [
        "年轻女子，长发，红色连衣裙，咖啡店，暖色调",
        "年轻女子，短发，蓝色连衣裙，咖啡店，暖色调",
    ]
    sheet = build_anchor_sheet(shots)
    assert sheet["anchor"]["scene"] == ["cafe"]
    assert "Continuity lock" in sheet["lock_clause"]
    fixed = fix_prompts(shots)
    assert fixed["score_before"] < 90
    assert "Continuity lock" in fixed["fixed_prompts"][1]["fixed"]
    assert "蓝色" not in fixed["fixed_prompts"][1]["fixed"]


def test_mcp_stdio_roundtrip():
    root = Path(__file__).resolve().parent.parent
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
            "name": "check_consistency",
            "arguments": {"shots": ["young woman, long hair, red dress, cafe",
                                    "young woman, short hair, blue dress, cafe"]}}},
    ]
    proc = subprocess.run([sys.executable, "server.py"], cwd=root,
                          input="\n".join(json.dumps(m) for m in msgs),
                          capture_output=True, text=True, timeout=30)
    lines = [json.loads(l) for l in proc.stdout.strip().splitlines()]
    assert len(lines) == 3, proc.stdout + proc.stderr
    tool_names = [t["name"] for t in lines[1]["result"]["tools"]]
    assert tool_names == ["check_consistency", "fix_prompts", "build_anchor_sheet"]
    payload = json.loads(lines[2]["result"]["content"][0]["text"])
    assert payload["score"] < 90 and payload["issues"]


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
    print("ALL TESTS PASSED")
