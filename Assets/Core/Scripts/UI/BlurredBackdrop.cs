using System.Collections;
using UnityEngine;
using UnityEngine.UI;

namespace Cevir.Core.UI
{
    /// <summary>
    /// Backdrop of a pop-up: a blurred picture of the screen behind it instead of a flat grey dim. When the pop-up
    /// opens it is hidden for one frame, the screen is captured, shrunk step by step (each bilinear halving softens it)
    /// and shown stretched back to full size, which reads as a blur. Put it on the full-screen dim object of the pop-up;
    /// the picture goes on a child drawn first, so the pop-up card stays on top. The dim object still blocks touches.
    /// </summary>
    public sealed class BlurredBackdrop : MonoBehaviour
    {
        /// <summary>Width of the smallest copy; smaller means a stronger blur.</summary>
        private const int BlurWidth = 54;

        [Tooltip("Pop-up root hidden for the one frame the screen is captured. Empty: this object.")]
        [SerializeField] private GameObject hideWhileCapturing;
        [Tooltip("Tint over the blurred picture (slightly darker, so the card stands out).")]
        [SerializeField] private Color tint = new Color(0.86f, 0.89f, 0.94f, 1f);

        private RawImage _picture;
        private RenderTexture _blurred;
        private CanvasGroup _hiddenGroup;
        private float _savedAlpha = 1f;

        public void Configure(GameObject popupRoot)
        {
            hideWhileCapturing = popupRoot;
        }

        private void OnEnable()
        {
            EnsurePicture();
            _picture.enabled = false;
            StartCoroutine(Capture());
        }

        private void OnDisable()
        {
            StopAllCoroutines();
            Unhide();
            if (_picture != null)
            {
                _picture.texture = null;
                _picture.enabled = false;
            }

            if (_blurred != null)
            {
                _blurred.Release();
                Destroy(_blurred);
                _blurred = null;
            }
        }

        private void EnsurePicture()
        {
            if (_picture != null) return;
            var go = new GameObject("BlurredScreen", typeof(RectTransform));
            go.layer = gameObject.layer;
            var rt = (RectTransform)go.transform;
            rt.SetParent(transform, false);
            rt.anchorMin = Vector2.zero;
            rt.anchorMax = Vector2.one;
            rt.offsetMin = Vector2.zero;
            rt.offsetMax = Vector2.zero;
            rt.SetAsFirstSibling();
            _picture = go.AddComponent<RawImage>();
            _picture.raycastTarget = false;
            _picture.color = tint;
        }

        private IEnumerator Capture()
        {
            GameObject root = hideWhileCapturing != null ? hideWhileCapturing : gameObject;
            _hiddenGroup = root.GetComponent<CanvasGroup>();
            if (_hiddenGroup == null) _hiddenGroup = root.AddComponent<CanvasGroup>();
            _savedAlpha = _hiddenGroup.alpha;
            _hiddenGroup.alpha = 0f;

            yield return new WaitForEndOfFrame();
            // Read the finished frame straight from the screen (the ScreenCapture module is not in this project).
            var shot = new Texture2D(Screen.width, Screen.height, TextureFormat.RGB24, false);
            shot.ReadPixels(new Rect(0f, 0f, Screen.width, Screen.height), 0, 0, false);
            shot.Apply(false);
            Unhide();
            if (shot == null) yield break;

            _blurred = Shrink(shot);
            Destroy(shot);
            if (_blurred == null) yield break;
            _picture.texture = _blurred;
            _picture.enabled = true;
        }

        private void Unhide()
        {
            if (_hiddenGroup == null) return;
            _hiddenGroup.alpha = _savedAlpha;
            _hiddenGroup = null;
        }

        private static RenderTexture Shrink(Texture source)
        {
            int width = source.width;
            int height = source.height;
            if (width <= 0 || height <= 0) return null;

            Texture current = source;
            RenderTexture temporary = null;
            while (width / 2 >= BlurWidth)
            {
                width /= 2;
                height = Mathf.Max(1, height / 2);
                RenderTexture next = RenderTexture.GetTemporary(width, height, 0);
                next.filterMode = FilterMode.Bilinear;
                Graphics.Blit(current, next);
                if (temporary != null) RenderTexture.ReleaseTemporary(temporary);
                temporary = next;
                current = next;
            }

            var result = new RenderTexture(width, height, 0) { filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp };
            result.Create();
            Graphics.Blit(current, result);
            if (temporary != null) RenderTexture.ReleaseTemporary(temporary);
            return result;
        }
    }
}
