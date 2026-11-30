Shader "Sprites/Ground-Dissolve" {
Properties {

_MainTex ("Diffuse", 2D) = "white" { }

_Bounds ("Bounds", Vector) = (4992,-8,5030,26)

[Header(Dissolve)] _DissolveTex ("DissolveTex", 2D) = "white" { }

_DissolveProgress ("DissolveProgress", Range(0, 1)) = 0.0

_DissolveColor ("DissolveColor", Color) = (0.5,0.5,0.5,0.5)

_DissolveRange ("DissolveRange", Range(0, 1)) = 0.5

_DissolveControl ("_DissolveControl", Range(0, 1)) = 0.5

_DissolveAlpha ("DissolveAlpha", Range(0, 1)) = 1.0

_Color ("Tint", Color) = (1,1,1,1)

_RendererColor ("RendererColor", Color) = (1,1,1,1)

_Flip ("Flip", Vector) = (1,1,1,1)

_AlphaTex ("External Alpha", 2D) = "white" { }

_EnableExternalAlpha ("Enable External Alpha", Float) = 0.0

}
SubShader {
LOD 0
Tags { "QUEUE"="Transparent" "RenderPipeline"="UniversalPipeline" "RenderType"="Transparent" }
Pass {
Tags { "LIGHTMODE"="Universal2D" "QUEUE"="Transparent" "RenderPipeline"="UniversalPipeline" "RenderType"="Transparent" }
Cull Off
ZWrite Off
ZTest LEqual
Blend SrcAlpha OneMinusSrcAlpha, One OneMinusSrcAlpha
BlendOp Add, Add
ColorMask RGBA
Stencil { Ref 0 ReadMask 255 WriteMask 255 Comp Always Pass Keep Fail Keep ZFail Keep }
AlphaToMask Off
CGPROGRAM
#pragma target 4.5
#pragma vertex vert
#pragma fragment frag
#pragma multi_compile __ USE_SHAPE_LIGHT_TYPE_0
#include "UnityCG.cginc"
#if defined(USE_SHAPE_LIGHT_TYPE_0)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float2 mask:TEXCOORD2; };

float _DissolveAlpha;
float _DissolveControl;
float _DissolveProgress;
float _DissolveRange;
float2 _GlobalMipBias;
float4 Xhlslcc_UnusedXhlslcc_mtx4x4unity_MatrixPreviousMI[4];
float4 Xhlslcc_UnusedXhlslcc_mtx4x4unity_MatrixPreviousM[4];
float4 Xhlslcc_UnusedXunity_DynamicLightmapST;
float4 Xhlslcc_UnusedXunity_LODFade;
float4 Xhlslcc_UnusedXunity_LightmapST;
float4 Xhlslcc_UnusedXunity_MotionVectorsParams;
float4 Xhlslcc_UnusedXunity_ProbesOcclusion;
float4 Xhlslcc_UnusedXunity_RendererBounds_Max;
float4 Xhlslcc_UnusedXunity_RendererBounds_Min;
float4 Xhlslcc_UnusedXunity_RenderingLayer;
float4 Xhlslcc_UnusedXunity_SpecCube0_BoxMax;
float4 Xhlslcc_UnusedXunity_SpecCube0_BoxMin;
float4 Xhlslcc_UnusedXunity_SpecCube0_ProbePosition;
float4 Xhlslcc_UnusedXunity_SpecCube1_BoxMax;
float4 Xhlslcc_UnusedXunity_SpecCube1_BoxMin;
float4 Xhlslcc_UnusedXunity_SpecCube1_ProbePosition;
float4 _Bounds;
float4 _Color;
float4 _DissolveColor;
float4 _DissolveTex_ST;
half _HDREmulationScale;
half _UseSceneLighting;
half2 _ShapeLightBlendFactors0;
half4 Xhlslcc_UnusedXunity_LightData;
half4 Xhlslcc_UnusedXunity_LightIndices[2];
half4 Xhlslcc_UnusedXunity_SHAb;
half4 Xhlslcc_UnusedXunity_SHAg;
half4 Xhlslcc_UnusedXunity_SHAr;
half4 Xhlslcc_UnusedXunity_SHBb;
half4 Xhlslcc_UnusedXunity_SHBg;
half4 Xhlslcc_UnusedXunity_SHBr;
half4 Xhlslcc_UnusedXunity_SHC;
half4 Xhlslcc_UnusedXunity_SpecCube0_HDR;
half4 Xhlslcc_UnusedXunity_SpecCube1_HDR;
half4 Xhlslcc_UnusedXunity_WorldTransformParams;
half4 _MainTex_ST;
half4 _RendererColor;
half4 _ShapeLightInvertedFilter0;
half4 _ShapeLightMaskFilter0;
sampler2D _DissolveTex;
sampler2D _MainTex;
sampler2D _ShapeLightTexture0;
Varying vert(Input input) { Varying output = (Varying)0;
float3 u_xlat0;
float4 u_xlat1;
float4 u_xlat2;
float2 u_xlat6;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xyz;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    u_xlat0.xy = u_xlat0.xy + (-_Bounds.xz);
    u_xlat1 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat1;
    u_xlat1.xyz = u_xlat1.xyw / u_xlat1.www;
    u_xlat2 = input.color * _Color;
    u_xlat2 = u_xlat2 * _RendererColor;
    output.color = u_xlat2;
    output.uv.xy = input.uv.xy * _MainTex_ST.xy + _MainTex_ST.zw;
    u_xlat6.x = u_xlat1.y * _ProjectionParams.x;
    u_xlat1.xz = u_xlat1.xz * float2(0.5,0.5);
    u_xlat1.w = u_xlat6.x * 0.5;
    u_xlat6.xy = u_xlat1.zz + u_xlat1.xw;
    output.world.xy = u_xlat6.xy;
    u_xlat6.xy = (-_Bounds.xz) + _Bounds.yw;
    output.mask.xy = u_xlat0.xy / u_xlat6.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float4 u_xlat0;
half4 u_xlat16_0;
float4 u_xlat1;
half4 u_xlat16_1;
bool u_xlatb1;
float4 u_xlat2;
half4 u_xlat16_2;
bool u_xlatb2;
half3 u_xlat16_3;
half3 u_xlat16_4;
float u_xlat12;
float u_xlat15;
bool u_xlatb16;
float u_xlat17;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat0 = u_xlat16_0 * input.color;
    u_xlat1.w = u_xlat0.w * _DissolveAlpha;
    u_xlat2.xy = input.mask.xy * _DissolveTex_ST.xy + _DissolveTex_ST.zw;
    u_xlat12 = _DissolveProgress + (-_DissolveControl);
    u_xlat17 = (-u_xlat12) + 1.0;
    u_xlat15 = (-u_xlat0.w) * _DissolveAlpha + 1.0;
    u_xlat15 = u_xlat17 * u_xlat15 + u_xlat12;
    u_xlat16_2.x = tex2Dbias(_DissolveTex, float4(u_xlat2.xy, 0, _GlobalMipBias.x)).x;
    u_xlat15 = (-u_xlat15) + u_xlat16_2.x;
    u_xlatb2 = u_xlat15<0.0;
    if(u_xlatb2){clip(-1);}
    u_xlat15 = u_xlat15 * 4.0;
    u_xlat15 = clamp(u_xlat15, 0.0, 1.0);
    u_xlat2.x = float(1.0) / _DissolveRange;
    u_xlat15 = u_xlat15 * u_xlat2.x;
    u_xlat15 = clamp(u_xlat15, 0.0, 1.0);
    u_xlat2.x = u_xlat15 * -2.0 + 3.0;
    u_xlat15 = u_xlat15 * u_xlat15;
    u_xlat15 = u_xlat15 * u_xlat2.x;
    u_xlat2 = u_xlat1.wwww * _DissolveColor;
    u_xlat1.xyz = u_xlat0.xyz;
    u_xlat1 = (-_DissolveColor) * u_xlat1.wwww + u_xlat1;
    u_xlat0 = (float4)(u_xlat15) * u_xlat1 + u_xlat2;
    u_xlat1.x = u_xlat0.w + -0.00999999978;
    u_xlatb1 = u_xlat1.x<0.0;
    if(u_xlatb1){clip(-1);}
    u_xlatb1 = u_xlat0.w==0.0;
    if(u_xlatb1){clip(-1);}
    u_xlat16_1.xyz = tex2Dbias(_ShapeLightTexture0, float4(input.world.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_3.x = dot(_ShapeLightMaskFilter0, _ShapeLightMaskFilter0);
    u_xlatb16 = u_xlat16_3.x!=0.0;
    u_xlat16_2 = (-_ShapeLightInvertedFilter0) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_3.x = dot(u_xlat16_2, _ShapeLightMaskFilter0);
    u_xlat16_3.xyz = u_xlat16_1.xyz * u_xlat16_3.xxx;
    u_xlat16_3.xyz = (bool(u_xlatb16)) ? u_xlat16_3.xyz : u_xlat16_1.xyz;
    u_xlat16_4.xyz = u_xlat16_3.xyz * _ShapeLightBlendFactors0.xxx;
    u_xlat16_3.xyz = u_xlat16_3.xyz * _ShapeLightBlendFactors0.yyy;
    u_xlat16_3.xyz = u_xlat0.xyz * u_xlat16_4.xyz + u_xlat16_3.xyz;
    u_xlat16_1.xyz = (float3)(_HDREmulationScale) * u_xlat16_3.xyz + (-u_xlat0.xyz);
    u_xlat16_1.w = 0.0;
    u_xlat16_0 = (float4)(float4(_UseSceneLighting, _UseSceneLighting, _UseSceneLighting, _UseSceneLighting)) * u_xlat16_1 + u_xlat0;
    result = max(u_xlat16_0, float4(0.0,0.0,0.0,0.0));
    return result;

}
#elif !defined(USE_SHAPE_LIGHT_TYPE_0)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float2 mask:TEXCOORD2; };

float _DissolveAlpha;
float _DissolveControl;
float _DissolveProgress;
float _DissolveRange;
float2 _GlobalMipBias;
float4 Xhlslcc_UnusedXhlslcc_mtx4x4unity_MatrixPreviousMI[4];
float4 Xhlslcc_UnusedXhlslcc_mtx4x4unity_MatrixPreviousM[4];
float4 Xhlslcc_UnusedXunity_DynamicLightmapST;
float4 Xhlslcc_UnusedXunity_LODFade;
float4 Xhlslcc_UnusedXunity_LightmapST;
float4 Xhlslcc_UnusedXunity_MotionVectorsParams;
float4 Xhlslcc_UnusedXunity_ProbesOcclusion;
float4 Xhlslcc_UnusedXunity_RendererBounds_Max;
float4 Xhlslcc_UnusedXunity_RendererBounds_Min;
float4 Xhlslcc_UnusedXunity_RenderingLayer;
float4 Xhlslcc_UnusedXunity_SpecCube0_BoxMax;
float4 Xhlslcc_UnusedXunity_SpecCube0_BoxMin;
float4 Xhlslcc_UnusedXunity_SpecCube0_ProbePosition;
float4 Xhlslcc_UnusedXunity_SpecCube1_BoxMax;
float4 Xhlslcc_UnusedXunity_SpecCube1_BoxMin;
float4 Xhlslcc_UnusedXunity_SpecCube1_ProbePosition;
float4 _Bounds;
float4 _Color;
float4 _DissolveColor;
float4 _DissolveTex_ST;
half4 Xhlslcc_UnusedXunity_LightData;
half4 Xhlslcc_UnusedXunity_LightIndices[2];
half4 Xhlslcc_UnusedXunity_SHAb;
half4 Xhlslcc_UnusedXunity_SHAg;
half4 Xhlslcc_UnusedXunity_SHAr;
half4 Xhlslcc_UnusedXunity_SHBb;
half4 Xhlslcc_UnusedXunity_SHBg;
half4 Xhlslcc_UnusedXunity_SHBr;
half4 Xhlslcc_UnusedXunity_SHC;
half4 Xhlslcc_UnusedXunity_SpecCube0_HDR;
half4 Xhlslcc_UnusedXunity_SpecCube1_HDR;
half4 Xhlslcc_UnusedXunity_WorldTransformParams;
half4 _MainTex_ST;
half4 _RendererColor;
sampler2D _DissolveTex;
sampler2D _MainTex;
Varying vert(Input input) { Varying output = (Varying)0;
float3 u_xlat0;
float4 u_xlat1;
float4 u_xlat2;
float2 u_xlat6;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xyz;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    u_xlat0.xy = u_xlat0.xy + (-_Bounds.xz);
    u_xlat1 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat1;
    u_xlat1.xyz = u_xlat1.xyw / u_xlat1.www;
    u_xlat2 = input.color * _Color;
    u_xlat2 = u_xlat2 * _RendererColor;
    output.color = u_xlat2;
    output.uv.xy = input.uv.xy * _MainTex_ST.xy + _MainTex_ST.zw;
    u_xlat6.x = u_xlat1.y * _ProjectionParams.x;
    u_xlat1.xz = u_xlat1.xz * float2(0.5,0.5);
    u_xlat1.w = u_xlat6.x * 0.5;
    u_xlat6.xy = u_xlat1.zz + u_xlat1.xw;
    output.world.xy = u_xlat6.xy;
    u_xlat6.xy = (-_Bounds.xz) + _Bounds.yw;
    output.mask.xy = u_xlat0.xy / u_xlat6.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float4 u_xlat0;
half4 u_xlat16_0;
float4 u_xlat1;
bool u_xlatb1;
float4 u_xlat2;
half u_xlat16_2;
bool u_xlatb2;
float u_xlat8;
float u_xlat9;
float u_xlat11;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat0 = u_xlat16_0 * input.color;
    u_xlat1.w = u_xlat0.w * _DissolveAlpha;
    u_xlat2.xy = input.mask.xy * _DissolveTex_ST.xy + _DissolveTex_ST.zw;
    u_xlat8 = _DissolveProgress + (-_DissolveControl);
    u_xlat11 = (-u_xlat8) + 1.0;
    u_xlat9 = (-u_xlat0.w) * _DissolveAlpha + 1.0;
    u_xlat9 = u_xlat11 * u_xlat9 + u_xlat8;
    u_xlat16_2 = tex2Dbias(_DissolveTex, float4(u_xlat2.xy, 0, _GlobalMipBias.x)).x;
    u_xlat9 = (-u_xlat9) + u_xlat16_2;
    u_xlatb2 = u_xlat9<0.0;
    if(u_xlatb2){clip(-1);}
    u_xlat9 = u_xlat9 * 4.0;
    u_xlat9 = clamp(u_xlat9, 0.0, 1.0);
    u_xlat2.x = float(1.0) / _DissolveRange;
    u_xlat9 = u_xlat9 * u_xlat2.x;
    u_xlat9 = clamp(u_xlat9, 0.0, 1.0);
    u_xlat2.x = u_xlat9 * -2.0 + 3.0;
    u_xlat9 = u_xlat9 * u_xlat9;
    u_xlat9 = u_xlat9 * u_xlat2.x;
    u_xlat2 = u_xlat1.wwww * _DissolveColor;
    u_xlat1.xyz = u_xlat0.xyz;
    u_xlat1 = (-_DissolveColor) * u_xlat1.wwww + u_xlat1;
    u_xlat0 = (float4)(u_xlat9) * u_xlat1 + u_xlat2;
    u_xlat1.x = u_xlat0.w + -0.00999999978;
    u_xlatb1 = u_xlat1.x<0.0;
    if(u_xlatb1){clip(-1);}
    u_xlatb1 = u_xlat0.w==0.0;
    if(u_xlatb1){clip(-1);}
    result = max(u_xlat0, float4(0.0,0.0,0.0,0.0));
    return result;

}
#endif
ENDCG
}
}
Fallback Off
}
