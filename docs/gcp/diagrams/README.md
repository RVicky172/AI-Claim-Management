# Diagrams

The SVG files are shown in the [high-level design](../02-high-level-design.md), the [four systems](../../systems/README.md)
and each system's page. They serve every track, not only Google Cloud. Do not edit them by hand; change the source and
create them again.

Every diagram, 00 to 44 (27 to 41: one for each [Google Cloud service](../07-services-and-workflows.md); 42 to 44: [networking](../../shared/06-networking.md)), is drawn by [`scripts/draw_diagrams.py`](../../../scripts/draw_diagrams.py): boxes, sequences,
states and database tables, in one style. The script uses only the Python standard library. The project does not use
Mermaid.

```powershell
python scripts/draw_diagrams.py   # run from the repository root; running it twice changes nothing
```

**Colours:** blue = web service, green = Kafka worker, yellow = stored data, purple = Kafka, dashed = external or later.
In decisions: green = approved, red = rejected, yellow = needs review.
