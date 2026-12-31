# Video Prompt Consistency Checker (MCP server)

Catch continuity drift in AI-video shot prompts **before** you spend generation
credits. Feed the ordered shot prompts; the server extracts an anchor sheet
(character, hairstyle, outfit, scene, lighting, props) from shot 1 and flags
every later shot that contradicts it — outfit color flips, hairstyle changes,
scene jumps, lighting shifts — then returns corrected prompts with a
continuity lock clause appended to each shot.

- Deterministic keyword rules, **English + Chinese** prompts.
- No model calls, no API key, no network. Runs anywhere Python 3.11+ runs.
- Honest scope: it checks what your **prompt text** says. It is not a vision
  model and cannot guarantee what a video model renders.

## Tools

| Tool | What it does |
|---|---|
| `check_consistency` | Score 0–100 + per-shot issues with severity (`high`/`medium`/`low`) |
| `fix_prompts` | Corrected prompts: conflicting descriptors removed, lock clause appended |
| `build_anchor_sheet` | Anchor table from shot 1 (majority-filled) + reusable lock clause |

Input for all three: `{"shots": ["prompt 1", "prompt 2", ...], "anchor": {...optional...}}`

## Example

Input shots:

1. `A young woman with long hair in a red dress, sitting in a cafe, warm light, holding a coffee cup`
2. `A young woman with short hair in a blue dress, sitting in a cafe, warm light`

`check_consistency` returns score **50** ("major drift") with two high-severity
issues: shot 2 `hair_style` is `short hair` (anchor `long hair`), and
`outfit_color` is `blue` (anchor `red`).

`fix_prompts` returns shot 2 as:

> A young woman in a dress, sitting in a cafe, warm light. Continuity lock —
> same character: young woman; same hairstyle: long hair; same outfit: dress;
> same outfit color: red; same scene: cafe; same lighting/color grade: warm
> light; same prop: coffee cup. Do not change these between shots.

Chinese works the same way: `年轻女子，长发，穿红色连衣裙，坐在咖啡店里，暖色调`
vs `…穿蓝色连衣裙…` flags `outfit_color` on shot 2.

## Run locally (stdio)

```bash
python3 server.py   # speaks MCP JSON-RPC over stdio, zero dependencies
python3 tests/test_consistency.py
```

MCP client config example:

```json
{
  "mcpServers": {
    "video-prompt-consistency": {
      "command": "python3",
      "args": ["/path/to/server.py"]
    }
  }
}
```

## Limitations

- Keyword lexicon, not semantics: unusual phrasings can be missed, and a
  deliberate costume/scene change will be flagged (pass an explicit `anchor`
  per segment, or split the shot list at intentional changes).
- Checks prompts only — always review generated frames for visual drift.
