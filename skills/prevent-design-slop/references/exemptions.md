# The project's exemptions file

`design-exemptions.md` is optional. It lists what a brand does on purpose, so a review does not report the brand's own signature as slop. Without it the skill works the same: it deduces the brand from what exists and asks when in doubt.

Put it in the project's root, in `docs/` or beside the brand guide. If it lives elsewhere, name its path in the project's agent instructions. It belongs to the project, never to this skill's folder, which is replaced on every update.

## What to write

- **Allowed:** one row per signal, with its id from `signals.md`, where it is allowed, its limit and the reason. The limit matters most: an exemption with no limit hides the case where the signature became a habit.
- **Not exempt:** what people might take for the brand and is not.
- **Values for the script:** one `json` block, which `check_design.py` reads. Every key is optional.

| Key | Effect |
|---|---|
| `allow` | Signal ids. The script still counts them, marked as allowed |
| `fonts` | The brand's families. Any other family in use is a defect |
| `colors` | The brand's colors in hex. Any other opaque color is a defect |
| `min_text_px` | Smallest text allowed, instead of 12 |
| `contrast` | Color pairs the brand uses knowing that their contrast is low: `text`, the lowest ratio accepted (`min`) and, if wanted, the background (`on`) and the smallest `size` in px |
| `ignore` | CSS selectors to leave out, such as an embedded widget |

Add a row when the user says that something reported is intended and will be again. Remove it when the brand changes. The user approves both.

## Example

An invented brand, Low Tide Almanac, which prints tide tables for small harbors:

````markdown
# Design exemptions: Low Tide Almanac

## Allowed

| Signal | Where | Limit | Reason |
|---|---|---|---|
| `eyebrow` | Harbor pages | Only the harbor's code and the date | It is how the printed tables are indexed |
| `side-stripe` | Rows of the tide table | Only the row of the next high tide | The mark sailors look for |
| `default-palette` | Everywhere | Cream paper and one red | The paper and ink of the 1960s edition |

## Not exempt

- Wave illustrations as a background: the tables are the image.
- Numbered features: only the steps to read a table are numbered.

## Values for the script

```json
{
  "allow": ["eyebrow", "side-stripe", "default-palette"],
  "fonts": ["Harbor Grotesk", "Tide Mono"],
  "colors": ["#F4EBD9", "#1B1B1B", "#D9472B"],
  "min_text_px": 14,
  "contrast": [{"text": "#D9472B", "on": "#F4EBD9", "min": 3.5, "size": 18}],
  "ignore": [".map-embed"]
}
```
````
