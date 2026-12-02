Shader "Custom/MapSelectSea" {
Properties {

_MainTex ("MainTex", 2D) = "white" { }

_SeaNoiseTex ("SeaNoiseTex", 2D) = "white" { }

_SeaNoise ("SeaNoise", Vector) = (0.2,0.25,0,0)

_SeaNoiseStrength ("SeaNoiseStrength", Float) = 0.10000000149011612

_CausticsTex ("Caustics", 2D) = "black" { }

_CausticsBrightness ("Caustics Brightness", Float) = 2.0

_CausticsTiling ("Caustics Tiling", Float) = 0.5

_CausticsSpeed ("Caustics Speed multiplier", Float) = 0.10000000149011612

_BumpMap ("Normals", 2D) = "bump" { }

_NormalTiling ("Normals Tiling", Float) = 1.0

_NormalSpeed ("Normals Speed", Float) = 0.20000000298023224

_NormalStrength ("Normals Strength", Range(0, 1)) = 0.5

_FoamTex ("Foam", 2D) = "white" { }

_FoamSpeed ("Foam Speed", Float) = 0.10000000149011612

_FoamTiling ("Foam Tiling", Float) = 0.10000000149011612

_FoamCutoff ("Foam Cutoff", Range(0, 1)) = 0.0

}
SubShader {
LOD 0
Tags { "QUEUE"="Transparent" "RenderPipeline"="UniversalPipeline" "RenderType"="Transparent" }
Pass {
Tags { "QUEUE"="Transparent" "RenderPipeline"="UniversalPipeline" "RenderType"="Transparent" }
Cull Off
ZWrite Off
ZTest LEqual
Blend SrcAlpha OneMinusSrcAlpha, SrcAlpha OneMinusSrcAlpha
BlendOp Add, Add
ColorMask RGBA
Stencil { Ref 0 ReadMask 255 WriteMask 255 Comp Always Pass Keep Fail Keep ZFail Keep }
AlphaToMask Off
CGPROGRAM
#pragma target 4.5
#pragma vertex vert
#pragma fragment frag
#include "UnityCG.cginc"
struct Input { float4 vertex:POSITION; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float2 uv:TEXCOORD0; float2 world:TEXCOORD1; };

float _CausticsBrightness;
float _CausticsSpeed;
float _CausticsTiling;
float _FoamCutoff;
float _FoamSpeed;
float _FoamTiling;
float _NormalSpeed;
float _NormalStrength;
float _NormalTiling;
float _SeaNoiseStrength;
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
float4 _SeaNoise;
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
half4 _SeaNoiseTex_ST;
sampler2D _BumpMap;
sampler2D _CausticsTex;
sampler2D _FoamTex;
sampler2D _MainTex;
sampler2D _SeaNoiseTex;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
float4 u_xlat1;
float2 u_xlat4;

    u_xlat0 = input.vertex.yyyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]);
    u_xlat0 = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]) * input.vertex.xxxx + u_xlat0;
    u_xlat0 = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]) * input.vertex.zzzz + u_xlat0;
    u_xlat0 = u_xlat0 + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]);
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.position = float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]) * u_xlat0.wwww + u_xlat1;
    u_xlat0.xy = _Time.xx * _SeaNoise.xy;
    u_xlat0.xy = frac(u_xlat0.xy);
    u_xlat4.xy = input.uv.xy * _SeaNoiseTex_ST.xy + _SeaNoiseTex_ST.zw;
    output.world.xy = u_xlat0.xy + u_xlat4.xy;
    output.uv.xy = input.uv.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float2 u_xlat0;
half4 u_xlat16_0;
half4 u_xlat16_1;
float3 u_xlat2;
half3 u_xlat16_2;
half4 u_xlat16_3;
half3 u_xlat16_4;
float3 u_xlat5;
half3 u_xlat16_5;
float3 u_xlat6;
half3 u_xlat16_6;
half3 u_xlat16_7;
float2 u_xlat16;
float2 u_xlat22;
float u_xlat26;
float u_xlat29;

    u_xlat0.xy = input.uv.xy * (float2)(_NormalTiling);
    u_xlat16.xy = _Time.yy * float2(_NormalSpeed,_FoamSpeed);
    u_xlat0.xy = u_xlat0.xy * float2(0.800000012,0.800000012) + (-u_xlat16.xx);
    u_xlat16_1.xyz = tex2Dbias(_BumpMap, float4(u_xlat0.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_1 = u_xlat16_1.zzxy * float4(2.0,2.0,2.0,2.0) + float4(-1.0,-1.0,-1.0,-1.0);
    u_xlat0.xy = input.uv.xy * (float2)(_NormalTiling) + u_xlat16.xx;
    u_xlat16.xy = input.uv.xy * (float2)(_FoamTiling) + u_xlat16.yy;
    u_xlat16_2.xyz = tex2Dbias(_FoamTex, float4(u_xlat16.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_0.xyz = tex2Dbias(_BumpMap, float4(u_xlat0.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_0 = u_xlat16_0.xyzz * float4(2.0,2.0,2.0,2.0) + float4(-1.0,-1.0,-1.0,-1.0);
    u_xlat16_3 = u_xlat16_1 * u_xlat16_0;
    u_xlat16_4.z = u_xlat16_1.y * u_xlat16_0.w;
    u_xlat16_4.xy = u_xlat16_3.zw + u_xlat16_3.xy;
    u_xlat16_3.x = dot(u_xlat16_4.xyz, u_xlat16_4.xyz);
    u_xlat16_3.x = rsqrt(u_xlat16_3.x);
    u_xlat16_3.x = u_xlat16_3.x * u_xlat16_4.z;
    u_xlat26 = (-_NormalStrength) + 1.0;
    u_xlat5.x = (-u_xlat26) + 1.0;
    u_xlat26 = u_xlat16_3.x * u_xlat5.x + u_xlat26;
    u_xlat5.xy = input.uv.xy * (float2)(_FoamTiling);
    u_xlat5.xy = u_xlat5.xy * float2(0.800000012,0.800000012) + float2(1.0,1.0);
    u_xlat5.xy = (-(float2)(float2(_FoamSpeed, _FoamSpeed))) * _Time.yy + u_xlat5.xy;
    u_xlat16_5.xyz = tex2Dbias(_FoamTex, float4(u_xlat5.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_3.xyz = u_xlat16_2.xyz + u_xlat16_5.xyz;
    u_xlat16_3.xyz = clamp(u_xlat16_3.xyz, 0.0, 1.0);
    u_xlat2.xyz = u_xlat16_3.xyz + (-(float3)(float3(_FoamCutoff, _FoamCutoff, _FoamCutoff)));
    u_xlat5.x = (-_FoamCutoff) + 1.0;
    u_xlat5.x = float(1.0) / u_xlat5.x;
    u_xlat2.xyz = u_xlat2.xyz * u_xlat5.xxx;
    u_xlat2.xyz = clamp(u_xlat2.xyz, 0.0, 1.0);
    u_xlat5.xyz = u_xlat2.xyz * float3(-2.0,-2.0,-2.0) + float3(3.0,3.0,3.0);
    u_xlat2.xyz = u_xlat2.xyz * u_xlat2.xyz;
    u_xlat6.xy = input.uv.xy * (float2)(float2(_CausticsTiling, _CausticsTiling));
    u_xlat29 = _Time.y * _CausticsSpeed;
    u_xlat6.xy = u_xlat6.xy * float2(0.800000012,0.800000012) + (-(float2)(u_xlat29));
    u_xlat22.xy = input.uv.xy * (float2)(float2(_CausticsTiling, _CausticsTiling)) + (float2)(u_xlat29);
    u_xlat16_7.xyz = tex2Dbias(_CausticsTex, float4(u_xlat22.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_6.xyz = tex2Dbias(_CausticsTex, float4(u_xlat6.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_3.xyz = min(u_xlat16_6.xyz, u_xlat16_7.xyz);
    u_xlat6.xyz = u_xlat16_3.xyz * (float3)(float3(_CausticsBrightness, _CausticsBrightness, _CausticsBrightness));
    u_xlat2.xyz = u_xlat5.xyz * u_xlat2.xyz + u_xlat6.xyz;
    u_xlat16_5.x = tex2Dbias(_SeaNoiseTex, float4(input.world.xy, 0, _GlobalMipBias.x)).z;
    u_xlat5.xy = u_xlat16_5.xx * (float2)(_SeaNoiseStrength) + input.uv.xy;
    u_xlat16_0 = tex2Dbias(_MainTex, float4(u_xlat5.xy, 0, _GlobalMipBias.x));
    u_xlat2.xyz = u_xlat2.xyz + u_xlat16_0.xyz;
    u_xlat16_0.xyz = (float3)(u_xlat26) * u_xlat2.xyz;
    result = u_xlat16_0;
    return result;

}
ENDCG
}
}
Fallback Off
}
