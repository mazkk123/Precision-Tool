"""Drag this file into the Maya viewport to add a Precision Tool button to
the current shelf and open the tool."""
import os
import sys

COMMAND = '''import sys
path = {path!r}
if path not in sys.path:
    sys.path.insert(0, path)
import precision_tool
precision_tool.show()
'''


def onMayaDroppedPythonFile(*_):
    import maya.cmds as cmds
    import maya.mel as mel

    source = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), 'src').replace('\\', '/')
    command = COMMAND.format(path=source)

    shelf = cmds.tabLayout(mel.eval('$tmp = $gShelfTopLevel'),
                           query=True, selectTab=True)
    for button in cmds.shelfLayout(shelf, query=True, childArray=True) or []:
        if (cmds.shelfButton(button, exists=True)
                and cmds.shelfButton(button, query=True, label=True)
                == 'Precision Tool'):
            cmds.deleteUI(button)
    cmds.shelfButton(
        parent=shelf, label='Precision Tool', imageOverlayLabel='PT',
        annotation='Live component labels in the viewport',
        image='polyMesh.png', sourceType='python', command=command)

    if source not in sys.path:
        sys.path.insert(0, source)
    import precision_tool
    precision_tool.show()
