using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace Cevir.Core.UI
{
    /// <summary>
    /// Blue (accent) panels have a blue edge, not the dark grey border of the white cards. The bordered panel sprites
    /// multiply the tint into the border, so a blue tint would give a navy edge; this pass swaps any panel tinted with
    /// an accent blue to the flat <see cref="CevirTheme.panelAccent"/> sprite, and back when the tint changes again
    /// (buttons and tiles that turn blue at runtime). The editor builder does the same once when it generates the UI.
    /// </summary>
    [DefaultExecutionOrder(9990)]
    public sealed class AccentEdges : MonoBehaviour
    {
        private const int EveryFrames = 4;

        private readonly HashSet<string> _panelNames = new HashSet<string>();
        private readonly Dictionary<Image, Sprite> _original = new Dictionary<Image, Sprite>();
        private readonly List<Image> _scratch = new List<Image>();
        private readonly List<Image> _dead = new List<Image>();
        private CevirTheme _theme;
        private int _frames;

        public void Configure(CevirTheme theme)
        {
            _theme = theme;
            _panelNames.Clear();
            if (theme == null) return;
            if (theme.panel != null) _panelNames.Add(theme.panel.name);
            if (theme.pill != null) _panelNames.Add(theme.pill.name);
            if (theme.daySprites != null)
            {
                foreach (Sprite sprite in theme.daySprites)
                {
                    if (sprite != null) _panelNames.Add(sprite.name);
                }
            }
        }

        /// <summary>True for the blues the screens use as an accent fill.</summary>
        public static bool IsAccent(Color color)
        {
            Color32 c = color;
            return Same(c, UIPalette.Primary) || Same(c, UIPalette.PrimaryDark) || Same(c, UIPalette.Cyan);
        }

        private static bool Same(Color32 a, Color b)
        {
            Color32 c = b;
            return a.r == c.r && a.g == c.g && a.b == c.b;
        }

        private void LateUpdate()
        {
            if (--_frames > 0) return;
            _frames = EveryFrames;
            if (_theme == null || _theme.panelAccent == null) return;

            foreach (Canvas canvas in FindObjectsOfType<Canvas>())
            {
                if (canvas == null || !canvas.isRootCanvas) continue;
                canvas.GetComponentsInChildren(false, _scratch);
                for (int i = 0; i < _scratch.Count; i++) Apply(_scratch[i]);
            }

            _dead.Clear();
            foreach (KeyValuePair<Image, Sprite> pair in _original)
            {
                if (pair.Key == null) _dead.Add(pair.Key);
            }

            foreach (Image image in _dead) _original.Remove(image);
        }

        private void Apply(Image image)
        {
            Sprite sprite = image.sprite;
            if (sprite == null) return;
            bool accent = IsAccent(image.color);
            if (sprite == _theme.panelAccent)
            {
                Sprite original;
                if (!accent && _original.TryGetValue(image, out original))
                {
                    image.sprite = original;
                    _original.Remove(image);
                }

                return;
            }

            if (accent && image.type == Image.Type.Sliced && _panelNames.Contains(sprite.name))
            {
                _original[image] = sprite;
                image.sprite = _theme.panelAccent;
            }
        }
    }
}
