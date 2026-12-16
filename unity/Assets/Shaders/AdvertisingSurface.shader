Shader "City Harness/Advertising Surface"
{
    Properties
    {
        _Color ("Color", Color) = (1, 1, 1, 1)
        _MainTex ("Surface", 2D) = "white" {}
        _Emission ("Face emission", Range(0, 1.2)) = 0
    }

    SubShader
    {
        Tags { "RenderType" = "Opaque" }
        LOD 200

        CGPROGRAM
        #pragma surface ApplySurface Lambert fullforwardshadows
        #pragma target 3.0
        sampler2D _MainTex;
        fixed4 _Color;
        half _Emission;

        struct Input
        {
            float2 uv_MainTex;
        };

        void ApplySurface(Input input, inout SurfaceOutput output)
        {
            fixed3 color = tex2D(_MainTex, input.uv_MainTex).rgb * _Color.rgb;
            output.Albedo = color;
            output.Emission = color * _Emission;
            output.Alpha = 1;
        }
        ENDCG
    }

    FallBack "Diffuse"
}
