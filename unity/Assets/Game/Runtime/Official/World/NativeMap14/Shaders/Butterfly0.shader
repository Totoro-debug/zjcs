Shader "Zjcs/Official/World/Map14/Butterfly0" {
Properties {

_MainTex ("Main Texture", 2D) = "black" { }

_MaskTex ("Mask", 2D) = "white" { }

[Toggle(_STRAIGHT_ALPHA_INPUT)] _StraightAlphaInput ("Straight Alpha Texture", Float) = 0.0

[MaterialToggle(_LIGHT_AFFECTS_ADDITIVE)] _LightAffectsAdditive ("Light Affects Additive", Float) = 0.0

[MaterialToggle(_TINT_BLACK_ON)] _TintBlack ("Tint Black", Float) = 0.0

_Color ("    Light Color", Color) = (1,1,1,1)

_Black ("    Dark Color", Color) = (0,0,0,0)

_StencilRef ("Stencil Reference", Float) = 1.0

[Enum(UnityEngine.Rendering.CompareFunction)] _StencilComp ("Stencil Compare", Float) = 8.0

_LightAtten ("Light Atten", Range(0, 1)) = 0.0

[MaterialToggle] _ZWrite ("ZWrite", Float) = 0.0

[Toggle(_FORDING)] _FordingEnable ("Fording", Float) = 0.0

_FordingScale ("Fording Scale", Range(0, 5)) = 1.0

_FordingOffset ("Fording Offset", Float) = 0.0

_ClipAlpha ("Clip Alpha", Range(0, 1)) = 0.009999999776482582

}
SubShader {
LOD 0
Tags { "IGNOREPROJECTOR"="true" "QUEUE"="Transparent" "RenderPipeline"="UniversalPipeline" "RenderType"="Transparent" }
Pass {
Tags { "IGNOREPROJECTOR"="true" "LIGHTMODE"="Universal2D" "QUEUE"="Transparent" "RenderPipeline"="UniversalPipeline" "RenderType"="Transparent" }
Cull Off
ZWrite [_ZWrite]
ZTest LEqual
Blend One OneMinusSrcAlpha, One OneMinusSrcAlpha
BlendOp Add, Add
ColorMask RGBA
Stencil { Ref [_StencilRef] ReadMask 255 WriteMask 255 Comp [_StencilComp] Pass Keep Fail Keep ZFail Keep }
AlphaToMask Off
CGPROGRAM
#pragma target 4.5
#pragma vertex vert
#pragma fragment frag
#pragma multi_compile __ USE_SHAPE_LIGHT_TYPE_0
#pragma multi_compile_local __ _FORDING
#pragma multi_compile __ _LIGHT_AFFECTS_ADDITIVE
#pragma multi_compile __ _STRAIGHT_ALPHA_INPUT
#include "UnityCG.cginc"
#if defined(USE_SHAPE_LIGHT_TYPE_0) && !defined(_FORDING) && !defined(_LIGHT_AFFECTS_ADDITIVE) && !defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
half Xhlslcc_UnusedX_FordingOffset;
half Xhlslcc_UnusedX_FordingScale;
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
half4 _ShapeLightInvertedFilter0;
half4 _ShapeLightMaskFilter0;
sampler2D _MainTex;
sampler2D _MaskTex;
sampler2D _ShapeLightTexture0;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float3 u_xlat0;
half4 u_xlat16_0;
bool u_xlatb0;
half4 u_xlat16_1;
bool u_xlatb1;
half3 u_xlat16_2;
half4 u_xlat16_3;
bool u_xlatb4;
half4 u_xlat16_5;
float u_xlat18;
bool u_xlatb18;
half u_xlat16_20;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlatb1 = u_xlat16_0.w==0.0;
    u_xlat16_2.xyz = u_xlat16_0.xyz / u_xlat16_0.www;
    u_xlat16_2.xyz = (bool(u_xlatb1)) ? u_xlat16_0.xyz : u_xlat16_2.xyz;
    u_xlat16_2.xyz = u_xlat16_2.xyz * input.color.xyz;
    u_xlat16_20 = u_xlat16_0.w * input.color.w;
    u_xlatb0 = input.color.w==0.0;
    if(u_xlatb0){
        result.xyz = (float3)(u_xlat16_20) * u_xlat16_2.xyz;
        result.w = u_xlat16_20;
        return result;
    }
    u_xlat16_1 = tex2Dbias(_MaskTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat16_0.xyz = tex2Dbias(_ShapeLightTexture0, float4(input.world.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_3.x = dot(_ShapeLightMaskFilter0, _ShapeLightMaskFilter0);
    u_xlatb4 = u_xlat16_3.x!=0.0;
    u_xlat16_3 = (-_ShapeLightInvertedFilter0) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_5 = (-u_xlat16_1) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_5 = u_xlat16_5 * _ShapeLightInvertedFilter0;
    u_xlat16_1 = u_xlat16_3 * u_xlat16_1 + u_xlat16_5;
    u_xlat16_3.x = dot(u_xlat16_1, _ShapeLightMaskFilter0);
    u_xlat16_3.xyz = u_xlat16_0.xyz * u_xlat16_3.xxx;
    u_xlat16_3.xyz = (bool(u_xlatb4)) ? u_xlat16_3.xyz : u_xlat16_0.xyz;
    u_xlat16_5.xyz = u_xlat16_3.xyz * _ShapeLightBlendFactors0.xxx;
    u_xlat16_3.xyz = u_xlat16_3.xyz * _ShapeLightBlendFactors0.yyy;
    u_xlat16_3.xyz = u_xlat16_2.xyz * u_xlat16_5.xyz + u_xlat16_3.xyz;
    u_xlat16_3.xyz = (float3)(_HDREmulationScale) * u_xlat16_3.xyz + (-u_xlat16_2.xyz);
    u_xlat16_3.xyz = (float3)(float3(_UseSceneLighting, _UseSceneLighting, _UseSceneLighting)) * u_xlat16_3.xyz + u_xlat16_2.xyz;
    u_xlat16_3.xyz = max(u_xlat16_3.xyz, float3(0.0,0.0,0.0));
    u_xlat16_3.xyz = (float3)(u_xlat16_20) * u_xlat16_3.xyz;
    u_xlat0.xyz = u_xlat16_2.xyz * (float3)(u_xlat16_20) + (-u_xlat16_3.xyz);
    u_xlat0.xyz = (float3)(_LightAtten) * u_xlat0.xyz + u_xlat16_3.xyz;
    u_xlat18 = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlatb18 = u_xlat18<0.0;
    if(u_xlatb18){clip(-1);}
    result.xyz = u_xlat0.xyz;
    result.w = u_xlat16_20;
    return result;

}
#elif defined(USE_SHAPE_LIGHT_TYPE_0) && !defined(_FORDING) && !defined(_LIGHT_AFFECTS_ADDITIVE) && defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
half Xhlslcc_UnusedX_FordingOffset;
half Xhlslcc_UnusedX_FordingScale;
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
half4 _ShapeLightInvertedFilter0;
half4 _ShapeLightMaskFilter0;
sampler2D _MainTex;
sampler2D _MaskTex;
sampler2D _ShapeLightTexture0;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float3 u_xlat0;
half4 u_xlat16_0;
bool u_xlatb0;
half4 u_xlat16_1;
half4 u_xlat16_2;
half4 u_xlat16_3;
bool u_xlatb4;
half4 u_xlat16_5;
float u_xlat18;
bool u_xlatb18;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat16_1 = u_xlat16_0 * input.color;
    u_xlatb0 = input.color.w==0.0;
    if(u_xlatb0){
        result.xyz = u_xlat16_1.www * u_xlat16_1.xyz;
        result.w = u_xlat16_1.w;
        return result;
    }
    u_xlat16_2 = tex2Dbias(_MaskTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat16_0.xyz = tex2Dbias(_ShapeLightTexture0, float4(input.world.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_3.x = dot(_ShapeLightMaskFilter0, _ShapeLightMaskFilter0);
    u_xlatb4 = u_xlat16_3.x!=0.0;
    u_xlat16_3 = (-_ShapeLightInvertedFilter0) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_5 = (-u_xlat16_2) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_5 = u_xlat16_5 * _ShapeLightInvertedFilter0;
    u_xlat16_2 = u_xlat16_3 * u_xlat16_2 + u_xlat16_5;
    u_xlat16_3.x = dot(u_xlat16_2, _ShapeLightMaskFilter0);
    u_xlat16_3.xyz = u_xlat16_0.xyz * u_xlat16_3.xxx;
    u_xlat16_3.xyz = (bool(u_xlatb4)) ? u_xlat16_3.xyz : u_xlat16_0.xyz;
    u_xlat16_5.xyz = u_xlat16_3.xyz * _ShapeLightBlendFactors0.xxx;
    u_xlat16_3.xyz = u_xlat16_3.xyz * _ShapeLightBlendFactors0.yyy;
    u_xlat16_3.xyz = u_xlat16_1.xyz * u_xlat16_5.xyz + u_xlat16_3.xyz;
    u_xlat16_3.xyz = (float3)(_HDREmulationScale) * u_xlat16_3.xyz + (-u_xlat16_1.xyz);
    u_xlat16_3.xyz = (float3)(float3(_UseSceneLighting, _UseSceneLighting, _UseSceneLighting)) * u_xlat16_3.xyz + u_xlat16_1.xyz;
    u_xlat16_3.xyz = max(u_xlat16_3.xyz, float3(0.0,0.0,0.0));
    u_xlat16_3.xyz = u_xlat16_1.www * u_xlat16_3.xyz;
    u_xlat0.xyz = u_xlat16_1.xyz * u_xlat16_1.www + (-u_xlat16_3.xyz);
    u_xlat0.xyz = (float3)(_LightAtten) * u_xlat0.xyz + u_xlat16_3.xyz;
    u_xlat18 = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlatb18 = u_xlat18<0.0;
    if(u_xlatb18){clip(-1);}
    result.xyz = u_xlat0.xyz;
    result.w = u_xlat16_1.w;
    return result;

}
#elif defined(USE_SHAPE_LIGHT_TYPE_0) && defined(_FORDING) && !defined(_LIGHT_AFFECTS_ADDITIVE) && !defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
float4 _FordingParam;
half _FordingLevel;
half _FordingOffset;
half _FordingScale;
half _HDREmulationScale;
half _UseSceneLighting;
half2 _ShapeLightBlendFactors0;
half3 _DeepColor;
half3 _ShallowColor;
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
half4 _EdgeColor;
half4 _ShapeLightInvertedFilter0;
half4 _ShapeLightMaskFilter0;
sampler2D _FordingTex;
sampler2D _MainTex;
sampler2D _MaskTex;
sampler2D _ShapeLightTexture0;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float3 u_xlat0;
half4 u_xlat16_0;
bool2 u_xlatb0;
float2 u_xlat1;
half4 u_xlat16_1;
bool u_xlatb1;
half3 u_xlat16_2;
half4 u_xlat16_3;
half4 u_xlat16_4;
half3 u_xlat16_5;
float2 u_xlat6;
half u_xlat16_6;
float u_xlat12;
float u_xlat18;
bool u_xlatb18;
half u_xlat16_20;
half u_xlat16_21;
bool u_xlatb23;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlatb1 = u_xlat16_0.w==0.0;
    u_xlat16_2.xyz = u_xlat16_0.xyz / u_xlat16_0.www;
    u_xlat16_2.xyz = (bool(u_xlatb1)) ? u_xlat16_0.xyz : u_xlat16_2.xyz;
    u_xlat16_3.xyz = u_xlat16_2.xyz * input.color.xyz;
    u_xlat16_20 = u_xlat16_0.w * input.color.w;
    u_xlatb0.x = input.color.w==0.0;
    if(u_xlatb0.x){
        result.xyz = (float3)(u_xlat16_20) * u_xlat16_3.xyz;
        result.w = u_xlat16_20;
        return result;
    }
    u_xlat0.x = input.uv3.w * _FordingScale + _FordingOffset;
    u_xlat1.x = 0.0;
    u_xlat1.y = _Time.y * _FordingParam.y;
    u_xlat6.xy = input.uv3.xy * _FordingParam.xx + u_xlat1.xy;
    u_xlat16_6 = tex2Dbias(_FordingTex, float4(u_xlat6.xy, 0, _GlobalMipBias.x)).x;
    u_xlat16_21 = u_xlat16_6 * 2.0 + -1.0;
    u_xlat6.x = u_xlat16_21 * _FordingParam.z + _FordingLevel;
    u_xlat12 = (-u_xlat0.x) + u_xlat6.x;
    u_xlat12 = u_xlat12 / u_xlat6.x;
    u_xlat12 = clamp(u_xlat12, 0.0, 1.0);
    u_xlat16_4.xyz = _DeepColor.xyz + (-_ShallowColor.xyz);
    u_xlat16_4.xyz = (float3)(u_xlat12) * u_xlat16_4.xyz + _ShallowColor.xyz;
    u_xlat16_2.xyz = (-u_xlat16_2.xyz) * input.color.xyz + u_xlat16_4.xyz;
    u_xlat16_2.xyz = (float3)(u_xlat12) * u_xlat16_2.xyz + u_xlat16_3.xyz;
    u_xlatb0.x = u_xlat6.x>=u_xlat0.x;
    u_xlatb0.y = _FordingParam.w>=u_xlat12;
    u_xlat0.x = u_xlatb0.x ? float(1.0) : 0.0;
    u_xlat0.y = u_xlatb0.y ? float(1.0) : 0.0;
;
    u_xlat0.x = u_xlat0.y * u_xlat0.x;
    u_xlat6.x = float(1.0) / _FordingParam.w;
    u_xlat6.x = u_xlat6.x * u_xlat12;
    u_xlat6.x = clamp(u_xlat6.x, 0.0, 1.0);
    u_xlat12 = u_xlat6.x * -2.0 + 3.0;
    u_xlat6.x = u_xlat6.x * u_xlat6.x;
    u_xlat6.x = u_xlat6.x * u_xlat12;
    u_xlat0.x = u_xlat6.x * u_xlat0.x;
    u_xlat0.xyz = u_xlat0.xxx * _EdgeColor.xyz + u_xlat16_2.xyz;
    u_xlat16_1 = tex2Dbias(_MaskTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat16_5.xyz = tex2Dbias(_ShapeLightTexture0, float4(input.world.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_2.x = dot(_ShapeLightMaskFilter0, _ShapeLightMaskFilter0);
    u_xlatb23 = u_xlat16_2.x!=0.0;
    u_xlat16_3 = (-_ShapeLightInvertedFilter0) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_4 = (-u_xlat16_1) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_4 = u_xlat16_4 * _ShapeLightInvertedFilter0;
    u_xlat16_1 = u_xlat16_3 * u_xlat16_1 + u_xlat16_4;
    u_xlat16_2.x = dot(u_xlat16_1, _ShapeLightMaskFilter0);
    u_xlat16_2.xyz = u_xlat16_2.xxx * u_xlat16_5.xyz;
    u_xlat16_2.xyz = (bool(u_xlatb23)) ? u_xlat16_2.xyz : u_xlat16_5.xyz;
    u_xlat16_3.xyz = u_xlat16_2.xyz * _ShapeLightBlendFactors0.xxx;
    u_xlat16_2.xyz = u_xlat16_2.xyz * _ShapeLightBlendFactors0.yyy;
    u_xlat16_2.xyz = u_xlat0.xyz * u_xlat16_3.xyz + u_xlat16_2.xyz;
    u_xlat16_2.xyz = (float3)(_HDREmulationScale) * u_xlat16_2.xyz + (-u_xlat0.xyz);
    u_xlat16_2.xyz = (float3)(float3(_UseSceneLighting, _UseSceneLighting, _UseSceneLighting)) * u_xlat16_2.xyz + u_xlat0.xyz;
    u_xlat16_2.xyz = max(u_xlat16_2.xyz, float3(0.0,0.0,0.0));
    u_xlat16_2.xyz = (float3)(u_xlat16_20) * u_xlat16_2.xyz;
    u_xlat0.xyz = u_xlat0.xyz * (float3)(u_xlat16_20) + (-u_xlat16_2.xyz);
    u_xlat0.xyz = (float3)(_LightAtten) * u_xlat0.xyz + u_xlat16_2.xyz;
    u_xlat18 = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlatb18 = u_xlat18<0.0;
    if(u_xlatb18){clip(-1);}
    result.xyz = u_xlat0.xyz;
    result.w = u_xlat16_20;
    return result;

}
#elif defined(USE_SHAPE_LIGHT_TYPE_0) && defined(_FORDING) && !defined(_LIGHT_AFFECTS_ADDITIVE) && defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
float4 _FordingParam;
half _FordingLevel;
half _FordingOffset;
half _FordingScale;
half _HDREmulationScale;
half _UseSceneLighting;
half2 _ShapeLightBlendFactors0;
half3 _DeepColor;
half3 _ShallowColor;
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
half4 _EdgeColor;
half4 _ShapeLightInvertedFilter0;
half4 _ShapeLightMaskFilter0;
sampler2D _FordingTex;
sampler2D _MainTex;
sampler2D _MaskTex;
sampler2D _ShapeLightTexture0;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float3 u_xlat0;
half4 u_xlat16_0;
bool2 u_xlatb0;
half4 u_xlat16_1;
float u_xlat2;
half4 u_xlat16_2;
bool u_xlatb2;
float2 u_xlat3;
half3 u_xlat16_3;
half4 u_xlat16_4;
half4 u_xlat16_5;
float u_xlat6;
float2 u_xlat8;
half u_xlat16_8;
float u_xlat12;
float u_xlat14;
float u_xlat18;
bool u_xlatb18;
bool u_xlatb21;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat16_1 = u_xlat16_0 * input.color;
    u_xlatb2 = input.color.w==0.0;
    if(u_xlatb2){
        result.xyz = u_xlat16_1.www * u_xlat16_1.xyz;
        result.w = u_xlat16_1.w;
        return result;
    }
    u_xlat2 = input.uv3.w * _FordingScale + _FordingOffset;
    u_xlat3.x = 0.0;
    u_xlat3.y = _Time.y * _FordingParam.y;
    u_xlat8.xy = input.uv3.xy * _FordingParam.xx + u_xlat3.xy;
    u_xlat16_8 = tex2Dbias(_FordingTex, float4(u_xlat8.xy, 0, _GlobalMipBias.x)).x;
    u_xlat16_4.x = u_xlat16_8 * 2.0 + -1.0;
    u_xlat8.x = u_xlat16_4.x * _FordingParam.z + _FordingLevel;
    u_xlat14 = (-u_xlat2) + u_xlat8.x;
    u_xlat14 = u_xlat14 / u_xlat8.x;
    u_xlat14 = clamp(u_xlat14, 0.0, 1.0);
    u_xlat16_4.xyz = _DeepColor.xyz + (-_ShallowColor.xyz);
    u_xlat16_4.xyz = (float3)(u_xlat14) * u_xlat16_4.xyz + _ShallowColor.xyz;
    u_xlat16_4.xyz = (-u_xlat16_0.xyz) * input.color.xyz + u_xlat16_4.xyz;
    u_xlat16_1.xyz = (float3)(u_xlat14) * u_xlat16_4.xyz + u_xlat16_1.xyz;
    u_xlatb0.x = u_xlat8.x>=u_xlat2;
    u_xlatb0.y = _FordingParam.w>=u_xlat14;
    u_xlat0.x = u_xlatb0.x ? float(1.0) : 0.0;
    u_xlat0.y = u_xlatb0.y ? float(1.0) : 0.0;
;
    u_xlat0.x = u_xlat0.y * u_xlat0.x;
    u_xlat6 = float(1.0) / _FordingParam.w;
    u_xlat6 = u_xlat6 * u_xlat14;
    u_xlat6 = clamp(u_xlat6, 0.0, 1.0);
    u_xlat12 = u_xlat6 * -2.0 + 3.0;
    u_xlat6 = u_xlat6 * u_xlat6;
    u_xlat6 = u_xlat6 * u_xlat12;
    u_xlat0.x = u_xlat6 * u_xlat0.x;
    u_xlat0.xyz = u_xlat0.xxx * _EdgeColor.xyz + u_xlat16_1.xyz;
    u_xlat16_2 = tex2Dbias(_MaskTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat16_3.xyz = tex2Dbias(_ShapeLightTexture0, float4(input.world.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_1.x = dot(_ShapeLightMaskFilter0, _ShapeLightMaskFilter0);
    u_xlatb21 = u_xlat16_1.x!=0.0;
    u_xlat16_4 = (-_ShapeLightInvertedFilter0) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_5 = (-u_xlat16_2) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_5 = u_xlat16_5 * _ShapeLightInvertedFilter0;
    u_xlat16_2 = u_xlat16_4 * u_xlat16_2 + u_xlat16_5;
    u_xlat16_1.x = dot(u_xlat16_2, _ShapeLightMaskFilter0);
    u_xlat16_1.xyz = u_xlat16_1.xxx * u_xlat16_3.xyz;
    u_xlat16_1.xyz = (bool(u_xlatb21)) ? u_xlat16_1.xyz : u_xlat16_3.xyz;
    u_xlat16_4.xyz = u_xlat16_1.xyz * _ShapeLightBlendFactors0.xxx;
    u_xlat16_1.xyz = u_xlat16_1.xyz * _ShapeLightBlendFactors0.yyy;
    u_xlat16_1.xyz = u_xlat0.xyz * u_xlat16_4.xyz + u_xlat16_1.xyz;
    u_xlat16_1.xyz = (float3)(_HDREmulationScale) * u_xlat16_1.xyz + (-u_xlat0.xyz);
    u_xlat16_1.xyz = (float3)(float3(_UseSceneLighting, _UseSceneLighting, _UseSceneLighting)) * u_xlat16_1.xyz + u_xlat0.xyz;
    u_xlat16_1.xyz = max(u_xlat16_1.xyz, float3(0.0,0.0,0.0));
    u_xlat16_1.xyz = u_xlat16_1.www * u_xlat16_1.xyz;
    u_xlat0.xyz = u_xlat0.xyz * u_xlat16_1.www + (-u_xlat16_1.xyz);
    u_xlat0.xyz = (float3)(_LightAtten) * u_xlat0.xyz + u_xlat16_1.xyz;
    u_xlat18 = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlatb18 = u_xlat18<0.0;
    if(u_xlatb18){clip(-1);}
    result.xyz = u_xlat0.xyz;
    result.w = u_xlat16_1.w;
    return result;

}
#elif defined(USE_SHAPE_LIGHT_TYPE_0) && !defined(_FORDING) && defined(_LIGHT_AFFECTS_ADDITIVE) && !defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
half Xhlslcc_UnusedX_FordingOffset;
half Xhlslcc_UnusedX_FordingScale;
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
half4 _ShapeLightInvertedFilter0;
half4 _ShapeLightMaskFilter0;
sampler2D _MainTex;
sampler2D _MaskTex;
sampler2D _ShapeLightTexture0;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float3 u_xlat0;
half4 u_xlat16_0;
float u_xlat1;
half4 u_xlat16_1;
bool u_xlatb1;
half4 u_xlat16_2;
bool u_xlatb2;
half4 u_xlat16_3;
half3 u_xlat16_4;
half3 u_xlat16_5;
bool u_xlatb20;
half u_xlat16_21;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat1 = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlatb1 = u_xlat1<0.0;
    if(u_xlatb1){clip(-1);}
    u_xlat16_1 = (-_ShapeLightInvertedFilter0) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_2 = tex2Dbias(_MaskTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat16_3 = (-u_xlat16_2) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_3 = u_xlat16_3 * _ShapeLightInvertedFilter0;
    u_xlat16_1 = u_xlat16_1 * u_xlat16_2 + u_xlat16_3;
    u_xlat16_3.x = dot(u_xlat16_1, _ShapeLightMaskFilter0);
    u_xlat16_2.xyz = tex2Dbias(_ShapeLightTexture0, float4(input.world.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_3.xyz = u_xlat16_3.xxx * u_xlat16_2.xyz;
    u_xlat16_21 = dot(_ShapeLightMaskFilter0, _ShapeLightMaskFilter0);
    u_xlatb20 = u_xlat16_21!=0.0;
    u_xlat16_3.xyz = (bool(u_xlatb20)) ? u_xlat16_3.xyz : u_xlat16_2.xyz;
    u_xlat16_4.xyz = u_xlat16_3.xyz * _ShapeLightBlendFactors0.xxx;
    u_xlat16_3.xyz = u_xlat16_3.xyz * _ShapeLightBlendFactors0.yyy;
    u_xlatb2 = u_xlat16_0.w==0.0;
    u_xlat16_5.xyz = u_xlat16_0.xyz / u_xlat16_0.www;
    u_xlat16_5.xyz = (bool(u_xlatb2)) ? u_xlat16_0.xyz : u_xlat16_5.xyz;
    u_xlat16_21 = u_xlat16_0.w * input.color.w;
    u_xlat16_5.xyz = u_xlat16_5.xyz * input.color.xyz;
    u_xlat16_3.xyz = u_xlat16_5.xyz * u_xlat16_4.xyz + u_xlat16_3.xyz;
    u_xlat16_3.xyz = (float3)(_HDREmulationScale) * u_xlat16_3.xyz + (-u_xlat16_5.xyz);
    u_xlat16_3.xyz = (float3)(float3(_UseSceneLighting, _UseSceneLighting, _UseSceneLighting)) * u_xlat16_3.xyz + u_xlat16_5.xyz;
    u_xlat16_3.xyz = max(u_xlat16_3.xyz, float3(0.0,0.0,0.0));
    u_xlat16_3.xyz = (float3)(u_xlat16_21) * u_xlat16_3.xyz;
    u_xlat0.xyz = u_xlat16_5.xyz * (float3)(u_xlat16_21) + (-u_xlat16_3.xyz);
    u_xlat0.xyz = (float3)(_LightAtten) * u_xlat0.xyz + u_xlat16_3.xyz;
    result.xyz = u_xlat0.xyz;
    result.w = u_xlat16_21;
    return result;

}
#elif defined(USE_SHAPE_LIGHT_TYPE_0) && !defined(_FORDING) && defined(_LIGHT_AFFECTS_ADDITIVE) && defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
half Xhlslcc_UnusedX_FordingOffset;
half Xhlslcc_UnusedX_FordingScale;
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
half4 _ShapeLightInvertedFilter0;
half4 _ShapeLightMaskFilter0;
sampler2D _MainTex;
sampler2D _MaskTex;
sampler2D _ShapeLightTexture0;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
half4 u_xlat16_0;
float u_xlat1;
half4 u_xlat16_1;
bool u_xlatb1;
float3 u_xlat2;
half4 u_xlat16_2;
half4 u_xlat16_3;
half3 u_xlat16_4;
bool u_xlatb17;
half u_xlat16_18;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat1 = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlat16_0 = u_xlat16_0 * input.color;
    u_xlatb1 = u_xlat1<0.0;
    if(u_xlatb1){clip(-1);}
    u_xlat16_1 = (-_ShapeLightInvertedFilter0) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_2 = tex2Dbias(_MaskTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat16_3 = (-u_xlat16_2) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_3 = u_xlat16_3 * _ShapeLightInvertedFilter0;
    u_xlat16_1 = u_xlat16_1 * u_xlat16_2 + u_xlat16_3;
    u_xlat16_3.x = dot(u_xlat16_1, _ShapeLightMaskFilter0);
    u_xlat16_2.xyz = tex2Dbias(_ShapeLightTexture0, float4(input.world.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_3.xyz = u_xlat16_3.xxx * u_xlat16_2.xyz;
    u_xlat16_18 = dot(_ShapeLightMaskFilter0, _ShapeLightMaskFilter0);
    u_xlatb17 = u_xlat16_18!=0.0;
    u_xlat16_3.xyz = (bool(u_xlatb17)) ? u_xlat16_3.xyz : u_xlat16_2.xyz;
    u_xlat16_4.xyz = u_xlat16_3.xyz * _ShapeLightBlendFactors0.xxx;
    u_xlat16_3.xyz = u_xlat16_3.xyz * _ShapeLightBlendFactors0.yyy;
    u_xlat16_3.xyz = u_xlat16_0.xyz * u_xlat16_4.xyz + u_xlat16_3.xyz;
    u_xlat16_3.xyz = (float3)(_HDREmulationScale) * u_xlat16_3.xyz + (-u_xlat16_0.xyz);
    u_xlat16_3.xyz = (float3)(float3(_UseSceneLighting, _UseSceneLighting, _UseSceneLighting)) * u_xlat16_3.xyz + u_xlat16_0.xyz;
    u_xlat16_3.xyz = max(u_xlat16_3.xyz, float3(0.0,0.0,0.0));
    u_xlat16_3.xyz = u_xlat16_0.www * u_xlat16_3.xyz;
    u_xlat2.xyz = u_xlat16_0.xyz * u_xlat16_0.www + (-u_xlat16_3.xyz);
    u_xlat2.xyz = (float3)(_LightAtten) * u_xlat2.xyz + u_xlat16_3.xyz;
    result.xyz = u_xlat2.xyz;
    result.w = u_xlat16_0.w;
    return result;

}
#elif defined(USE_SHAPE_LIGHT_TYPE_0) && defined(_FORDING) && defined(_LIGHT_AFFECTS_ADDITIVE) && !defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
float4 _FordingParam;
half _FordingLevel;
half _FordingOffset;
half _FordingScale;
half _HDREmulationScale;
half _UseSceneLighting;
half2 _ShapeLightBlendFactors0;
half3 _DeepColor;
half3 _ShallowColor;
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
half4 _EdgeColor;
half4 _ShapeLightInvertedFilter0;
half4 _ShapeLightMaskFilter0;
sampler2D _FordingTex;
sampler2D _MainTex;
sampler2D _MaskTex;
sampler2D _ShapeLightTexture0;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float3 u_xlat0;
half4 u_xlat16_0;
float2 u_xlat1;
half4 u_xlat16_1;
bool u_xlatb1;
half3 u_xlat16_2;
half4 u_xlat16_3;
half4 u_xlat16_4;
half3 u_xlat16_5;
float u_xlat7;
float u_xlat13;
bool u_xlatb13;
bool u_xlatb18;
float u_xlat19;
half u_xlat16_20;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat1.x = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlatb1 = u_xlat1.x<0.0;
    if(u_xlatb1){clip(-1);}
    u_xlat1.x = 0.0;
    u_xlat1.y = _Time.y * _FordingParam.y;
    u_xlat1.xy = input.uv3.xy * _FordingParam.xx + u_xlat1.xy;
    u_xlat16_1.x = tex2Dbias(_FordingTex, float4(u_xlat1.xy, 0, _GlobalMipBias.x)).x;
    u_xlat16_2.x = u_xlat16_1.x * 2.0 + -1.0;
    u_xlat1.x = u_xlat16_2.x * _FordingParam.z + _FordingLevel;
    u_xlat7 = input.uv3.w * _FordingScale + _FordingOffset;
    u_xlatb13 = u_xlat1.x>=u_xlat7;
    u_xlat7 = (-u_xlat7) + u_xlat1.x;
    u_xlat1.x = u_xlat7 / u_xlat1.x;
    u_xlat1.x = clamp(u_xlat1.x, 0.0, 1.0);
    u_xlat7 = u_xlatb13 ? 1.0 : float(0.0);
    u_xlatb13 = _FordingParam.w>=u_xlat1.x;
    u_xlat13 = u_xlatb13 ? 1.0 : float(0.0);
    u_xlat7 = u_xlat13 * u_xlat7;
    u_xlat13 = float(1.0) / _FordingParam.w;
    u_xlat13 = u_xlat13 * u_xlat1.x;
    u_xlat13 = clamp(u_xlat13, 0.0, 1.0);
    u_xlat19 = u_xlat13 * -2.0 + 3.0;
    u_xlat13 = u_xlat13 * u_xlat13;
    u_xlat13 = u_xlat13 * u_xlat19;
    u_xlat7 = u_xlat13 * u_xlat7;
    u_xlatb13 = u_xlat16_0.w==0.0;
    u_xlat16_2.xyz = u_xlat16_0.xyz / u_xlat16_0.www;
    u_xlat16_2.xyz = (bool(u_xlatb13)) ? u_xlat16_0.xyz : u_xlat16_2.xyz;
    u_xlat16_20 = u_xlat16_0.w * input.color.w;
    u_xlat16_3.xyz = u_xlat16_2.xyz * input.color.xyz;
    u_xlat16_4.xyz = _DeepColor.xyz + (-_ShallowColor.xyz);
    u_xlat16_4.xyz = u_xlat1.xxx * u_xlat16_4.xyz + _ShallowColor.xyz;
    u_xlat16_2.xyz = (-u_xlat16_2.xyz) * input.color.xyz + u_xlat16_4.xyz;
    u_xlat16_2.xyz = u_xlat1.xxx * u_xlat16_2.xyz + u_xlat16_3.xyz;
    u_xlat0.xyz = (float3)(u_xlat7) * _EdgeColor.xyz + u_xlat16_2.xyz;
    u_xlat16_1 = (-_ShapeLightInvertedFilter0) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_3 = tex2Dbias(_MaskTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat16_4 = (-u_xlat16_3) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_4 = u_xlat16_4 * _ShapeLightInvertedFilter0;
    u_xlat16_1 = u_xlat16_1 * u_xlat16_3 + u_xlat16_4;
    u_xlat16_2.x = dot(u_xlat16_1, _ShapeLightMaskFilter0);
    u_xlat16_5.xyz = tex2Dbias(_ShapeLightTexture0, float4(input.world.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_2.xyz = u_xlat16_2.xxx * u_xlat16_5.xyz;
    u_xlat16_4.x = dot(_ShapeLightMaskFilter0, _ShapeLightMaskFilter0);
    u_xlatb18 = u_xlat16_4.x!=0.0;
    u_xlat16_2.xyz = (bool(u_xlatb18)) ? u_xlat16_2.xyz : u_xlat16_5.xyz;
    u_xlat16_4.xyz = u_xlat16_2.xyz * _ShapeLightBlendFactors0.xxx;
    u_xlat16_2.xyz = u_xlat16_2.xyz * _ShapeLightBlendFactors0.yyy;
    u_xlat16_2.xyz = u_xlat0.xyz * u_xlat16_4.xyz + u_xlat16_2.xyz;
    u_xlat16_2.xyz = (float3)(_HDREmulationScale) * u_xlat16_2.xyz + (-u_xlat0.xyz);
    u_xlat16_2.xyz = (float3)(float3(_UseSceneLighting, _UseSceneLighting, _UseSceneLighting)) * u_xlat16_2.xyz + u_xlat0.xyz;
    u_xlat16_2.xyz = max(u_xlat16_2.xyz, float3(0.0,0.0,0.0));
    u_xlat16_2.xyz = (float3)(u_xlat16_20) * u_xlat16_2.xyz;
    u_xlat0.xyz = u_xlat0.xyz * (float3)(u_xlat16_20) + (-u_xlat16_2.xyz);
    u_xlat0.xyz = (float3)(_LightAtten) * u_xlat0.xyz + u_xlat16_2.xyz;
    result.xyz = u_xlat0.xyz;
    result.w = u_xlat16_20;
    return result;

}
#elif defined(USE_SHAPE_LIGHT_TYPE_0) && defined(_FORDING) && defined(_LIGHT_AFFECTS_ADDITIVE) && defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
float4 _FordingParam;
half _FordingLevel;
half _FordingOffset;
half _FordingScale;
half _HDREmulationScale;
half _UseSceneLighting;
half2 _ShapeLightBlendFactors0;
half3 _DeepColor;
half3 _ShallowColor;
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
half4 _EdgeColor;
half4 _ShapeLightInvertedFilter0;
half4 _ShapeLightMaskFilter0;
sampler2D _FordingTex;
sampler2D _MainTex;
sampler2D _MaskTex;
sampler2D _ShapeLightTexture0;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
half4 u_xlat16_0;
float u_xlat1;
half4 u_xlat16_1;
bool u_xlatb1;
float3 u_xlat2;
half4 u_xlat16_2;
half4 u_xlat16_3;
half3 u_xlat16_4;
half3 u_xlat16_5;
float u_xlat8;
float u_xlat14;
bool u_xlatb14;
float u_xlat20;
bool u_xlatb20;
half u_xlat16_21;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat1 = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlatb1 = u_xlat1<0.0;
    if(u_xlatb1){clip(-1);}
    u_xlat16_1 = (-_ShapeLightInvertedFilter0) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_2 = tex2Dbias(_MaskTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat16_3 = (-u_xlat16_2) + float4(1.0,1.0,1.0,1.0);
    u_xlat16_3 = u_xlat16_3 * _ShapeLightInvertedFilter0;
    u_xlat16_1 = u_xlat16_1 * u_xlat16_2 + u_xlat16_3;
    u_xlat16_3.x = dot(u_xlat16_1, _ShapeLightMaskFilter0);
    u_xlat16_2.xyz = tex2Dbias(_ShapeLightTexture0, float4(input.world.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_3.xyz = u_xlat16_3.xxx * u_xlat16_2.xyz;
    u_xlat16_21 = dot(_ShapeLightMaskFilter0, _ShapeLightMaskFilter0);
    u_xlatb20 = u_xlat16_21!=0.0;
    u_xlat16_3.xyz = (bool(u_xlatb20)) ? u_xlat16_3.xyz : u_xlat16_2.xyz;
    u_xlat16_4.xyz = u_xlat16_3.xyz * _ShapeLightBlendFactors0.xxx;
    u_xlat16_3.xyz = u_xlat16_3.xyz * _ShapeLightBlendFactors0.yyy;
    u_xlat2.x = 0.0;
    u_xlat2.y = _Time.y * _FordingParam.y;
    u_xlat2.xy = input.uv3.xy * _FordingParam.xx + u_xlat2.xy;
    u_xlat16_2.x = tex2Dbias(_FordingTex, float4(u_xlat2.xy, 0, _GlobalMipBias.x)).x;
    u_xlat16_21 = u_xlat16_2.x * 2.0 + -1.0;
    u_xlat2.x = u_xlat16_21 * _FordingParam.z + _FordingLevel;
    u_xlat8 = input.uv3.w * _FordingScale + _FordingOffset;
    u_xlatb14 = u_xlat2.x>=u_xlat8;
    u_xlat8 = (-u_xlat8) + u_xlat2.x;
    u_xlat2.x = u_xlat8 / u_xlat2.x;
    u_xlat2.x = clamp(u_xlat2.x, 0.0, 1.0);
    u_xlat8 = u_xlatb14 ? 1.0 : float(0.0);
    u_xlatb14 = _FordingParam.w>=u_xlat2.x;
    u_xlat14 = u_xlatb14 ? 1.0 : float(0.0);
    u_xlat8 = u_xlat14 * u_xlat8;
    u_xlat14 = float(1.0) / _FordingParam.w;
    u_xlat14 = u_xlat14 * u_xlat2.x;
    u_xlat14 = clamp(u_xlat14, 0.0, 1.0);
    u_xlat20 = u_xlat14 * -2.0 + 3.0;
    u_xlat14 = u_xlat14 * u_xlat14;
    u_xlat14 = u_xlat14 * u_xlat20;
    u_xlat8 = u_xlat14 * u_xlat8;
    u_xlat16_5.xyz = _DeepColor.xyz + (-_ShallowColor.xyz);
    u_xlat16_5.xyz = u_xlat2.xxx * u_xlat16_5.xyz + _ShallowColor.xyz;
    u_xlat16_5.xyz = (-u_xlat16_0.xyz) * input.color.xyz + u_xlat16_5.xyz;
    u_xlat16_0 = u_xlat16_0 * input.color;
    u_xlat16_5.xyz = u_xlat2.xxx * u_xlat16_5.xyz + u_xlat16_0.xyz;
    u_xlat2.xyz = (float3)(u_xlat8) * _EdgeColor.xyz + u_xlat16_5.xyz;
    u_xlat16_3.xyz = u_xlat2.xyz * u_xlat16_4.xyz + u_xlat16_3.xyz;
    u_xlat16_3.xyz = (float3)(_HDREmulationScale) * u_xlat16_3.xyz + (-u_xlat2.xyz);
    u_xlat16_3.xyz = (float3)(float3(_UseSceneLighting, _UseSceneLighting, _UseSceneLighting)) * u_xlat16_3.xyz + u_xlat2.xyz;
    u_xlat16_3.xyz = max(u_xlat16_3.xyz, float3(0.0,0.0,0.0));
    u_xlat16_3.xyz = u_xlat16_0.www * u_xlat16_3.xyz;
    u_xlat2.xyz = u_xlat2.xyz * u_xlat16_0.www + (-u_xlat16_3.xyz);
    u_xlat2.xyz = (float3)(_LightAtten) * u_xlat2.xyz + u_xlat16_3.xyz;
    result.xyz = u_xlat2.xyz;
    result.w = u_xlat16_0.w;
    return result;

}
#elif !defined(USE_SHAPE_LIGHT_TYPE_0) && !defined(_FORDING) && !defined(_LIGHT_AFFECTS_ADDITIVE) && !defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
half Xhlslcc_UnusedX_FordingOffset;
half Xhlslcc_UnusedX_FordingScale;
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
sampler2D _MainTex;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float3 u_xlat0;
half4 u_xlat16_0;
bool u_xlatb0;
bool u_xlatb1;
half3 u_xlat16_2;
half3 u_xlat16_3;
float u_xlat12;
bool u_xlatb12;
half u_xlat16_14;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlatb1 = u_xlat16_0.w==0.0;
    u_xlat16_2.xyz = u_xlat16_0.xyz / u_xlat16_0.www;
    u_xlat16_2.xyz = (bool(u_xlatb1)) ? u_xlat16_0.xyz : u_xlat16_2.xyz;
    u_xlat16_2.xyz = u_xlat16_2.xyz * input.color.xyz;
    u_xlat16_14 = u_xlat16_0.w * input.color.w;
    u_xlatb0 = input.color.w==0.0;
    if(u_xlatb0){
        result.xyz = (float3)(u_xlat16_14) * u_xlat16_2.xyz;
        result.w = u_xlat16_14;
        return result;
    }
    u_xlat16_3.xyz = max(u_xlat16_2.xyz, float3(0.0,0.0,0.0));
    u_xlat16_3.xyz = (float3)(u_xlat16_14) * u_xlat16_3.xyz;
    u_xlat0.xyz = u_xlat16_2.xyz * (float3)(u_xlat16_14) + (-u_xlat16_3.xyz);
    u_xlat0.xyz = (float3)(_LightAtten) * u_xlat0.xyz + u_xlat16_3.xyz;
    u_xlat12 = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlatb12 = u_xlat12<0.0;
    if(u_xlatb12){clip(-1);}
    result.xyz = u_xlat0.xyz;
    result.w = u_xlat16_14;
    return result;

}
#elif !defined(USE_SHAPE_LIGHT_TYPE_0) && !defined(_FORDING) && !defined(_LIGHT_AFFECTS_ADDITIVE) && defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
half Xhlslcc_UnusedX_FordingOffset;
half Xhlslcc_UnusedX_FordingScale;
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
sampler2D _MainTex;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float3 u_xlat0;
half4 u_xlat16_0;
bool u_xlatb0;
half4 u_xlat16_1;
half3 u_xlat16_2;
float u_xlat9;
bool u_xlatb9;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat16_1 = u_xlat16_0 * input.color;
    u_xlatb0 = input.color.w==0.0;
    if(u_xlatb0){
        result.xyz = u_xlat16_1.www * u_xlat16_1.xyz;
        result.w = u_xlat16_1.w;
        return result;
    }
    u_xlat16_2.xyz = max(u_xlat16_1.xyz, float3(0.0,0.0,0.0));
    u_xlat16_2.xyz = u_xlat16_1.www * u_xlat16_2.xyz;
    u_xlat0.xyz = u_xlat16_1.xyz * u_xlat16_1.www + (-u_xlat16_2.xyz);
    u_xlat0.xyz = (float3)(_LightAtten) * u_xlat0.xyz + u_xlat16_2.xyz;
    u_xlat9 = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlatb9 = u_xlat9<0.0;
    if(u_xlatb9){clip(-1);}
    result.xyz = u_xlat0.xyz;
    result.w = u_xlat16_1.w;
    return result;

}
#elif !defined(USE_SHAPE_LIGHT_TYPE_0) && defined(_FORDING) && !defined(_LIGHT_AFFECTS_ADDITIVE) && !defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
float4 _FordingParam;
half _FordingLevel;
half _FordingOffset;
half _FordingScale;
half3 _DeepColor;
half3 _ShallowColor;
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
half4 _EdgeColor;
sampler2D _FordingTex;
sampler2D _MainTex;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float3 u_xlat0;
half4 u_xlat16_0;
bool2 u_xlatb0;
float2 u_xlat1;
bool u_xlatb1;
half3 u_xlat16_2;
half3 u_xlat16_3;
half3 u_xlat16_4;
float2 u_xlat5;
half u_xlat16_5;
float u_xlat10;
float u_xlat15;
bool u_xlatb15;
half u_xlat16_17;
half u_xlat16_18;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlatb1 = u_xlat16_0.w==0.0;
    u_xlat16_2.xyz = u_xlat16_0.xyz / u_xlat16_0.www;
    u_xlat16_2.xyz = (bool(u_xlatb1)) ? u_xlat16_0.xyz : u_xlat16_2.xyz;
    u_xlat16_3.xyz = u_xlat16_2.xyz * input.color.xyz;
    u_xlat16_17 = u_xlat16_0.w * input.color.w;
    u_xlatb0.x = input.color.w==0.0;
    if(u_xlatb0.x){
        result.xyz = (float3)(u_xlat16_17) * u_xlat16_3.xyz;
        result.w = u_xlat16_17;
        return result;
    }
    u_xlat0.x = input.uv3.w * _FordingScale + _FordingOffset;
    u_xlat1.x = 0.0;
    u_xlat1.y = _Time.y * _FordingParam.y;
    u_xlat5.xy = input.uv3.xy * _FordingParam.xx + u_xlat1.xy;
    u_xlat16_5 = tex2Dbias(_FordingTex, float4(u_xlat5.xy, 0, _GlobalMipBias.x)).x;
    u_xlat16_18 = u_xlat16_5 * 2.0 + -1.0;
    u_xlat5.x = u_xlat16_18 * _FordingParam.z + _FordingLevel;
    u_xlat10 = (-u_xlat0.x) + u_xlat5.x;
    u_xlat10 = u_xlat10 / u_xlat5.x;
    u_xlat10 = clamp(u_xlat10, 0.0, 1.0);
    u_xlat16_4.xyz = _DeepColor.xyz + (-_ShallowColor.xyz);
    u_xlat16_4.xyz = (float3)(u_xlat10) * u_xlat16_4.xyz + _ShallowColor.xyz;
    u_xlat16_2.xyz = (-u_xlat16_2.xyz) * input.color.xyz + u_xlat16_4.xyz;
    u_xlat16_2.xyz = (float3)(u_xlat10) * u_xlat16_2.xyz + u_xlat16_3.xyz;
    u_xlatb0.x = u_xlat5.x>=u_xlat0.x;
    u_xlatb0.y = _FordingParam.w>=u_xlat10;
    u_xlat0.x = u_xlatb0.x ? float(1.0) : 0.0;
    u_xlat0.y = u_xlatb0.y ? float(1.0) : 0.0;
;
    u_xlat0.x = u_xlat0.y * u_xlat0.x;
    u_xlat5.x = float(1.0) / _FordingParam.w;
    u_xlat5.x = u_xlat5.x * u_xlat10;
    u_xlat5.x = clamp(u_xlat5.x, 0.0, 1.0);
    u_xlat10 = u_xlat5.x * -2.0 + 3.0;
    u_xlat5.x = u_xlat5.x * u_xlat5.x;
    u_xlat5.x = u_xlat5.x * u_xlat10;
    u_xlat0.x = u_xlat5.x * u_xlat0.x;
    u_xlat0.xyz = u_xlat0.xxx * _EdgeColor.xyz + u_xlat16_2.xyz;
    u_xlat16_2.xyz = max(u_xlat0.xyz, float3(0.0,0.0,0.0));
    u_xlat16_2.xyz = (float3)(u_xlat16_17) * u_xlat16_2.xyz;
    u_xlat0.xyz = u_xlat0.xyz * (float3)(u_xlat16_17) + (-u_xlat16_2.xyz);
    u_xlat0.xyz = (float3)(_LightAtten) * u_xlat0.xyz + u_xlat16_2.xyz;
    u_xlat15 = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlatb15 = u_xlat15<0.0;
    if(u_xlatb15){clip(-1);}
    result.xyz = u_xlat0.xyz;
    result.w = u_xlat16_17;
    return result;

}
#elif !defined(USE_SHAPE_LIGHT_TYPE_0) && defined(_FORDING) && !defined(_LIGHT_AFFECTS_ADDITIVE) && defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
float4 _FordingParam;
half _FordingLevel;
half _FordingOffset;
half _FordingScale;
half3 _DeepColor;
half3 _ShallowColor;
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
half4 _EdgeColor;
sampler2D _FordingTex;
sampler2D _MainTex;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float3 u_xlat0;
half4 u_xlat16_0;
bool2 u_xlatb0;
half4 u_xlat16_1;
float u_xlat2;
bool u_xlatb2;
float2 u_xlat3;
half3 u_xlat16_4;
float u_xlat5;
float2 u_xlat7;
half u_xlat16_7;
float u_xlat10;
float u_xlat12;
float u_xlat15;
bool u_xlatb15;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat16_1 = u_xlat16_0 * input.color;
    u_xlatb2 = input.color.w==0.0;
    if(u_xlatb2){
        result.xyz = u_xlat16_1.www * u_xlat16_1.xyz;
        result.w = u_xlat16_1.w;
        return result;
    }
    u_xlat2 = input.uv3.w * _FordingScale + _FordingOffset;
    u_xlat3.x = 0.0;
    u_xlat3.y = _Time.y * _FordingParam.y;
    u_xlat7.xy = input.uv3.xy * _FordingParam.xx + u_xlat3.xy;
    u_xlat16_7 = tex2Dbias(_FordingTex, float4(u_xlat7.xy, 0, _GlobalMipBias.x)).x;
    u_xlat16_4.x = u_xlat16_7 * 2.0 + -1.0;
    u_xlat7.x = u_xlat16_4.x * _FordingParam.z + _FordingLevel;
    u_xlat12 = (-u_xlat2) + u_xlat7.x;
    u_xlat12 = u_xlat12 / u_xlat7.x;
    u_xlat12 = clamp(u_xlat12, 0.0, 1.0);
    u_xlat16_4.xyz = _DeepColor.xyz + (-_ShallowColor.xyz);
    u_xlat16_4.xyz = (float3)(u_xlat12) * u_xlat16_4.xyz + _ShallowColor.xyz;
    u_xlat16_4.xyz = (-u_xlat16_0.xyz) * input.color.xyz + u_xlat16_4.xyz;
    u_xlat16_1.xyz = (float3)(u_xlat12) * u_xlat16_4.xyz + u_xlat16_1.xyz;
    u_xlatb0.x = u_xlat7.x>=u_xlat2;
    u_xlatb0.y = _FordingParam.w>=u_xlat12;
    u_xlat0.x = u_xlatb0.x ? float(1.0) : 0.0;
    u_xlat0.y = u_xlatb0.y ? float(1.0) : 0.0;
;
    u_xlat0.x = u_xlat0.y * u_xlat0.x;
    u_xlat5 = float(1.0) / _FordingParam.w;
    u_xlat5 = u_xlat5 * u_xlat12;
    u_xlat5 = clamp(u_xlat5, 0.0, 1.0);
    u_xlat10 = u_xlat5 * -2.0 + 3.0;
    u_xlat5 = u_xlat5 * u_xlat5;
    u_xlat5 = u_xlat5 * u_xlat10;
    u_xlat0.x = u_xlat5 * u_xlat0.x;
    u_xlat0.xyz = u_xlat0.xxx * _EdgeColor.xyz + u_xlat16_1.xyz;
    u_xlat16_1.xyz = max(u_xlat0.xyz, float3(0.0,0.0,0.0));
    u_xlat16_1.xyz = u_xlat16_1.www * u_xlat16_1.xyz;
    u_xlat0.xyz = u_xlat0.xyz * u_xlat16_1.www + (-u_xlat16_1.xyz);
    u_xlat0.xyz = (float3)(_LightAtten) * u_xlat0.xyz + u_xlat16_1.xyz;
    u_xlat15 = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlatb15 = u_xlat15<0.0;
    if(u_xlatb15){clip(-1);}
    result.xyz = u_xlat0.xyz;
    result.w = u_xlat16_1.w;
    return result;

}
#elif !defined(USE_SHAPE_LIGHT_TYPE_0) && !defined(_FORDING) && defined(_LIGHT_AFFECTS_ADDITIVE) && !defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
half Xhlslcc_UnusedX_FordingOffset;
half Xhlslcc_UnusedX_FordingScale;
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
sampler2D _MainTex;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float3 u_xlat0;
half4 u_xlat16_0;
float u_xlat1;
bool u_xlatb1;
half3 u_xlat16_2;
half3 u_xlat16_3;
half u_xlat16_14;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat1 = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlatb1 = u_xlat1<0.0;
    if(u_xlatb1){clip(-1);}
    u_xlatb1 = u_xlat16_0.w==0.0;
    u_xlat16_2.xyz = u_xlat16_0.xyz / u_xlat16_0.www;
    u_xlat16_2.xyz = (bool(u_xlatb1)) ? u_xlat16_0.xyz : u_xlat16_2.xyz;
    u_xlat16_14 = u_xlat16_0.w * input.color.w;
    u_xlat16_2.xyz = u_xlat16_2.xyz * input.color.xyz;
    u_xlat16_3.xyz = max(u_xlat16_2.xyz, float3(0.0,0.0,0.0));
    u_xlat16_3.xyz = (float3)(u_xlat16_14) * u_xlat16_3.xyz;
    u_xlat0.xyz = u_xlat16_2.xyz * (float3)(u_xlat16_14) + (-u_xlat16_3.xyz);
    u_xlat0.xyz = (float3)(_LightAtten) * u_xlat0.xyz + u_xlat16_3.xyz;
    result.xyz = u_xlat0.xyz;
    result.w = u_xlat16_14;
    return result;

}
#elif !defined(USE_SHAPE_LIGHT_TYPE_0) && !defined(_FORDING) && defined(_LIGHT_AFFECTS_ADDITIVE) && defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
half Xhlslcc_UnusedX_FordingOffset;
half Xhlslcc_UnusedX_FordingScale;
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
sampler2D _MainTex;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
half4 u_xlat16_0;
float3 u_xlat1;
bool u_xlatb1;
half3 u_xlat16_2;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat1.x = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlat16_0 = u_xlat16_0 * input.color;
    u_xlatb1 = u_xlat1.x<0.0;
    if(u_xlatb1){clip(-1);}
    u_xlat16_2.xyz = max(u_xlat16_0.xyz, float3(0.0,0.0,0.0));
    u_xlat16_2.xyz = u_xlat16_0.www * u_xlat16_2.xyz;
    u_xlat1.xyz = u_xlat16_0.xyz * u_xlat16_0.www + (-u_xlat16_2.xyz);
    u_xlat1.xyz = (float3)(_LightAtten) * u_xlat1.xyz + u_xlat16_2.xyz;
    result.xyz = u_xlat1.xyz;
    result.w = u_xlat16_0.w;
    return result;

}
#elif !defined(USE_SHAPE_LIGHT_TYPE_0) && defined(_FORDING) && defined(_LIGHT_AFFECTS_ADDITIVE) && !defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
float4 _FordingParam;
half _FordingLevel;
half _FordingOffset;
half _FordingScale;
half3 _DeepColor;
half3 _ShallowColor;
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
half4 _EdgeColor;
sampler2D _FordingTex;
sampler2D _MainTex;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float3 u_xlat0;
half4 u_xlat16_0;
float2 u_xlat1;
half u_xlat16_1;
bool u_xlatb1;
half3 u_xlat16_2;
half3 u_xlat16_3;
half3 u_xlat16_4;
float u_xlat6;
float u_xlat11;
bool u_xlatb11;
float u_xlat16;
half u_xlat16_17;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat1.x = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlatb1 = u_xlat1.x<0.0;
    if(u_xlatb1){clip(-1);}
    u_xlat1.x = 0.0;
    u_xlat1.y = _Time.y * _FordingParam.y;
    u_xlat1.xy = input.uv3.xy * _FordingParam.xx + u_xlat1.xy;
    u_xlat16_1 = tex2Dbias(_FordingTex, float4(u_xlat1.xy, 0, _GlobalMipBias.x)).x;
    u_xlat16_2.x = u_xlat16_1 * 2.0 + -1.0;
    u_xlat1.x = u_xlat16_2.x * _FordingParam.z + _FordingLevel;
    u_xlat6 = input.uv3.w * _FordingScale + _FordingOffset;
    u_xlatb11 = u_xlat1.x>=u_xlat6;
    u_xlat6 = (-u_xlat6) + u_xlat1.x;
    u_xlat1.x = u_xlat6 / u_xlat1.x;
    u_xlat1.x = clamp(u_xlat1.x, 0.0, 1.0);
    u_xlat6 = u_xlatb11 ? 1.0 : float(0.0);
    u_xlatb11 = _FordingParam.w>=u_xlat1.x;
    u_xlat11 = u_xlatb11 ? 1.0 : float(0.0);
    u_xlat6 = u_xlat11 * u_xlat6;
    u_xlat11 = float(1.0) / _FordingParam.w;
    u_xlat11 = u_xlat11 * u_xlat1.x;
    u_xlat11 = clamp(u_xlat11, 0.0, 1.0);
    u_xlat16 = u_xlat11 * -2.0 + 3.0;
    u_xlat11 = u_xlat11 * u_xlat11;
    u_xlat11 = u_xlat11 * u_xlat16;
    u_xlat6 = u_xlat11 * u_xlat6;
    u_xlatb11 = u_xlat16_0.w==0.0;
    u_xlat16_2.xyz = u_xlat16_0.xyz / u_xlat16_0.www;
    u_xlat16_2.xyz = (bool(u_xlatb11)) ? u_xlat16_0.xyz : u_xlat16_2.xyz;
    u_xlat16_17 = u_xlat16_0.w * input.color.w;
    u_xlat16_3.xyz = u_xlat16_2.xyz * input.color.xyz;
    u_xlat16_4.xyz = _DeepColor.xyz + (-_ShallowColor.xyz);
    u_xlat16_4.xyz = u_xlat1.xxx * u_xlat16_4.xyz + _ShallowColor.xyz;
    u_xlat16_2.xyz = (-u_xlat16_2.xyz) * input.color.xyz + u_xlat16_4.xyz;
    u_xlat16_2.xyz = u_xlat1.xxx * u_xlat16_2.xyz + u_xlat16_3.xyz;
    u_xlat0.xyz = (float3)(u_xlat6) * _EdgeColor.xyz + u_xlat16_2.xyz;
    u_xlat16_2.xyz = max(u_xlat0.xyz, float3(0.0,0.0,0.0));
    u_xlat16_2.xyz = (float3)(u_xlat16_17) * u_xlat16_2.xyz;
    u_xlat0.xyz = u_xlat0.xyz * (float3)(u_xlat16_17) + (-u_xlat16_2.xyz);
    u_xlat0.xyz = (float3)(_LightAtten) * u_xlat0.xyz + u_xlat16_2.xyz;
    result.xyz = u_xlat0.xyz;
    result.w = u_xlat16_17;
    return result;

}
#elif !defined(USE_SHAPE_LIGHT_TYPE_0) && defined(_FORDING) && defined(_LIGHT_AFFECTS_ADDITIVE) && defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; float4 uv3:TEXCOORD3; };

float _ClipAlpha;
float _LightAtten;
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
float4 _FordingParam;
half _FordingLevel;
half _FordingOffset;
half _FordingScale;
half3 _DeepColor;
half3 _ShallowColor;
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
half4 _EdgeColor;
sampler2D _FordingTex;
sampler2D _MainTex;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
half4 u_xlat16_1;
half4 u_xlat16_2;
half3 u_xlat16_3;
float3 u_xlat4;
bool3 u_xlatb4;
bool3 u_xlatb5;
bool u_xlatb18;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xzw = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    output.uv3.w = u_xlat0.y;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xzw;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv3.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xyz = u_xlat0.xyw / u_xlat0.www;
    u_xlat16_2.xyz = input.color.xyz / input.color.www;
    u_xlat16_3.xyz = u_xlat16_2.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_3.xyz = u_xlat16_3.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat1.xyz = log2(abs(u_xlat16_3.xyz));
    u_xlat1.xyz = u_xlat1.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat1.xyz = exp2(u_xlat1.xyz);
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb4.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= u_xlat16_2.xyzx).xyz;
    u_xlat16_2.x = (u_xlatb4.x) ? u_xlat16_3.x : u_xlat1.x;
    u_xlat16_2.y = (u_xlatb4.y) ? u_xlat16_3.y : u_xlat1.y;
    u_xlat16_2.z = (u_xlatb4.z) ? u_xlat16_3.z : u_xlat1.z;
    u_xlat16_1.xyz = u_xlat16_2.xyz * input.color.www;
    u_xlat16_2.xyz = input.color.xyz + float3(0.0549999997,0.0549999997,0.0549999997);
    u_xlat16_2.xyz = u_xlat16_2.xyz * float3(0.947867334,0.947867334,0.947867334);
    u_xlat4.xyz = log2(abs(u_xlat16_2.xyz));
    u_xlat4.xyz = u_xlat4.xyz * float3(2.4000001,2.4000001,2.4000001);
    u_xlat4.xyz = exp2(u_xlat4.xyz);
    u_xlat16_2.xyz = input.color.xyz * float3(0.0773993805,0.0773993805,0.0773993805);
    u_xlatb5.xyz = (float4(0.0404499993,0.0404499993,0.0404499993,0.0) >= input.color.xyzx).xyz;
    {
        float4 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb5.x) ? u_xlat16_2.x : u_xlat4.x;
        hlslcc_movcTemp.y = (u_xlatb5.y) ? u_xlat16_2.y : u_xlat4.y;
        hlslcc_movcTemp.z = (u_xlatb5.z) ? u_xlat16_2.z : u_xlat4.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlatb18 = input.color.w==0.0;
    u_xlat16_2.w = 0.0;
    u_xlat16_1.w = input.color.w;
    u_xlat16_1 = (bool(u_xlatb18)) ? u_xlat16_2 : u_xlat16_1;
    u_xlatb18 = u_xlat16_1.w==0.0;
    u_xlat16_2.xyz = u_xlat16_1.xyz / u_xlat16_1.www;
    output.color.xyz = (bool(u_xlatb18)) ? u_xlat16_1.xyz : u_xlat16_2.xyz;
    output.color.w = u_xlat16_1.w;
    u_xlat0.y = u_xlat0.y * _ProjectionParams.x;
    u_xlat0.xzw = u_xlat0.xzy * float3(0.5,0.5,0.5);
    output.world.xy = u_xlat0.zz + u_xlat0.xw;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
half4 u_xlat16_0;
float3 u_xlat1;
half u_xlat16_1;
bool u_xlatb1;
half3 u_xlat16_2;
float u_xlat4;
float u_xlat7;
bool u_xlatb7;
float u_xlat10;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat1.x = u_xlat16_0.w * input.color.w + (-_ClipAlpha);
    u_xlatb1 = u_xlat1.x<0.0;
    if(u_xlatb1){clip(-1);}
    u_xlat1.x = 0.0;
    u_xlat1.y = _Time.y * _FordingParam.y;
    u_xlat1.xy = input.uv3.xy * _FordingParam.xx + u_xlat1.xy;
    u_xlat16_1 = tex2Dbias(_FordingTex, float4(u_xlat1.xy, 0, _GlobalMipBias.x)).x;
    u_xlat16_2.x = u_xlat16_1 * 2.0 + -1.0;
    u_xlat1.x = u_xlat16_2.x * _FordingParam.z + _FordingLevel;
    u_xlat4 = input.uv3.w * _FordingScale + _FordingOffset;
    u_xlatb7 = u_xlat1.x>=u_xlat4;
    u_xlat4 = (-u_xlat4) + u_xlat1.x;
    u_xlat1.x = u_xlat4 / u_xlat1.x;
    u_xlat1.x = clamp(u_xlat1.x, 0.0, 1.0);
    u_xlat4 = u_xlatb7 ? 1.0 : float(0.0);
    u_xlatb7 = _FordingParam.w>=u_xlat1.x;
    u_xlat7 = u_xlatb7 ? 1.0 : float(0.0);
    u_xlat4 = u_xlat7 * u_xlat4;
    u_xlat7 = float(1.0) / _FordingParam.w;
    u_xlat7 = u_xlat7 * u_xlat1.x;
    u_xlat7 = clamp(u_xlat7, 0.0, 1.0);
    u_xlat10 = u_xlat7 * -2.0 + 3.0;
    u_xlat7 = u_xlat7 * u_xlat7;
    u_xlat7 = u_xlat7 * u_xlat10;
    u_xlat4 = u_xlat7 * u_xlat4;
    u_xlat16_2.xyz = _DeepColor.xyz + (-_ShallowColor.xyz);
    u_xlat16_2.xyz = u_xlat1.xxx * u_xlat16_2.xyz + _ShallowColor.xyz;
    u_xlat16_2.xyz = (-u_xlat16_0.xyz) * input.color.xyz + u_xlat16_2.xyz;
    u_xlat16_0 = u_xlat16_0 * input.color;
    u_xlat16_2.xyz = u_xlat1.xxx * u_xlat16_2.xyz + u_xlat16_0.xyz;
    u_xlat1.xyz = (float3)(u_xlat4) * _EdgeColor.xyz + u_xlat16_2.xyz;
    u_xlat16_2.xyz = max(u_xlat1.xyz, float3(0.0,0.0,0.0));
    u_xlat16_2.xyz = u_xlat16_0.www * u_xlat16_2.xyz;
    u_xlat1.xyz = u_xlat1.xyz * u_xlat16_0.www + (-u_xlat16_2.xyz);
    u_xlat1.xyz = (float3)(_LightAtten) * u_xlat1.xyz + u_xlat16_2.xyz;
    result.xyz = u_xlat1.xyz;
    result.w = u_xlat16_0.w;
    return result;

}
#endif
ENDCG
}
Pass {
Name "Unlit"
Tags { "IGNOREPROJECTOR"="true" "LIGHTMODE"="UniversalForward" "QUEUE"="Transparent" "RenderPipeline"="UniversalPipeline" "RenderType"="Transparent" }
Cull Off
ZWrite Off
ZTest LEqual
Blend One OneMinusSrcAlpha, One OneMinusSrcAlpha
BlendOp Add, Add
ColorMask RGBA
Stencil { Ref [_StencilRef] ReadMask 255 WriteMask 255 Comp [_StencilComp] Pass Keep Fail Keep ZFail Keep }
AlphaToMask Off
CGPROGRAM
#pragma target 4.5
#pragma vertex vert
#pragma fragment frag
#pragma multi_compile __ _STRAIGHT_ALPHA_INPUT
#include "UnityCG.cginc"
#if !defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };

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
sampler2D _MainTex;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;

    u_xlat0 = input.vertex.yyyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]);
    u_xlat0 = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]) * input.vertex.xxxx + u_xlat0;
    u_xlat0 = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]) * input.vertex.zzzz + u_xlat0;
    u_xlat0 = u_xlat0 + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]);
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.position = float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]) * u_xlat0.wwww + u_xlat1;
    output.color = input.color;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
half4 u_xlat16_0;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    result = u_xlat16_0 * input.color;
    return result;

}
#elif defined(_STRAIGHT_ALPHA_INPUT)
struct Input { float3 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };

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
sampler2D _MainTex;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;

    u_xlat0 = input.vertex.yyyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]);
    u_xlat0 = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]) * input.vertex.xxxx + u_xlat0;
    u_xlat0 = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]) * input.vertex.zzzz + u_xlat0;
    u_xlat0 = u_xlat0 + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]);
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.position = float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]) * u_xlat0.wwww + u_xlat1;
    output.color = input.color;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float3 u_xlat0;
half4 u_xlat16_0;

    u_xlat16_0 = tex2Dbias(_MainTex, float4(input.uv.xy, 0, _GlobalMipBias.x));
    u_xlat0.xyz = u_xlat16_0.xyz * input.color.xyz;
    result.xyz = u_xlat16_0.www * u_xlat0.xyz;
    result.w = u_xlat16_0.w * input.color.w;
    return result;

}
#endif
ENDCG
}
}
Fallback Off
}
