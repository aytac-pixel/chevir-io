using System.Collections;
using Cevir.Core.Stories;
using UnityEngine;
using UnityEngine.UI;

namespace Cevir.Core.UI
{
    /// <summary>
    /// The story character in the first-person scene (built on Aytac's AyselCharacter): walks up from the distance
    /// (grows and lowers toward the camera with a step bob), then breathes, sways, blinks (sometimes twice), moves the
    /// mouth with the voice clip's loudness (or flaps it when a line has no voice), tilts and bobs while talking, and
    /// pops a little when the pose changes. Sprites cross-fade so pose and face changes look smooth.
    /// </summary>
    public sealed class NpcActorUI : MonoBehaviour
    {
        [SerializeField] private Image body;
        [Header("Size and place (1080 x 1920 reference screen)")]
        [Tooltip("Height of the standing character in pixels; the width follows the art.")]
        [SerializeField] private float heightPixels = 860f;
        [Tooltip("Where her feet stand, in pixels from the bottom of the screen.")]
        [SerializeField] private float feetY = 400f;
        [SerializeField] private float farScale = 0.42f;
        [SerializeField] private float farLift = 300f;

        [Header("Cross-fade (seconds)")]
        [SerializeField] private float poseFade = 0.3f;
        [SerializeField] private float faceFade = 0.05f;

        [Header("Blinking")]
        [SerializeField] private Vector2 blinkInterval = new Vector2(2.5f, 5.5f);
        [SerializeField] private float blinkDuration = 0.12f;
        [SerializeField, Range(0, 1)] private float doubleBlinkChance = 0.2f;

        [Header("Mouth from the voice")]
        [SerializeField] private float gain = 1f;
        [SerializeField] private float openThreshold = 0.035f;
        [SerializeField] private float closeThreshold = 0.018f;
        [SerializeField] private float minMouthHold = 0.07f;
        [SerializeField] private float maxMouthOpen = 0.22f;

        [Header("Body")]
        [SerializeField] private float breathPeriod = 3.2f;
        [SerializeField] private float breathAmount = 0.010f;
        [SerializeField] private float idleSwayDegrees = 0.35f;
        [SerializeField] private float talkTiltDegrees = 0.9f;
        [SerializeField] private float talkBobPixels = 4f;
        [SerializeField] private float popImpulse = 0.5f;

        private StoryCharacter _character;
        private NpcPose _pose;
        private bool _poseChanged;
        private Image _fade;
        private Sprite _shown;
        private Coroutine _fadeRoutine;

        private bool _talking;
        private AudioSource _voice;
        private bool _mouthOpen;
        private float _lastMouthSwitch;
        private float _level;
        private float _nextFlap;
        private float _talkEnergy;
        private readonly float[] _samples = new float[256];

        private bool _blinking;
        private float _nextBlink;
        private float _blinkEnd;
        private bool _pendingDoubleBlink;

        private float _punch, _punchVelocity;
        private Vector2 _home;
        private bool _homeSet;
        private bool _walking;
        private RectTransform _rig;
        private Vector2 _rigHome;

        private RectTransform Rt => (RectTransform)transform;

        private void Awake()
        {
            CaptureHome();
            SetupLayers();
            ScheduleBlink();
        }

        private void CaptureHome()
        {
            if (_homeSet) return;
            _home = Rt.anchoredPosition;
            if (feetY > 0f) _home.y = feetY;
            _homeSet = true;
        }

        /// <summary>The body image is the base layer; a copy on top of it fades in the next sprite.</summary>
        private void SetupLayers()
        {
            if (body == null || _rig != null) return;
            _rig = body.rectTransform;
            _rig.pivot = new Vector2(0.5f, 0f); // breathe and sway from the feet
            _rigHome = _rig.anchoredPosition;
            body.preserveAspect = true;
            body.raycastTarget = false;

            var go = new GameObject("Fade", typeof(RectTransform));
            go.transform.SetParent(_rig, false);
            var rt = (RectTransform)go.transform;
            rt.anchorMin = Vector2.zero;
            rt.anchorMax = Vector2.one;
            rt.offsetMin = rt.offsetMax = Vector2.zero;
            _fade = go.AddComponent<Image>();
            _fade.preserveAspect = true;
            _fade.raycastTarget = false;
            SetAlpha(_fade, 0f);
        }

        public void Bind(StoryCharacter character)
        {
            CaptureHome();
            SetupLayers();
            _character = character;
            _pose = NpcPose.Idle;
            // Keep the height, match the width to the art so the feet stay on the ground line.
            Sprite art = character != null ? character.idle : null;
            float height = heightPixels > 0f ? heightPixels : Rt.sizeDelta.y;
            if (art != null && art.rect.height > 0f)
                Rt.sizeDelta = new Vector2(height * art.rect.width / art.rect.height, height);
            StopTalking();
            SetFar();
            _shown = null;
            ShowSprite(Resolve(), 0f);
            // Without art (the story asset still points at deleted sprites) hide the image instead of a white box.
            body.enabled = body.sprite != null;
        }

        public void SetFar()
        {
            Rt.localScale = Vector3.one * farScale;
            Rt.anchoredPosition = _home + new Vector2(0f, farLift);
        }

        public void SetNear()
        {
            Rt.localScale = Vector3.one;
            Rt.anchoredPosition = _home;
        }

        public IEnumerator Approach(float seconds)
        {
            _walking = true;
            for (float t = 0f; t < seconds; t += Time.deltaTime)
            {
                float k = Mathf.SmoothStep(0f, 1f, t / seconds);
                float bob = Mathf.Abs(Mathf.Sin(t * Mathf.PI * 3.2f)) * 18f * (1f - k * 0.6f);
                Rt.localScale = Vector3.one * Mathf.Lerp(farScale, 1f, k);
                Rt.anchoredPosition = _home + new Vector2(0f, Mathf.Lerp(farLift, 0f, k) + bob);
                yield return null;
            }

            _walking = false;
            SetNear();
        }

        public void SetPose(NpcPose pose)
        {
            if (pose == _pose) return;
            _pose = pose;
            _poseChanged = true;
            _punchVelocity += popImpulse;
        }

        /// <summary>Talking without a voice clip: the mouth flaps. Use <see cref="SpeakFrom"/> when a clip plays.</summary>
        public void SetTalking(bool talking)
        {
            if (talking)
            {
                _talking = true;
                _nextFlap = Time.time;
            }
            else StopTalking();
        }

        /// <summary>The mouth follows the loudness of what this AudioSource is playing.</summary>
        public void SpeakFrom(AudioSource source)
        {
            _voice = source;
            _talking = true;
        }

        public void StopTalking()
        {
            _voice = null;
            _talking = false;
            _mouthOpen = false;
            _level = 0f;
        }

        private bool IsTalking => _talking;

        private void Update()
        {
            if (_character == null || body == null) return;
            UpdateMouth(Time.deltaTime);
            UpdateBlink();
            bool posed = _poseChanged;
            _poseChanged = false;
            ShowSprite(Resolve(), posed ? poseFade : faceFade);
        }

        private void LateUpdate()
        {
            if (_rig == null) return;
            float dt = Time.deltaTime;
            float t = Time.time;

            _talkEnergy = Mathf.Lerp(_talkEnergy, IsTalking ? 1f : 0f, 1f - Mathf.Exp(-dt * 6f));

            // Pop: a small spring on pose changes.
            _punchVelocity += (-300f * _punch - 18f * _punchVelocity) * dt;
            _punch += _punchVelocity * dt;

            // Breathing keeps the volume: taller and a little narrower, from the feet. Not while walking in.
            float breath = _walking ? 0f : Mathf.Sin(t * Mathf.PI * 2f / breathPeriod);
            float sy = 1f + breath * breathAmount;
            float sx = 1f - breath * breathAmount * 0.5f;
            _rig.localScale = new Vector3(sx * (1f + _punch), sy * (1f + _punch), 1f);

            float sway = Mathf.Sin(t * 0.7f) * idleSwayDegrees;
            float tilt = Mathf.Sin(t * 4.3f) * talkTiltDegrees * _talkEnergy;
            _rig.localRotation = Quaternion.Euler(0f, 0f, sway + tilt);

            float bob = (_mouthOpen ? 1f : 0f) * talkBobPixels * _talkEnergy;
            _rig.anchoredPosition = _rigHome + new Vector2(0f, bob);
        }

        private Sprite Resolve()
        {
            if (_character == null) return null;
            Sprite sprite;
            switch (_pose)
            {
                case NpcPose.Happy:
                    sprite = _character.happy;
                    break;
                case NpcPose.Wave:
                    sprite = _mouthOpen && _character.waveTalking != null ? _character.waveTalking : _character.wave;
                    break;
                case NpcPose.Question when _character.question != null:
                    sprite = _mouthOpen && _character.questionTalking != null ? _character.questionTalking : _character.question;
                    break;
                default:
                    if (_blinking && !_mouthOpen && _character.blink != null) sprite = _character.blink;
                    else sprite = _mouthOpen && _character.talking != null ? _character.talking : _character.idle;
                    break;
            }

            return sprite != null ? sprite : _character.idle;
        }

        // ------------------------------------------------------------------ mouth

        private void UpdateMouth(float dt)
        {
            float now = Time.time;
            if (_voice != null && _voice.isPlaying)
            {
                _voice.GetOutputData(_samples, 0);
                float sum = 0f;
                for (int i = 0; i < _samples.Length; i++) sum += _samples[i] * _samples[i];
                float rms = Mathf.Sqrt(sum / _samples.Length) * gain;
                _level = Mathf.Lerp(_level, rms, 1f - Mathf.Exp(-dt * 25f));

                bool want = _mouthOpen ? _level > closeThreshold : _level > openThreshold;
                if (_mouthOpen && now - _lastMouthSwitch > maxMouthOpen) want = false; // long vowels close briefly
                if (want != _mouthOpen && now - _lastMouthSwitch > minMouthHold)
                {
                    _mouthOpen = want;
                    _lastMouthSwitch = now;
                }
            }
            else if (_talking && _voice == null)
            {
                if (now >= _nextFlap)
                {
                    _mouthOpen = !_mouthOpen;
                    _nextFlap = now + (_mouthOpen ? Random.Range(0.09f, 0.16f) : Random.Range(0.06f, 0.12f));
                }
            }
            else
            {
                // The voice clip ended: the line may still be on screen, but the mouth rests.
                _mouthOpen = false;
                _level = 0f;
            }
        }

        // ------------------------------------------------------------------ blinking

        private void UpdateBlink()
        {
            float now = Time.time;
            if (_blinking)
            {
                if (now < _blinkEnd) return;
                _blinking = false;
                if (_pendingDoubleBlink)
                {
                    _pendingDoubleBlink = false;
                    _nextBlink = now + 0.12f;
                }
                else ScheduleBlink();
            }
            else if (now >= _nextBlink)
            {
                _blinking = true;
                _blinkEnd = now + blinkDuration;
            }
        }

        private void ScheduleBlink()
        {
            _nextBlink = Time.time + Random.Range(blinkInterval.x, blinkInterval.y);
            _pendingDoubleBlink = Random.value < doubleBlinkChance;
        }

        // ------------------------------------------------------------------ cross-fade

        private void ShowSprite(Sprite sprite, float duration)
        {
            if (sprite == null || sprite == _shown || body == null) return;
            if (_fadeRoutine != null)
            {
                StopCoroutine(_fadeRoutine);
                body.sprite = _fade.sprite;
                SetAlpha(_fade, 0f);
                _fadeRoutine = null;
            }

            _shown = sprite;
            body.enabled = true;
            if (duration <= 0f || _fade == null || !isActiveAndEnabled)
            {
                body.sprite = sprite;
                return;
            }

            _fadeRoutine = StartCoroutine(Fade(sprite, duration));
        }

        private IEnumerator Fade(Sprite sprite, float duration)
        {
            _fade.sprite = sprite;
            for (float t = 0f; t < duration; t += Time.deltaTime)
            {
                SetAlpha(_fade, Mathf.SmoothStep(0f, 1f, t / duration));
                yield return null;
            }

            body.sprite = sprite;
            SetAlpha(_fade, 0f);
            _fadeRoutine = null;
        }

        private static void SetAlpha(Image image, float alpha)
        {
            Color c = image.color;
            c.a = alpha;
            image.color = c;
        }
    }
}
