# Diagrams

The SVG files are shown in the [high-level design](../02-high-level-design.md) and the shared
[detailed design](../../system/05-detailed-design.md). Do not edit them by
hand; change the source and create them again.

| Diagrams | Source |
| --- | --- |
| 01, 04, 05, 15, 16, 18, 20, 21 (boxes) | [`scripts/draw_diagrams.py`](../../../scripts/draw_diagrams.py) |
| 02, 03, 10 to 14, 17, 19 (sequence, state, database) | The `.mmd` file with the same name ([Mermaid](https://mermaid.js.org)) |

```powershell
python scripts/draw_diagrams.py             # box diagrams only (run from the repository root)
$env:PUPPETEER_SKIP_DOWNLOAD = "1"
$env:PUPPETEER_EXECUTABLE_PATH = "C:\Program Files\Google\Chrome\Application\chrome.exe"
python scripts/draw_diagrams.py --mermaid   # all; run from the repository root; needs Node.js and Chrome
```

**Colours:** blue = web service, green = Kafka worker, yellow = stored data, purple = Kafka, dashed = external or later.
In decisions: green = approved, red = rejected, yellow = needs review.
