"""Deterministic continuity checking for AI video shot prompts.

Rule-based keyword extraction (English + Chinese). No model calls, no network.
This checks what the *prompt text* says, not what a video model renders.
"""
from __future__ import annotations

import re
from collections import Counter

# canonical value -> surface forms (English + Chinese)
LEXICON: dict[str, dict[str, list[str]]] = {
    "character": {
        "young woman": ["young woman", "young lady", "年轻女子", "年轻女人", "少女"],
        "girl": ["little girl", "girl", "小女孩", "女孩"],
        "woman": ["woman", "lady", "女人", "女子", "女士"],
        "young man": ["young man", "年轻男子", "少年"],
        "boy": ["little boy", "boy", "小男孩", "男孩"],
        "man": ["man", "gentleman", "男人", "男子", "先生"],
        "elderly person": ["elderly", "old man", "old woman", "老人", "老奶奶", "老爷爷"],
    },
    "hair_style": {
        "long hair": ["long hair", "长发", "长头发"],
        "short hair": ["short hair", "短发", "短头发"],
        "ponytail": ["ponytail", "马尾"],
        "twin tails": ["twin tails", "twintails", "双马尾"],
        "bob cut": ["bob cut", "bob hairstyle", "波波头"],
        "curly hair": ["curly hair", "卷发"],
        "straight hair": ["straight hair", "直发"],
        "hair bun": ["hair bun", "bun hairstyle", "丸子头", "盘发"],
        "bald": ["bald", "光头"],
    },
    "hair_color": {
        "black hair": ["black hair", "黑发", "黑色头发"],
        "brown hair": ["brown hair", "棕发", "棕色头发", "栗色头发"],
        "blonde hair": ["blonde", "blond hair", "金发", "金色头发"],
        "red hair": ["red hair", "红发", "红色头发"],
        "pink hair": ["pink hair", "粉发", "粉色头发"],
        "silver hair": ["silver hair", "white hair", "银发", "白发"],
        "blue hair": ["blue hair", "蓝发", "蓝色头发"],
    },
    "outfit_item": {
        "dress": ["dress", "gown", "连衣裙", "裙子", "长裙"],
        "sweater": ["sweater", "knitwear", "毛衣", "针织衫"],
        "jacket": ["jacket", "夹克", "外套"],
        "coat": ["coat", "overcoat", "大衣", "风衣"],
        "shirt": ["shirt", "blouse", "衬衫"],
        "t-shirt": ["t-shirt", "tee shirt", "T恤", "t恤"],
        "hoodie": ["hoodie", "卫衣"],
        "skirt": ["skirt", "短裙", "半身裙"],
        "jeans": ["jeans", "牛仔裤"],
        "uniform": ["uniform", "制服", "校服"],
        "suit": ["suit", "西装"],
        "glasses": ["glasses", "eyeglasses", "眼镜"],
        "hat": ["hat", "cap", "帽子"],
        "scarf": ["scarf", "围巾"],
    },
    "scene": {
        "cafe": ["cafe", "café", "coffee shop", "咖啡店", "咖啡馆"],
        "street": ["street", "sidewalk", "街道", "街头", "马路"],
        "beach": ["beach", "seaside", "海边", "沙滩", "海滩"],
        "forest": ["forest", "woods", "森林", "树林"],
        "office": ["office", "办公室"],
        "classroom": ["classroom", "教室"],
        "bedroom": ["bedroom", "卧室", "房间里"],
        "kitchen": ["kitchen", "厨房"],
        "park": ["park", "公园"],
        "snowfield": ["snowfield", "snowy field", "雪地", "雪原"],
        "rooftop": ["rooftop", "天台", "屋顶"],
        "station": ["train station", "station platform", "车站", "站台"],
        "garden": ["garden", "花园", "庭院"],
        "library": ["library", "图书馆", "书店"],
    },
    "lighting": {
        "warm light": ["warm light", "warm tones", "warm color grade", "暖光", "暖色调"],
        "cool light": ["cool light", "cool tones", "cool color grade", "冷光", "冷色调"],
        "golden hour": ["golden hour", "黄金时刻", "金色阳光"],
        "neon light": ["neon", "霓虹"],
        "daylight": ["daylight", "bright daylight", "日光", "阳光明媚"],
        "moonlight": ["moonlight", "月光"],
        "overcast": ["overcast", "阴天", "阴沉"],
        "candlelight": ["candlelight", "烛光"],
    },
    "time_of_day": {
        "morning": ["morning", "清晨", "早上", "上午"],
        "noon": ["noon", "midday", "正午", "中午"],
        "afternoon": ["afternoon", "下午"],
        "sunset": ["sunset", "dusk", "日落", "黄昏", "傍晚"],
        "night": ["night", "midnight", "夜晚", "深夜", "晚上"],
    },
    "prop": {
        "coffee cup": ["coffee cup", "cup of coffee", "咖啡杯"],
        "umbrella": ["umbrella", "雨伞", "伞"],
        "phone": ["smartphone", "phone", "手机"],
        "book": ["book", "书本", "一本书"],
        "bag": ["handbag", "bag", "手提包", "包包"],
        "camera": ["camera", "相机", "照相机"],
        "flowers": ["bouquet", "flowers", "花束", "鲜花"],
        "bicycle": ["bicycle", "bike", "自行车"],
    },
    "posture": {
        "standing": ["standing", "stands", "站着", "站立"],
        "sitting": ["sitting", "seated", "坐着", "坐在"],
        "walking": ["walking", "walks", "走着", "行走", "散步"],
        "running": ["running", "runs", "跑着", "奔跑"],
        "lying": ["lying down", "lying", "躺着"],
        "kneeling": ["kneeling", "跪着"],
    },
}

COLORS: dict[str, list[str]] = {
    "red": ["red", "红色", "红"],
    "blue": ["blue", "蓝色", "蓝"],
    "green": ["green", "绿色", "绿"],
    "yellow": ["yellow", "黄色", "黄"],
    "pink": ["pink", "粉色", "粉"],
    "white": ["white", "白色", "白"],
    "black": ["black", "黑色", "黑"],
    "cream": ["cream", "奶油色", "米白", "米色"],
    "brown": ["brown", "棕色", "咖色", "棕"],
    "grey": ["grey", "gray", "灰色", "灰"],
    "purple": ["purple", "紫色", "紫"],
    "orange": ["orange", "橙色", "橘色", "橙"],
}

SEVERITY = {
    "character": "high",
    "hair_style": "high",
    "hair_color": "high",
    "outfit_item": "high",
    "outfit_color": "high",
    "scene": "high",
    "lighting": "medium",
    "time_of_day": "medium",
    "prop": "medium",
    "posture": "low",
}
PENALTY = {"high": 25, "medium": 10, "low": 4}
# slots that should be restated in every shot; omission is a warning
MUST_RESTATE = ["character", "hair_style", "outfit_item", "scene"]


def _contains(text_low: str, form: str) -> bool:
    f = form.lower()
    if re.fullmatch(r"[a-z0-9 \-]+", f):
        return re.search(r"(?<![a-z])" + re.escape(f) + r"(?![a-z])", text_low) is not None
    return f in text_low


def extract_slots(prompt: str) -> dict[str, list[str]]:
    """Extract canonical continuity slots mentioned in one shot prompt."""
    text = prompt.lower()
    slots: dict[str, list[str]] = {}
    for category, values in LEXICON.items():
        found = [canon for canon, forms in values.items()
                 if any(_contains(text, form) for form in forms)]
        # longest/most specific character wins (young woman > woman)
        if category == "character" and len(found) > 1:
            found = [max(found, key=len)]
        if found:
            slots[category] = sorted(found)
    # outfit color: a color word near an outfit item (within 12 chars either side)
    outfit_forms = [f for forms in LEXICON["outfit_item"].values() for f in forms]
    colors_found = []
    for canon, forms in COLORS.items():
        for form in forms:
            for m in re.finditer(re.escape(form.lower()), text):
                window = text[max(0, m.start() - 14): m.end() + 14]
                if any(of.lower() in window for of in outfit_forms):
                    colors_found.append(canon)
                    break
            else:
                continue
            break
    if colors_found:
        slots["outfit_color"] = sorted(set(colors_found))
    return slots


def _normalize_shots(shots) -> list[str]:
    out = []
    for s in shots or []:
        if isinstance(s, dict):
            out.append(str(s.get("prompt") or s.get("text") or ""))
        else:
            out.append(str(s))
    return [s for s in out if s.strip()]


def build_anchor_sheet(shots, anchor: dict | None = None) -> dict:
    """Anchor = explicit anchor if given, else slots from the first shot,
    filled in by majority vote from later shots for missing categories."""
    prompts = _normalize_shots(shots)
    if not prompts:
        return {"anchor": {}, "source": "empty", "note": "No shots provided."}
    per_shot = [extract_slots(p) for p in prompts]
    sheet: dict[str, list[str]] = dict(per_shot[0])
    for category in LEXICON:
        if category not in sheet:
            votes = Counter(v for s in per_shot[1:] for v in s.get(category, []))
            if votes:
                sheet[category] = [votes.most_common(1)[0][0]]
    if anchor:
        for k, v in anchor.items():
            sheet[k] = [v] if isinstance(v, str) else list(v)
    return {
        "anchor": sheet,
        "source": "shot_1_plus_majority" if not anchor else "explicit_anchor",
        "shot_count": len(prompts),
        "lock_clause": lock_clause(sheet),
    }


def lock_clause(anchor: dict) -> str:
    parts = []
    labels = {
        "character": "same character",
        "hair_style": "same hairstyle",
        "hair_color": "same hair color",
        "outfit_item": "same outfit",
        "outfit_color": "same outfit color",
        "scene": "same scene",
        "lighting": "same lighting/color grade",
        "time_of_day": "same time of day",
        "prop": "same prop",
    }
    for key, label in labels.items():
        if anchor.get(key):
            parts.append(f"{label}: {', '.join(anchor[key])}")
    if not parts:
        return ""
    return "Continuity lock — " + "; ".join(parts) + ". Do not change these between shots."


def check_consistency(shots, anchor: dict | None = None) -> dict:
    prompts = _normalize_shots(shots)
    if len(prompts) < 2:
        return {"score": 100, "issues": [], "note": "Need at least 2 shots to check continuity.",
                "anchor": build_anchor_sheet(prompts, anchor)["anchor"]}
    sheet = build_anchor_sheet(prompts, anchor)["anchor"]
    issues = []
    for idx, prompt in enumerate(prompts):
        slots = extract_slots(prompt)
        for category, anchor_values in sheet.items():
            found = slots.get(category, [])
            if found and not set(found) & set(anchor_values):
                sev = SEVERITY.get(category, "medium")
                issues.append({
                    "shot": idx + 1,
                    "category": category,
                    "severity": sev,
                    "anchor": anchor_values,
                    "found": found,
                    "message": f"Shot {idx + 1}: {category} is {found}, anchor is {anchor_values}.",
                })
            elif not found and idx > 0 and category in MUST_RESTATE:
                issues.append({
                    "shot": idx + 1,
                    "category": category,
                    "severity": "low",
                    "anchor": anchor_values,
                    "found": [],
                    "message": f"Shot {idx + 1}: {category} not restated; video models may drift. Restate {anchor_values}.",
                })
    score = max(0, 100 - sum(PENALTY[i["severity"]] for i in issues))
    return {
        "score": score,
        "verdict": "consistent" if score >= 90 else ("minor drift" if score >= 70 else "major drift"),
        "anchor": sheet,
        "issues": issues,
        "shot_count": len(prompts),
        "method": "deterministic keyword rules (EN+ZH); checks prompt text, not rendered video",
    }


def fix_prompts(shots, anchor: dict | None = None) -> dict:
    prompts = _normalize_shots(shots)
    sheet = build_anchor_sheet(prompts, anchor)["anchor"]
    clause = lock_clause(sheet)
    report = check_consistency(prompts, anchor)
    fixed = []
    for idx, prompt in enumerate(prompts):
        text = prompt.strip()
        # strip surface forms of conflicting values in this shot
        slots = extract_slots(text)
        for category, anchor_values in sheet.items():
            for value in slots.get(category, []):
                if value not in anchor_values:
                    for form in LEXICON.get(category, {}).get(value, []):
                        text = re.sub(re.escape(form), "", text, flags=re.IGNORECASE)
                    if category == "outfit_color":
                        for form in COLORS.get(value, []):
                            text = re.sub(re.escape(form), "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s{2,}", " ", text)
        text = re.sub(r"\bwith (in|on|at)\b", r"\1", text)
        text = re.sub(r"\s+([,，])", r"\1", text).strip(" ,，")
        fixed.append({
            "shot": idx + 1,
            "original": prompt,
            "fixed": (text + ". " + clause).strip() if clause else text,
        })
    return {"anchor": sheet, "lock_clause": clause, "score_before": report["score"],
            "issues": report["issues"], "fixed_prompts": fixed}
