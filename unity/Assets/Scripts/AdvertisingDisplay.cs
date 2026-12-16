using System.Collections.Generic;
using UnityEngine;

namespace CityHarness
{
    [ExecuteAlways]
    public sealed class AdvertisingDisplay : MonoBehaviour
    {
        public string sourceId;
        public string kind;
        public string mount;
        public string lighting;
        public string creativeId;
        public string cap;
        public string variant;
        public Texture2D creative;
        public Shader surfaceShader;
        public float widthM;
        public float heightM;
        public float baseHeightM;
        public float totalHeightM;
        public float headingDegrees;
        public int faces;
        public int supports;

        private GameObject model;
        private Material frame;
        private Material paper;
        private readonly List<Mesh> meshes = new();
        private readonly List<Light> spotlights = new();

        public Vector3 FaceCenter => transform.TransformPoint(0, baseHeightM + heightM / 2f, 0);

        private void OnEnable() => Rebuild();
        private void OnDisable() => Clear();

        private void Rebuild()
        {
            Clear();
            if (!surfaceShader)
                return;
            model = new GameObject("Display geometry") { hideFlags = HideFlags.DontSave };
            model.transform.SetParent(transform, false);
            Color frameColor = kind == "poster-column" ? new Color(.20f, .24f, .22f) : new Color(.21f, .24f, .24f);
            frame = new Material(surfaceShader) { hideFlags = HideFlags.DontSave, color = frameColor };
            paper = new Material(surfaceShader) { hideFlags = HideFlags.DontSave, color = creative ? Color.white : new Color(.83f, .79f, .69f) };
            paper.mainTexture = creative;

            float center = baseHeightM + heightM / 2f;
            if (kind == "poster-column")
            {
                float radius = widthM / 2f;
                float shoulder = baseHeightM + heightM;
                float capHeight = totalHeightM - shoulder;
                float crown = capHeight >= .035f && capHeight <= 1.2f ? capHeight : cap == "dome" ? .27f : .10f;
                float baseDepth = Mathf.Max(.06f, baseHeightM);
                Primitive("Plinth", PrimitiveType.Cylinder, baseDepth / 2f, widthM * 1.05f, baseDepth / 2f, widthM * 1.05f);
                if (cap == "dome")
                    Roof(radius * 1.10f, crown, shoulder);
                else if (cap != "none")
                    Primitive("Rim", PrimitiveType.Cylinder, shoulder + crown / 2f, widthM * 1.10f, crown / 2f, widthM * 1.10f);
                Face("Poster wrap", Cylinder(radius, heightM, faces), center, 0);
            }
            else
            {
                float depth = kind == "banner" ? .035f : kind == "panel" ? .16f : .23f;
                float trim = kind == "banner" ? .015f : Mathf.Min(widthM, heightM) * .028f;
                float faceWidth = widthM - 2f * trim;
                float faceHeight = heightM - 2f * trim;
                if (creative)
                {
                    float aspect = (float)creative.width / creative.height;
                    faceHeight = Mathf.Min(faceHeight, faceWidth / aspect);
                    faceWidth = faceHeight * aspect;
                }
                bool rear = mount == "freestanding" && (faces > 1 || faces == 0 && kind == "panel");
                Primitive("Frame", PrimitiveType.Cube, center, widthM, heightM, depth);
                var plane = Quad(faceWidth, faceHeight);
                Face("Front poster", plane, center, depth / 2f + .006f);
                if (rear)
                    Face("Rear poster", plane, center, -depth / 2f - .006f, true);
                if (mount == "freestanding" && baseHeightM > .04f)
                {
                    float post = kind == "billboard" ? .20f : .14f;
                    if (variant == "pylon")
                        Primitive("Plinth", PrimitiveType.Cube, baseHeightM / 2f, widthM * .66f, baseHeightM, depth);
                    else
                    {
                        int count = supports >= 1 && supports <= 5 ? supports : kind == "billboard" ? 2 : 1;
                        for (int i = 0; i < count; i++)
                        {
                            float x = count == 1 ? 0 : widthM * Mathf.Lerp(-.31f, .31f, (float)i / (count - 1));
                            Primitive($"Support {i + 1}", PrimitiveType.Cube, (baseHeightM - .12f) / 2f, post, baseHeightM + .12f, post, x);
                        }
                    }
                }
                if (lighting == "external")
                {
                    AddSpotlights(1f, depth / 2f);
                    if (rear)
                        AddSpotlights(-1f, depth / 2f);
                }
            }
            SetNight(false);
        }

        public void SetNight(bool night)
        {
            if (!paper)
                return;
            float strength = lighting switch
            {
                "backlit" => night ? .72f : 0f,
                "digital" => night ? 1.05f : .20f,
                _ => 0f
            };
            paper.SetFloat("_Emission", strength);
            foreach (var spotlight in spotlights)
                spotlight.enabled = night;
        }

        private void Primitive(string label, PrimitiveType type, float y, float xSize, float ySize, float zSize, float x = 0, float z = 0)
        {
            if (ySize <= 0)
                return;
            var part = GameObject.CreatePrimitive(type);
            part.name = label;
            part.hideFlags = HideFlags.DontSave;
            part.transform.SetParent(model.transform, false);
            part.transform.localPosition = new Vector3(x, y, z);
            part.transform.localScale = new Vector3(xSize, ySize, zSize);
            part.GetComponent<MeshRenderer>().sharedMaterial = frame;
            if (type == PrimitiveType.Cube)
                Dispose(part.GetComponent<BoxCollider>());
            else
                Dispose(part.GetComponent<CapsuleCollider>());
        }

        private void Face(string label, Mesh mesh, float y, float z, bool reverse = false)
        {
            if (!meshes.Contains(mesh))
                meshes.Add(mesh);
            var part = new GameObject(label) { hideFlags = HideFlags.DontSave };
            part.transform.SetParent(model.transform, false);
            part.transform.localPosition = new Vector3(0, y, z);
            if (reverse)
                part.transform.localRotation = Quaternion.Euler(0, 180f, 0);
            part.AddComponent<MeshFilter>().sharedMesh = mesh;
            part.AddComponent<MeshRenderer>().sharedMaterial = paper;
        }

        private void AddSpotlights(float side, float depth)
        {
            float reach = Mathf.Clamp(heightM * .35f, .48f, 1.30f);
            float rail = baseHeightM + heightM + .07f;
            float offset = (depth + reach) * side;
            for (int i = -1; i <= 1; i += 2)
            {
                float x = widthM * .25f * i;
                Primitive("Fixture arm", PrimitiveType.Cube, rail, .045f, .055f, reach, x, (depth + reach / 2f) * side);
                Primitive("Spotlight housing", PrimitiveType.Cube, rail, .18f, .10f, .17f, x, offset);
                var fixture = new GameObject("External spotlight") { hideFlags = HideFlags.DontSave };
                fixture.transform.SetParent(model.transform, false);
                Vector3 position = new Vector3(x, rail - .08f, offset);
                Vector3 target = new Vector3(x * .80f, baseHeightM + heightM * .47f, depth * side);
                fixture.transform.localPosition = position;
                fixture.transform.localRotation = Quaternion.LookRotation(target - position);
                var lamp = fixture.AddComponent<Light>();
                lamp.type = LightType.Spot;
                lamp.color = new Color(1f, .89f, .69f);
                lamp.spotAngle = 76f;
                lamp.innerSpotAngle = 45f;
                lamp.intensity = .85f;
                lamp.range = Mathf.Max(3f, heightM + baseHeightM * .55f);
                lamp.renderMode = LightRenderMode.ForcePixel;
                lamp.shadows = LightShadows.Soft;
                lamp.shadowNearPlane = .04f;
                spotlights.Add(lamp);
            }
        }

        private void Roof(float radius, float height, float shoulder)
        {
            // A lathed dome profile keeps the rim low and the crown within the surveyed height.
            const int segments = 36;
            const int rings = 5;
            var vertices = new Vector3[(segments + 1) * (rings + 1)];
            var triangles = new int[segments * rings * 6];
            for (int j = 0; j <= rings; j++)
            {
                float elevation = Mathf.PI * .5f * j / rings;
                for (int i = 0; i <= segments; i++)
                {
                    float angle = 2f * Mathf.PI * i / segments;
                    int index = j * (segments + 1) + i;
                    float r = radius * Mathf.Cos(elevation);
                    vertices[index] = new Vector3(-Mathf.Sin(angle) * r, Mathf.Sin(elevation) * height, Mathf.Cos(angle) * r);
                    if (i == segments || j == rings)
                        continue;
                    int next = index + segments + 1;
                    int first = (j * segments + i) * 6;
                    triangles[first] = index;
                    triangles[first + 1] = next;
                    triangles[first + 2] = next + 1;
                    triangles[first + 3] = index;
                    triangles[first + 4] = next + 1;
                    triangles[first + 5] = index + 1;
                }
            }
            var mesh = new Mesh { hideFlags = HideFlags.DontSave, vertices = vertices, triangles = triangles };
            mesh.RecalculateNormals();
            meshes.Add(mesh);
            var part = new GameObject("Domed cap") { hideFlags = HideFlags.DontSave };
            part.transform.SetParent(model.transform, false);
            part.transform.localPosition = Vector3.up * shoulder;
            part.AddComponent<MeshFilter>().sharedMesh = mesh;
            part.AddComponent<MeshRenderer>().sharedMaterial = frame;
        }

        private static Mesh Quad(float width, float height)
        {
            float x = width / 2f;
            float y = height / 2f;
            return new Mesh
            {
                hideFlags = HideFlags.DontSave,
                vertices = new[] { new Vector3(x, -y, 0), new Vector3(-x, -y, 0), new Vector3(-x, y, 0), new Vector3(x, y, 0) },
                uv = new[] { Vector2.zero, Vector2.right, Vector2.one, Vector2.up },
                normals = new[] { Vector3.forward, Vector3.forward, Vector3.forward, Vector3.forward },
                triangles = new[] { 0, 3, 2, 0, 2, 1 },
            };
        }

        private static Mesh Cylinder(float radius, float height, int reportedFaces)
        {
            const int segments = 36;
            int repeats = reportedFaces > 0 ? reportedFaces : 3;
            var vertices = new Vector3[(segments + 1) * 2];
            var normals = new Vector3[vertices.Length];
            var uv = new Vector2[vertices.Length];
            var triangles = new int[segments * 6];
            for (int i = 0; i <= segments; i++)
            {
                float u = (float)i / segments;
                float angle = (u - .5f / repeats) * 2f * Mathf.PI;
                var normal = new Vector3(-Mathf.Sin(angle), 0, Mathf.Cos(angle));
                int start = i * 2;
                vertices[start] = normal * radius + Vector3.down * height / 2f;
                vertices[start + 1] = normal * radius + Vector3.up * height / 2f;
                normals[start] = normals[start + 1] = normal;
                uv[start] = new Vector2(u * repeats, 0);
                uv[start + 1] = new Vector2(u * repeats, 1);
                if (i == segments)
                    break;
                int first = i * 6;
                triangles[first] = start;
                triangles[first + 1] = start + 1;
                triangles[first + 2] = start + 3;
                triangles[first + 3] = start;
                triangles[first + 4] = start + 3;
                triangles[first + 5] = start + 2;
            }
            return new Mesh
            {
                hideFlags = HideFlags.DontSave, vertices = vertices, uv = uv, normals = normals, triangles = triangles,
            };
        }

        private void Clear()
        {
            Dispose(model);
            Dispose(frame);
            Dispose(paper);
            foreach (var mesh in meshes)
                Dispose(mesh);
            meshes.Clear();
            spotlights.Clear();
        }

        internal static void Dispose(Object asset)
        {
            if (!asset)
                return;
            if (Application.isPlaying)
                Destroy(asset);
            else
                DestroyImmediate(asset);
        }
    }
}
