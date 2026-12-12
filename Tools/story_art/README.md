# Story art (Blender → pixel art)

The story scene and the first-person hands are modelled in Blender from code, rendered at 4x with
Cycles and pixelated, so they stay small in the app (a few KB each) and can be re-rendered after a change.

```
pip install bpy pillow            # or use Blender itself: blender -b -P <script> -- <out_dir>
python Tools/story_art/blender_npc.py pov/ pov_hands_bag   # first-person hands (empty)
python Tools/story_art/pixelate.py --illustration pov/pov_hands_bag.png Assets/Core/Sprites/Story/pov_hands_bag.png
python Tools/story_art/blender_street.py scene/            # Baku street, morning (about 3 minutes on a CPU)
python Tools/story_art/pixelate.py --scene scene/story_bg_02.png Assets/Core/Sprites/Story/story_bg_02.png
```

Then run **Chevir > AzSLD > Create Or Update Pack Skeleton** in Unity so the stories pick up the new frames.

The character (Aysel) is drawn by hand: `Assets/Core/Sprites/Characters/aysel_*.png` (neutral, talk, blink, happy,
wave; one canvas size so the frames line up). `blender_npc.py` can still render a placeholder character.
