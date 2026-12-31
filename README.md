# Precision Tool

Shows vertex, edge and face information as live labels in the Maya viewport.
Labels are drawn by a Viewport 2.0 plug-in instead of being created as scene
nodes, so they follow the mesh as it moves, deforms or plays back.

![The tool window](images/precision_tool_ui.png)

Requires Maya 2022 or later (Python 3) with Viewport 2.0.

## Install

1. Download or clone this repository to a folder you will keep.
2. Drag `install.py` from that folder into a Maya viewport.

This adds a **Precision Tool** button to the current shelf and opens the tool.
Maya may ask for permission to run the script or load the plug-in.

To run it without a shelf button, open `src/precision_pivot_control.py` with
File > Open Script in the Script Editor and execute it, or run:

```python
import sys
sys.path.insert(0, '/path/to/Precision-Tool/src')
import precision_tool
precision_tool.show()
```

## Use

1. Select one or more polygon meshes.
2. Under **Labels**, turn on what you want to see. The dot beside each row
   matches the label colour in the viewport.
3. Move the object or the camera. The labels update on every redraw.

| Control | What it does |
| --- | --- |
| Labels on/off | Hides every label without losing your setup |
| Pin | Keeps labelling the same objects when the selection changes |
| Whole mesh / Selected components | Labels everything, or only the components you select |
| World space / Object space | Which space the printed values are in |
| Fade | Labels stay on top; distant and back-facing ones are dimmed |
| Hide behind | Labels behind geometry are hidden by the viewport depth buffer |
| X-ray | Every label on top at full strength |
| Dark backing | Dark box behind the text for contrast |
| Avoid overlaps | Skips labels that would cover a nearer one; zoom in for more |
| Bake labels | Creates real annotation nodes, saved with the scene |

Baked annotations are parented under the mesh, so they move with it, but their
text is fixed at the moment you bake. **Delete baked** only removes annotations
made by this tool.

## Limits

- At most 10,000 components of each kind are examined per redraw. Larger meshes
  are sampled evenly and the status bar says so. Use **Selected components**
  for exact results on dense meshes.
- The overlay is a hidden locator. Turning off Show > Locators, or using
  Isolate Select, hides the labels too.

## Development

```
python -m unittest discover -s tests
```

The tests run without Maya. The UI tests need PySide6 or PySide2.

### Checking in Maya

The Maya-facing code is only tested against a fake API, so check these by hand:

- Labels follow a mesh while it is dragged, deformed and played back.
- Each depth mode behaves as described, with a second object in front.
- Labels sit on their components in Fade and X-ray, including in split views.
- Clicking a label selects the mesh behind it, not the overlay.
- Text is legible with the dark backing on and off.
- Bake, undo, rename and delete.
- Closing the tool, opening a new scene, and saving leave no overlay node.
