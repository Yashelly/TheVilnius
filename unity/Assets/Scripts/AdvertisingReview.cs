using UnityEngine;
using UnityEngine.Rendering;

namespace CityHarness
{
    public sealed class AdvertisingReview : MonoBehaviour
    {
        public Camera reviewCamera;
        public Light sun;
        public AdvertisingDisplay[] displays;
        private int index;
        private bool night;

        private void Start()
        {
            if (displays.Length > 0)
                Focus(0);
            ApplyLight();
        }

        private void Update()
        {
            if (Input.GetKeyDown(KeyCode.N))
                ToggleLight();
            if (Input.GetKeyDown(KeyCode.RightArrow))
                Focus(index + 1);
            if (Input.GetKeyDown(KeyCode.LeftArrow))
                Focus(index - 1);
        }

        private void ToggleLight()
        {
            night = !night;
            ApplyLight();
        }

        private void ApplyLight()
        {
            RenderSettings.ambientMode = AmbientMode.Flat;
            RenderSettings.ambientLight = night ? new Color(.16f, .20f, .29f) : new Color(.65f, .67f, .69f);
            sun.intensity = night ? .13f : 1f;
            sun.color = night ? new Color(.69f, .79f, 1f) : new Color(1f, .95f, .82f);
            reviewCamera.backgroundColor = night ? new Color(.045f, .066f, .11f) : new Color(.66f, .76f, .84f);
            foreach (var display in displays)
                display.SetNight(night);
        }

        private void Focus(int requested)
        {
            if (displays.Length == 0)
                return;
            index = (requested % displays.Length + displays.Length) % displays.Length;
            var display = displays[index];
            float distance = Mathf.Max(4.5f, Mathf.Max(display.widthM, display.heightM) * 1.65f);
            Vector3 position = display.FaceCenter + display.transform.forward * distance + display.transform.right * (distance * .25f);
            position.y = display.transform.position.y + Mathf.Max(1.7f, display.baseHeightM * .65f);
            reviewCamera.transform.SetPositionAndRotation(position, Quaternion.LookRotation(display.FaceCenter - position, Vector3.up));
        }

        private void OnGUI()
        {
            if (displays.Length == 0)
                return;
            var display = displays[index];
            GUILayout.BeginArea(new Rect(16, 16, 300, 150), GUI.skin.box);
            GUILayout.Label($"{index + 1}/{displays.Length}  {display.kind}  ·  {display.sourceId}");
            GUILayout.Label($"{display.mount}  ·  {display.lighting}");
            GUILayout.BeginHorizontal();
            if (GUILayout.Button("Previous"))
                Focus(index - 1);
            if (GUILayout.Button("Next"))
                Focus(index + 1);
            if (GUILayout.Button(night ? "Day" : "Night"))
                ToggleLight();
            GUILayout.EndHorizontal();
            GUILayout.EndArea();
        }
    }
}
