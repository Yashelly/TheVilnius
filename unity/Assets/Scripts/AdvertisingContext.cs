using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace CityHarness
{
    [ExecuteAlways]
    public sealed class AdvertisingContext : MonoBehaviour
    {
        [Serializable]
        private sealed class Surface
        {
            public string name;
            public Color color;
            public float[] vertices;
            public int[] triangles;
        }

        [Serializable]
        private sealed class Model
        {
            public Surface[] surfaces;
        }

        public TextAsset context;
        public Shader surfaceShader;
        private readonly List<UnityEngine.Object> generated = new();

        private void OnEnable()
        {
            if (!context || !surfaceShader)
                return;
            var model = JsonUtility.FromJson<Model>(context.text);
            foreach (var surface in model.surfaces)
            {
                var vertices = new Vector3[surface.vertices.Length / 3];
                for (int i = 0; i < vertices.Length; i++)
                    vertices[i] = new Vector3(surface.vertices[3 * i], surface.vertices[3 * i + 1], surface.vertices[3 * i + 2]);

                var mesh = new Mesh
                {
                    hideFlags = HideFlags.DontSave,
                    indexFormat = vertices.Length > 65535 ? IndexFormat.UInt32 : IndexFormat.UInt16,
                    vertices = vertices,
                    triangles = surface.triangles,
                };
                mesh.RecalculateNormals();
                var material = new Material(surfaceShader) { hideFlags = HideFlags.DontSave, color = surface.color };
                var part = new GameObject(surface.name) { hideFlags = HideFlags.DontSave };
                part.transform.SetParent(transform, false);
                part.AddComponent<MeshFilter>().sharedMesh = mesh;
                part.AddComponent<MeshRenderer>().sharedMaterial = material;
                generated.Add(part);
                generated.Add(mesh);
                generated.Add(material);
            }
        }

        private void OnDisable()
        {
            foreach (var asset in generated)
                AdvertisingDisplay.Dispose(asset);
            generated.Clear();
        }
    }
}
