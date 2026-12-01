Shader "Zjcs/Combat/TimelineParticleMainTex" {
Properties {
[Header(MainTex)] _MainTex ("MainTex", 2D) = "white" { }
[Header(Main)] _MainColor ("MainColor", Color) = (1,1,1,1)
_MainTex_MoveCenter ("MainTex_Move&Center", Vector) = (0,0,0,0)
_Maintex_Rota ("Maintex_Rota", Float) = 0.0
[Enum(Rotate_Maintex,0,Move_Maintex,1)] _Maintex_Rotator ("Maintex_Rotator", Float) = 0.0
[Toggle] _UseCustomData ("Use CustomData", Float) = 0.0
[Toggle] _ClampMainUV ("Clamp MainUV", Float) = 0.0
_ColorIntensity ("ColorIntensity", Range(0, 20)) = 1.0
[Toggle] _IntensityAffectAlpha ("Intensity Affect Alpha", Float) = 0.0
_WorldClipHeight ("WorldClipHeight", Float) = -1000000.0
_BlendOp ("__blendop", Float) = 0.0
_SrcBlend ("SrcBlend", Float) = 5.0
_DstBlend ("DstBlend", Float) = 10.0
[Space] [Header(Rendering)] [Enum(Cull Off,0, Cull Front,1, Cull Back,2)] _CullMode ("Culling", Float) = 0.0
_ZWrite ("ZWrite On", Float) = 1.0
_ZTest ("ZTest", Float) = 4.0
_ColorMask ("Color Mask", Float) = 14.0
_Stencil ("Stencil ID", Float) = 0.0
[Header(Stencil)] [Enum(UnityEngine.Rendering.CompareFunction)] _StencilComp ("Stencil Comparison", Float) = 8.0
[Enum(UnityEngine.Rendering.StencilOp)] _StencilOp ("Stencil Operation", Float) = 0.0
_StencilReadMask ("Stencil Read Mask", Float) = 255.0
_StencilWriteMask ("Stencil Write Mask", Float) = 255.0
}
SubShader {
Tags { "QUEUE"="Transparent" "RenderPipeline"="UniversalPipeline" "RenderType"="Transparent" }
Pass {
Tags { "LIGHTMODE"="Universal2D" "QUEUE"="Transparent" "RenderPipeline"="UniversalPipeline" "RenderType"="Transparent" }
Cull [_CullMode]
ZWrite [_ZWrite]
ZTest [_ZTest]
Blend [_SrcBlend] [_DstBlend], [_SrcBlend] [_DstBlend]
BlendOp [_BlendOp], [_BlendOp]
ColorMask [_ColorMask]
Stencil { Ref [_Stencil] ReadMask [_StencilReadMask] WriteMask [_StencilWriteMask] Comp [_StencilComp] Pass [_StencilOp] Fail Keep ZFail Keep }
AlphaToMask Off
CGPROGRAM
#pragma target 4.5
#pragma vertex vert
#pragma fragment frag
#include "UnityCG.cginc"
struct Input { float4 vertex:POSITION; float4 uv:TEXCOORD0; float4 uv1:TEXCOORD1; float4 color:COLOR0; };
struct Varying { float4 position:SV_POSITION; float4 uv:TEXCOORD0; float4 color:COLOR0; float2 world:TEXCOORD1; float4 uv6:TEXCOORD6; float3 uv7:TEXCOORD7; };

float _ClampMainUV;
float _Maintex_Rota;
float _Maintex_Rotator;
float _UIMaskSoftnessX;
float _UIMaskSoftnessY;
float _UseCustomData;
float _WorldClipHeight;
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
float4 _ClipRect;
float4 _MainColor;
float4 _MainTex_MoveCenter;
float4 _MainTex_ST;
half _ColorIntensity;
half _IntensityAffectAlpha;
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
bool u_xlatb1;
float2 u_xlat2;
float u_xlat3;
float3 u_xlat4;
float u_xlat11;

    u_xlat0.xyz = input.vertex.yyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]).xyz;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]).xyz * input.vertex.xxx + u_xlat0.xyz;
    u_xlat0.xyz = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]).xyz * input.vertex.zzz + u_xlat0.xyz;
    u_xlat0.xyz = u_xlat0.xyz + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]).xyz;
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    output.uv7.xyz = u_xlat0.xyz;
    u_xlat0 = u_xlat1 + float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]);
    output.position = u_xlat0;
    u_xlat0.xy = float2(_UIMaskSoftnessX,_UIMaskSoftnessY) * float2(0.25,0.25) + abs(u_xlat0.ww);
    u_xlat0.zw = float2(0.25,0.25) / u_xlat0.xy;
    output.uv = input.uv;
    output.color = input.color * _MainColor;
    u_xlatb1 = any(float4(0.0,0.0,0.0,0.0)!=(float4)(_UseCustomData));
    u_xlat1.xy = bool(u_xlatb1) ? input.uv1.xy : float2(0.0,0.0);
    u_xlat1.xy = u_xlat1.xy + input.uv.xy;
    u_xlat1.xy = u_xlat1.xy * _MainTex_ST.xy + _MainTex_ST.zw;
    u_xlat1.xy = u_xlat1.xy + (-_MainTex_MoveCenter.zw);
    u_xlat11 = _Time.y * _Maintex_Rota;
    u_xlat11 = frac(u_xlat11);
    u_xlat11 = u_xlat11 * 6.28299999 + (-_Maintex_Rota);
    u_xlat11 = _Maintex_Rotator * u_xlat11 + _Maintex_Rota;
    u_xlat11 = u_xlat11 * 6.28318548;
    u_xlat2.x = sin(u_xlat11);
    u_xlat3 = cos(u_xlat11);
    u_xlat4.z = u_xlat2.x;
    u_xlat4.y = u_xlat3;
    u_xlat4.x = (-u_xlat2.x);
    u_xlat2.y = dot(u_xlat1.xy, u_xlat4.xy);
    u_xlat2.x = dot(u_xlat1.xy, u_xlat4.yz);
    u_xlat1.xy = u_xlat2.xy + _MainTex_MoveCenter.zw;
    output.world.xy = _Time.yy * _MainTex_MoveCenter.xy + u_xlat1.xy;
    u_xlat1.xy = input.vertex.xy * float2(2.0,2.0) + (-_ClipRect.xy);
    u_xlat0.xy = u_xlat1.xy + (-_ClipRect.zw);
    output.uv6 = u_xlat0;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float4 u_xlat0;
half4 u_xlat16_0;
bool u_xlatb0;
half u_xlat16_1;
float u_xlat2;
float2 u_xlat3;
float u_xlat9;

    u_xlat0.x = input.uv7.y + (-_WorldClipHeight);
    u_xlatb0 = u_xlat0.x<0.0;
    if(u_xlatb0){clip(-1);}
    u_xlatb0 = any(float4(0.0,0.0,0.0,0.0)!=(float4)(_ClampMainUV));
    u_xlat3.xy = input.world.xy;
    u_xlat3.xy = clamp(u_xlat3.xy, 0.0, 1.0);
    u_xlat0.xy = (bool(u_xlatb0)) ? u_xlat3.xy : input.world.xy;
    u_xlat16_0 = tex2Dbias(_MainTex, float4(u_xlat0.xy, 0, _GlobalMipBias.x));
    u_xlat0 = u_xlat16_0 * input.color;
    u_xlat16_1 = _ColorIntensity + -1.0;
    u_xlat16_1 = _IntensityAffectAlpha * u_xlat16_1 + 1.0;
    u_xlat2 = u_xlat0.w * u_xlat16_1 + -0.00100000005;
    u_xlat9 = u_xlat0.w * u_xlat16_1;
    result.xyz = u_xlat0.xyz * (float3)(_ColorIntensity);
    result.w = u_xlat9;
    u_xlatb0 = u_xlat2<0.0;
    if(u_xlatb0){clip(-1);}
    return result;

}
ENDCG
}
}
}
