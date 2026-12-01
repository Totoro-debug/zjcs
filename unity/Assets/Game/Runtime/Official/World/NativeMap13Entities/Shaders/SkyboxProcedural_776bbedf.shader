Shader "Zjcs/Official/World/Map13/Entity/SkyboxProcedural_776bbedf" {
Properties {

[KeywordEnum(None, Simple, High Quality)] _SunDisk ("Sun", Float) = 2.0

_SunSize ("Sun Size", Range(0, 1)) = 0.03999999910593033

_SunSizeConvergence ("Sun Size Convergence", Range(1, 10)) = 5.0

_AtmosphereThickness ("Atmosphere Thickness", Range(0, 5)) = 1.0

_SkyTint ("Sky Tint", Color) = (0.5,0.5,0.5,1)

_GroundColor ("Ground", Color) = (0.369,0.349,0.341,1)

_Exposure ("Exposure", Range(0, 8)) = 1.2999999523162842

}
SubShader {
LOD 0
Tags { "PreviewType"="Skybox" "QUEUE"="Background" "RenderType"="Background" }
Pass {
Tags { "PreviewType"="Skybox" "QUEUE"="Background" "RenderType"="Background" }
Cull Off
ZWrite Off
ZTest LEqual
Blend One Zero, One Zero
BlendOp Add, Add
ColorMask RGBA
Stencil { Ref 0 ReadMask 255 WriteMask 255 Comp Always Pass Keep Fail Keep ZFail Keep }
AlphaToMask Off
CGPROGRAM
#pragma target 4.5
#pragma vertex vert
#pragma fragment frag
#pragma multi_compile_local __ _SUNDISK_HIGH_QUALITY
#pragma multi_compile_local __ _SUNDISK_NONE
#pragma multi_compile_local __ _SUNDISK_SIMPLE
#include "UnityCG.cginc"
#if !defined(_SUNDISK_HIGH_QUALITY) && defined(_SUNDISK_NONE) && !defined(_SUNDISK_SIMPLE)
struct Input { float4 vertex:POSITION; };
struct Varying { float4 position:SV_POSITION; float uv:TEXCOORD0; float3 world:TEXCOORD1; float3 mask:TEXCOORD2; };

half _AtmosphereThickness;
half _Exposure;
half3 _GroundColor;
half3 _SkyTint;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
half3 u_xlat16_0;
bool u_xlatb0;
float4 u_xlat1;
half4 u_xlat16_1;
float4 u_xlat2;
half3 u_xlat16_3;
float3 u_xlat4;
float3 u_xlat5;
half3 u_xlat16_5;
float4 u_xlat6;
float3 u_xlat7;
float u_xlat8;
float2 u_xlat14;
float u_xlat16;
float u_xlat24;
float u_xlat26;
float u_xlat28;
float u_xlat29;

    u_xlat0 = input.vertex.yyyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]);
    u_xlat0 = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]) * input.vertex.xxxx + u_xlat0;
    u_xlat0 = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]) * input.vertex.zzzz + u_xlat0;
    u_xlat1 = u_xlat0 + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]);
    u_xlat2 = u_xlat1.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat2 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat1.xxxx + u_xlat2;
    u_xlat2 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat1.zzzz + u_xlat2;
    output.position = float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]) * u_xlat1.wwww + u_xlat2;
    u_xlat16_1 = log2(float4(_SkyTint.x,_SkyTint.y,_SkyTint.z,_AtmosphereThickness));
    u_xlat16_1 = u_xlat16_1 * float4(0.454545468,0.454545468,0.454545468,2.5);
    u_xlat16_1 = exp2(u_xlat16_1);
    u_xlat2.xyz = (-u_xlat16_1.xyz) + float3(1.0,1.0,1.0);
    u_xlat2.xyz = u_xlat2.xyz * float3(0.300000012,0.300000042,0.300000012) + float3(0.5,0.419999987,0.324999988);
    u_xlat2.xyz = u_xlat2.xyz * u_xlat2.xyz;
    u_xlat2.xyz = u_xlat2.xyz * u_xlat2.xyz;
    u_xlat2.xyz = float3(1.0,1.0,1.0) / u_xlat2.xyz;
    u_xlat16_3.xy = u_xlat16_1.ww * float2(0.049999997,0.0314159282);
    u_xlat24 = dot(u_xlat0.xyz, u_xlat0.xyz);
    u_xlat24 = rsqrt(u_xlat24);
    u_xlat4.xyz = (float3)(u_xlat24) * u_xlat0.xyz;
    u_xlatb0 = u_xlat4.y>=0.0;
    if(u_xlatb0){
        u_xlat0.x = u_xlat4.y * u_xlat4.y + 0.0506249666;
        u_xlat0.x = sqrt(u_xlat0.x);
        u_xlat0.x = (-u_xlat0.y) * u_xlat24 + u_xlat0.x;
        u_xlat8 = (-u_xlat0.y) * u_xlat24 + 1.0;
        u_xlat16 = u_xlat8 * 5.25 + -6.80000019;
        u_xlat16 = u_xlat8 * u_xlat16 + 3.82999992;
        u_xlat16 = u_xlat8 * u_xlat16 + 0.458999991;
        u_xlat8 = u_xlat8 * u_xlat16 + -0.00286999997;
        u_xlat8 = u_xlat8 * 1.44269502;
        u_xlat0.y = exp2(u_xlat8);
        u_xlat0.xyz = u_xlat0.xyx * float3(0.5,0.246031836,20.0);
        u_xlat5.xyz = u_xlat0.xxx * u_xlat4.xyz;
        u_xlat5.xyz = u_xlat5.xyz * float3(0.5,0.5,0.5) + float3(0.0,1.00010002,0.0);
        u_xlat24 = dot(u_xlat5.xyz, u_xlat5.xyz);
        u_xlat24 = sqrt(u_xlat24);
        u_xlat26 = (-u_xlat24) + 1.0;
        u_xlat26 = u_xlat26 * 230.831207;
        u_xlat26 = exp2(u_xlat26);
        u_xlat28 = dot(_WorldSpaceLightPos0.xyz, u_xlat5.xyz);
        u_xlat28 = u_xlat28 / u_xlat24;
        u_xlat29 = dot(u_xlat4.xyz, u_xlat5.xyz);
        u_xlat24 = u_xlat29 / u_xlat24;
        u_xlat28 = (-u_xlat28) + 1.0;
        u_xlat29 = u_xlat28 * 5.25 + -6.80000019;
        u_xlat29 = u_xlat28 * u_xlat29 + 3.82999992;
        u_xlat29 = u_xlat28 * u_xlat29 + 0.458999991;
        u_xlat28 = u_xlat28 * u_xlat29 + -0.00286999997;
        u_xlat28 = u_xlat28 * 1.44269502;
        u_xlat28 = exp2(u_xlat28);
        u_xlat24 = (-u_xlat24) + 1.0;
        u_xlat29 = u_xlat24 * 5.25 + -6.80000019;
        u_xlat29 = u_xlat24 * u_xlat29 + 3.82999992;
        u_xlat29 = u_xlat24 * u_xlat29 + 0.458999991;
        u_xlat24 = u_xlat24 * u_xlat29 + -0.00286999997;
        u_xlat24 = u_xlat24 * 1.44269502;
        u_xlat24 = exp2(u_xlat24);
        u_xlat24 = u_xlat24 * 0.25;
        u_xlat24 = u_xlat28 * 0.25 + (-u_xlat24);
        u_xlat24 = u_xlat26 * u_xlat24 + u_xlat0.y;
        u_xlat24 = max(u_xlat24, 0.0);
        u_xlat24 = min(u_xlat24, 50.0);
        u_xlat6.xyz = u_xlat2.xyz * u_xlat16_3.yyy + float3(0.0125663709,0.0125663709,0.0125663709);
        u_xlat7.xyz = (-(float3)(u_xlat24)) * u_xlat6.xyz;
        u_xlat7.xyz = u_xlat7.xyz * float3(1.44269502,1.44269502,1.44269502);
        u_xlat7.xyz = exp2(u_xlat7.xyz);
        u_xlat24 = u_xlat0.z * u_xlat26;
        u_xlat5.xyz = u_xlat4.xyz * u_xlat0.xxx + u_xlat5.xyz;
        u_xlat0.x = dot(u_xlat5.xyz, u_xlat5.xyz);
        u_xlat0.x = sqrt(u_xlat0.x);
        u_xlat26 = (-u_xlat0.x) + 1.0;
        u_xlat26 = u_xlat26 * 230.831207;
        u_xlat26 = exp2(u_xlat26);
        u_xlat28 = dot(_WorldSpaceLightPos0.xyz, u_xlat5.xyz);
        u_xlat28 = u_xlat28 / u_xlat0.x;
        u_xlat5.x = dot(u_xlat4.xyz, u_xlat5.xyz);
        u_xlat0.x = u_xlat5.x / u_xlat0.x;
        u_xlat28 = (-u_xlat28) + 1.0;
        u_xlat5.x = u_xlat28 * 5.25 + -6.80000019;
        u_xlat5.x = u_xlat28 * u_xlat5.x + 3.82999992;
        u_xlat5.x = u_xlat28 * u_xlat5.x + 0.458999991;
        u_xlat28 = u_xlat28 * u_xlat5.x + -0.00286999997;
        u_xlat28 = u_xlat28 * 1.44269502;
        u_xlat28 = exp2(u_xlat28);
        u_xlat0.x = (-u_xlat0.x) + 1.0;
        u_xlat5.x = u_xlat0.x * 5.25 + -6.80000019;
        u_xlat5.x = u_xlat0.x * u_xlat5.x + 3.82999992;
        u_xlat5.x = u_xlat0.x * u_xlat5.x + 0.458999991;
        u_xlat0.x = u_xlat0.x * u_xlat5.x + -0.00286999997;
        u_xlat0.x = u_xlat0.x * 1.44269502;
        u_xlat0.x = exp2(u_xlat0.x);
        u_xlat0.x = u_xlat0.x * 0.25;
        u_xlat0.x = u_xlat28 * 0.25 + (-u_xlat0.x);
        u_xlat0.x = u_xlat26 * u_xlat0.x + u_xlat0.y;
        u_xlat0.x = max(u_xlat0.x, 0.0);
        u_xlat0.x = min(u_xlat0.x, 50.0);
        u_xlat5.xyz = u_xlat6.xyz * (-u_xlat0.xxx);
        u_xlat5.xyz = u_xlat5.xyz * float3(1.44269502,1.44269502,1.44269502);
        u_xlat5.xyz = exp2(u_xlat5.xyz);
        u_xlat0.x = u_xlat0.z * u_xlat26;
        u_xlat0.xyz = u_xlat0.xxx * u_xlat5.xyz;
        u_xlat0.xyz = u_xlat7.xyz * (float3)(u_xlat24) + u_xlat0.xyz;
        u_xlat5.xyz = u_xlat2.xyz * u_xlat16_3.xxx;
        u_xlat5.xyz = u_xlat0.xyz * u_xlat5.xyz;
        u_xlat0.xyz = u_xlat0.xyz * float3(0.0199999996,0.0199999996,0.0199999996);
        u_xlat16_5.xyz = u_xlat5.xyz;
        u_xlat16_0.xyz = u_xlat0.xyz;
    } else {
        u_xlat26 = min(u_xlat4.y, -0.00100000005);
        u_xlat26 = -9.99999975e-05 / u_xlat26;
        u_xlat6.xyz = (float3)(u_xlat26) * u_xlat4.xyz + float3(0.0,1.00010002,0.0);
        u_xlat28 = dot((-u_xlat4.xyz), u_xlat6.xyz);
        u_xlat6.x = dot(_WorldSpaceLightPos0.xyz, u_xlat6.xyz);
        u_xlat28 = (-u_xlat28) + 1.0;
        u_xlat14.x = u_xlat28 * 5.25 + -6.80000019;
        u_xlat14.x = u_xlat28 * u_xlat14.x + 3.82999992;
        u_xlat14.x = u_xlat28 * u_xlat14.x + 0.458999991;
        u_xlat28 = u_xlat28 * u_xlat14.x + -0.00286999997;
        u_xlat28 = u_xlat28 * 1.44269502;
        u_xlat28 = exp2(u_xlat28);
        u_xlat6.x = (-u_xlat6.x) + 1.0;
        u_xlat14.x = u_xlat6.x * 5.25 + -6.80000019;
        u_xlat14.x = u_xlat6.x * u_xlat14.x + 3.82999992;
        u_xlat14.x = u_xlat6.x * u_xlat14.x + 0.458999991;
        u_xlat6.x = u_xlat6.x * u_xlat14.x + -0.00286999997;
        u_xlat6.x = u_xlat6.x * 1.44269502;
        u_xlat6.x = exp2(u_xlat6.x);
        u_xlat14.xy = (float2)(u_xlat28) * float2(0.25,0.249900013);
        u_xlat28 = u_xlat6.x * 0.25 + u_xlat14.x;
        u_xlat6.xy = (float2)(u_xlat26) * float2(0.5,20.0);
        u_xlat7.xyz = u_xlat4.xyz * u_xlat6.xxx;
        u_xlat7.xyz = u_xlat7.xyz * float3(0.5,0.5,0.5) + float3(0.0,1.00010002,0.0);
        u_xlat26 = dot(u_xlat7.xyz, u_xlat7.xyz);
        u_xlat26 = sqrt(u_xlat26);
        u_xlat26 = (-u_xlat26) + 1.0;
        u_xlat26 = u_xlat26 * 230.831207;
        u_xlat26 = exp2(u_xlat26);
        u_xlat28 = u_xlat26 * u_xlat28 + (-u_xlat14.y);
        u_xlat28 = max(u_xlat28, 0.0);
        u_xlat28 = min(u_xlat28, 50.0);
        u_xlat6.xzw = u_xlat2.xyz * u_xlat16_3.yyy + float3(0.0125663709,0.0125663709,0.0125663709);
        u_xlat6.xzw = (-(float3)(u_xlat28)) * u_xlat6.xzw;
        u_xlat6.xzw = u_xlat6.xzw * float3(1.44269502,1.44269502,1.44269502);
        u_xlat0.xyz = exp2(u_xlat6.xzw);
        u_xlat26 = u_xlat6.y * u_xlat26;
        u_xlat6.xyz = u_xlat0.xyz * (float3)(u_xlat26);
        u_xlat2.xyz = u_xlat2.xyz * u_xlat16_3.xxx + float3(0.0199999996,0.0199999996,0.0199999996);
        u_xlat5.xyz = u_xlat2.xyz * u_xlat6.xyz;
        u_xlat16_5.xyz = u_xlat5.xyz;
        u_xlat16_0.xyz = u_xlat0.xyz;
    }
    u_xlat2.x = u_xlat4.y * -50.0;
    u_xlat16_3.xyz = float3(_GroundColor.x,_GroundColor.y,_GroundColor.z) * u_xlat16_0.xyz + u_xlat16_5.xyz;
    output.world.xyz = u_xlat16_3.xyz * (float3)(_Exposure);
    u_xlat16_3.x = dot(_WorldSpaceLightPos0.xyz, (-u_xlat4.xyz));
    u_xlat16_3.x = u_xlat16_3.x * u_xlat16_3.x;
    u_xlat16_3.x = u_xlat16_3.x * 0.75 + 0.75;
    u_xlat16_3.xyz = u_xlat16_3.xxx * u_xlat16_5.xyz;
    output.mask.xyz = u_xlat16_3.xyz * (float3)(_Exposure);
    output.uv = u_xlat2.x;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
half u_xlat16_0;
half3 u_xlat16_1;

    u_xlat16_0 = input.uv;
    u_xlat16_0 = clamp(u_xlat16_0, 0.0, 1.0);
    u_xlat16_1.xyz = input.world.xyz + (-input.mask.xyz);
    result.xyz = (float3)(u_xlat16_0) * u_xlat16_1.xyz + input.mask.xyz;
    result.w = 1.0;
    return result;

}
#elif !defined(_SUNDISK_HIGH_QUALITY) && !defined(_SUNDISK_NONE) && defined(_SUNDISK_SIMPLE)
struct Input { float4 vertex:POSITION; };
struct Varying { float4 position:SV_POSITION; float3 uv:TEXCOORD0; float3 world:TEXCOORD1; float3 mask:TEXCOORD2; float3 uv3:TEXCOORD3; };

half _AtmosphereThickness;
half _Exposure;
half _SunSize;
half3 _GroundColor;
half3 _SkyTint;
half4 _LightColor0;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
half3 u_xlat16_0;
bool u_xlatb0;
float4 u_xlat1;
half4 u_xlat16_1;
float4 u_xlat2;
half3 u_xlat16_3;
float3 u_xlat4;
float3 u_xlat5;
half3 u_xlat16_5;
float4 u_xlat6;
float3 u_xlat7;
float u_xlat8;
half3 u_xlat16_11;
float2 u_xlat14;
float u_xlat16;
float u_xlat24;
float u_xlat26;
float u_xlat28;
float u_xlat29;

    u_xlat0 = input.vertex.yyyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]);
    u_xlat0 = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]) * input.vertex.xxxx + u_xlat0;
    u_xlat0 = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]) * input.vertex.zzzz + u_xlat0;
    u_xlat1 = u_xlat0 + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]);
    u_xlat2 = u_xlat1.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat2 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat1.xxxx + u_xlat2;
    u_xlat2 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat1.zzzz + u_xlat2;
    output.position = float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]) * u_xlat1.wwww + u_xlat2;
    u_xlat16_1 = log2(float4(_SkyTint.x,_SkyTint.y,_SkyTint.z,_AtmosphereThickness));
    u_xlat16_1 = u_xlat16_1 * float4(0.454545468,0.454545468,0.454545468,2.5);
    u_xlat16_1 = exp2(u_xlat16_1);
    u_xlat2.xyz = (-u_xlat16_1.xyz) + float3(1.0,1.0,1.0);
    u_xlat2.xyz = u_xlat2.xyz * float3(0.300000012,0.300000042,0.300000012) + float3(0.5,0.419999987,0.324999988);
    u_xlat2.xyz = u_xlat2.xyz * u_xlat2.xyz;
    u_xlat2.xyz = u_xlat2.xyz * u_xlat2.xyz;
    u_xlat2.xyz = float3(1.0,1.0,1.0) / u_xlat2.xyz;
    u_xlat16_3.xy = u_xlat16_1.ww * float2(0.049999997,0.0314159282);
    u_xlat24 = dot(u_xlat0.xyz, u_xlat0.xyz);
    u_xlat24 = rsqrt(u_xlat24);
    u_xlat4.xyz = (float3)(u_xlat24) * u_xlat0.xyz;
    u_xlatb0 = u_xlat4.y>=0.0;
    if(u_xlatb0){
        u_xlat0.x = u_xlat4.y * u_xlat4.y + 0.0506249666;
        u_xlat0.x = sqrt(u_xlat0.x);
        u_xlat0.x = (-u_xlat0.y) * u_xlat24 + u_xlat0.x;
        u_xlat8 = (-u_xlat0.y) * u_xlat24 + 1.0;
        u_xlat16 = u_xlat8 * 5.25 + -6.80000019;
        u_xlat16 = u_xlat8 * u_xlat16 + 3.82999992;
        u_xlat16 = u_xlat8 * u_xlat16 + 0.458999991;
        u_xlat8 = u_xlat8 * u_xlat16 + -0.00286999997;
        u_xlat8 = u_xlat8 * 1.44269502;
        u_xlat0.y = exp2(u_xlat8);
        u_xlat0.xyz = u_xlat0.xyx * float3(0.5,0.246031836,20.0);
        u_xlat5.xyz = u_xlat0.xxx * u_xlat4.xyz;
        u_xlat5.xyz = u_xlat5.xyz * float3(0.5,0.5,0.5) + float3(0.0,1.00010002,0.0);
        u_xlat24 = dot(u_xlat5.xyz, u_xlat5.xyz);
        u_xlat24 = sqrt(u_xlat24);
        u_xlat26 = (-u_xlat24) + 1.0;
        u_xlat26 = u_xlat26 * 230.831207;
        u_xlat26 = exp2(u_xlat26);
        u_xlat28 = dot(_WorldSpaceLightPos0.xyz, u_xlat5.xyz);
        u_xlat28 = u_xlat28 / u_xlat24;
        u_xlat29 = dot(u_xlat4.xyz, u_xlat5.xyz);
        u_xlat24 = u_xlat29 / u_xlat24;
        u_xlat28 = (-u_xlat28) + 1.0;
        u_xlat29 = u_xlat28 * 5.25 + -6.80000019;
        u_xlat29 = u_xlat28 * u_xlat29 + 3.82999992;
        u_xlat29 = u_xlat28 * u_xlat29 + 0.458999991;
        u_xlat28 = u_xlat28 * u_xlat29 + -0.00286999997;
        u_xlat28 = u_xlat28 * 1.44269502;
        u_xlat28 = exp2(u_xlat28);
        u_xlat24 = (-u_xlat24) + 1.0;
        u_xlat29 = u_xlat24 * 5.25 + -6.80000019;
        u_xlat29 = u_xlat24 * u_xlat29 + 3.82999992;
        u_xlat29 = u_xlat24 * u_xlat29 + 0.458999991;
        u_xlat24 = u_xlat24 * u_xlat29 + -0.00286999997;
        u_xlat24 = u_xlat24 * 1.44269502;
        u_xlat24 = exp2(u_xlat24);
        u_xlat24 = u_xlat24 * 0.25;
        u_xlat24 = u_xlat28 * 0.25 + (-u_xlat24);
        u_xlat24 = u_xlat26 * u_xlat24 + u_xlat0.y;
        u_xlat24 = max(u_xlat24, 0.0);
        u_xlat24 = min(u_xlat24, 50.0);
        u_xlat6.xyz = u_xlat2.xyz * u_xlat16_3.yyy + float3(0.0125663709,0.0125663709,0.0125663709);
        u_xlat7.xyz = (-(float3)(u_xlat24)) * u_xlat6.xyz;
        u_xlat7.xyz = u_xlat7.xyz * float3(1.44269502,1.44269502,1.44269502);
        u_xlat7.xyz = exp2(u_xlat7.xyz);
        u_xlat24 = u_xlat0.z * u_xlat26;
        u_xlat5.xyz = u_xlat4.xyz * u_xlat0.xxx + u_xlat5.xyz;
        u_xlat0.x = dot(u_xlat5.xyz, u_xlat5.xyz);
        u_xlat0.x = sqrt(u_xlat0.x);
        u_xlat26 = (-u_xlat0.x) + 1.0;
        u_xlat26 = u_xlat26 * 230.831207;
        u_xlat26 = exp2(u_xlat26);
        u_xlat28 = dot(_WorldSpaceLightPos0.xyz, u_xlat5.xyz);
        u_xlat28 = u_xlat28 / u_xlat0.x;
        u_xlat5.x = dot(u_xlat4.xyz, u_xlat5.xyz);
        u_xlat0.x = u_xlat5.x / u_xlat0.x;
        u_xlat28 = (-u_xlat28) + 1.0;
        u_xlat5.x = u_xlat28 * 5.25 + -6.80000019;
        u_xlat5.x = u_xlat28 * u_xlat5.x + 3.82999992;
        u_xlat5.x = u_xlat28 * u_xlat5.x + 0.458999991;
        u_xlat28 = u_xlat28 * u_xlat5.x + -0.00286999997;
        u_xlat28 = u_xlat28 * 1.44269502;
        u_xlat28 = exp2(u_xlat28);
        u_xlat0.x = (-u_xlat0.x) + 1.0;
        u_xlat5.x = u_xlat0.x * 5.25 + -6.80000019;
        u_xlat5.x = u_xlat0.x * u_xlat5.x + 3.82999992;
        u_xlat5.x = u_xlat0.x * u_xlat5.x + 0.458999991;
        u_xlat0.x = u_xlat0.x * u_xlat5.x + -0.00286999997;
        u_xlat0.x = u_xlat0.x * 1.44269502;
        u_xlat0.x = exp2(u_xlat0.x);
        u_xlat0.x = u_xlat0.x * 0.25;
        u_xlat0.x = u_xlat28 * 0.25 + (-u_xlat0.x);
        u_xlat0.x = u_xlat26 * u_xlat0.x + u_xlat0.y;
        u_xlat0.x = max(u_xlat0.x, 0.0);
        u_xlat0.x = min(u_xlat0.x, 50.0);
        u_xlat5.xyz = u_xlat6.xyz * (-u_xlat0.xxx);
        u_xlat5.xyz = u_xlat5.xyz * float3(1.44269502,1.44269502,1.44269502);
        u_xlat5.xyz = exp2(u_xlat5.xyz);
        u_xlat0.x = u_xlat0.z * u_xlat26;
        u_xlat0.xyz = u_xlat0.xxx * u_xlat5.xyz;
        u_xlat0.xyz = u_xlat7.xyz * (float3)(u_xlat24) + u_xlat0.xyz;
        u_xlat5.xyz = u_xlat2.xyz * u_xlat16_3.xxx;
        u_xlat5.xyz = u_xlat0.xyz * u_xlat5.xyz;
        u_xlat0.xyz = u_xlat0.xyz * float3(0.0199999996,0.0199999996,0.0199999996);
        u_xlat16_5.xyz = u_xlat5.xyz;
        u_xlat16_0.xyz = u_xlat0.xyz;
    } else {
        u_xlat26 = min(u_xlat4.y, -0.00100000005);
        u_xlat26 = -9.99999975e-05 / u_xlat26;
        u_xlat6.xyz = (float3)(u_xlat26) * u_xlat4.xyz + float3(0.0,1.00010002,0.0);
        u_xlat28 = dot((-u_xlat4.xyz), u_xlat6.xyz);
        u_xlat6.x = dot(_WorldSpaceLightPos0.xyz, u_xlat6.xyz);
        u_xlat28 = (-u_xlat28) + 1.0;
        u_xlat14.x = u_xlat28 * 5.25 + -6.80000019;
        u_xlat14.x = u_xlat28 * u_xlat14.x + 3.82999992;
        u_xlat14.x = u_xlat28 * u_xlat14.x + 0.458999991;
        u_xlat28 = u_xlat28 * u_xlat14.x + -0.00286999997;
        u_xlat28 = u_xlat28 * 1.44269502;
        u_xlat28 = exp2(u_xlat28);
        u_xlat6.x = (-u_xlat6.x) + 1.0;
        u_xlat14.x = u_xlat6.x * 5.25 + -6.80000019;
        u_xlat14.x = u_xlat6.x * u_xlat14.x + 3.82999992;
        u_xlat14.x = u_xlat6.x * u_xlat14.x + 0.458999991;
        u_xlat6.x = u_xlat6.x * u_xlat14.x + -0.00286999997;
        u_xlat6.x = u_xlat6.x * 1.44269502;
        u_xlat6.x = exp2(u_xlat6.x);
        u_xlat14.xy = (float2)(u_xlat28) * float2(0.25,0.249900013);
        u_xlat28 = u_xlat6.x * 0.25 + u_xlat14.x;
        u_xlat6.xy = (float2)(u_xlat26) * float2(0.5,20.0);
        u_xlat7.xyz = u_xlat4.xyz * u_xlat6.xxx;
        u_xlat7.xyz = u_xlat7.xyz * float3(0.5,0.5,0.5) + float3(0.0,1.00010002,0.0);
        u_xlat26 = dot(u_xlat7.xyz, u_xlat7.xyz);
        u_xlat26 = sqrt(u_xlat26);
        u_xlat26 = (-u_xlat26) + 1.0;
        u_xlat26 = u_xlat26 * 230.831207;
        u_xlat26 = exp2(u_xlat26);
        u_xlat28 = u_xlat26 * u_xlat28 + (-u_xlat14.y);
        u_xlat28 = max(u_xlat28, 0.0);
        u_xlat28 = min(u_xlat28, 50.0);
        u_xlat6.xzw = u_xlat2.xyz * u_xlat16_3.yyy + float3(0.0125663709,0.0125663709,0.0125663709);
        u_xlat6.xzw = (-(float3)(u_xlat28)) * u_xlat6.xzw;
        u_xlat6.xzw = u_xlat6.xzw * float3(1.44269502,1.44269502,1.44269502);
        u_xlat0.xyz = exp2(u_xlat6.xzw);
        u_xlat26 = u_xlat6.y * u_xlat26;
        u_xlat6.xyz = u_xlat0.xyz * (float3)(u_xlat26);
        u_xlat2.xyz = u_xlat2.xyz * u_xlat16_3.xxx + float3(0.0199999996,0.0199999996,0.0199999996);
        u_xlat5.xyz = u_xlat2.xyz * u_xlat6.xyz;
        u_xlat16_5.xyz = u_xlat5.xyz;
        u_xlat16_0.xyz = u_xlat0.xyz;
    }
    u_xlat16_3.xyz = float3(_GroundColor.x,_GroundColor.y,_GroundColor.z) * u_xlat16_0.xyz + u_xlat16_5.xyz;
    output.world.xyz = u_xlat16_3.xyz * (float3)(_Exposure);
    u_xlat16_3.x = dot(_WorldSpaceLightPos0.xyz, (-u_xlat4.xyz));
    u_xlat16_3.x = u_xlat16_3.x * u_xlat16_3.x;
    u_xlat16_3.x = u_xlat16_3.x * 0.75 + 0.75;
    u_xlat16_3.xyz = u_xlat16_3.xxx * u_xlat16_5.xyz;
    output.mask.xyz = u_xlat16_3.xyz * (float3)(_Exposure);
    u_xlat16_3.x = dot(_LightColor0.xyz, _LightColor0.xyz);
    u_xlat16_3.x = sqrt(u_xlat16_3.x);
    u_xlat16_3.x = max(u_xlat16_3.x, 0.25);
    u_xlat16_3.x = min(u_xlat16_3.x, 1.0);
    u_xlat16_11.xyz = u_xlat16_0.xyz * float3(8000.0,8000.0,8000.0);
    u_xlat16_11.xyz = clamp(u_xlat16_11.xyz, 0.0, 1.0);
    u_xlat16_11.xyz = u_xlat16_11.xyz * _LightColor0.xyz;
    u_xlat16_11.xyz = u_xlat16_11.xyz * float3(27.0,27.0,27.0);
    output.uv3.xyz = u_xlat16_11.xyz / u_xlat16_3.xxx;
    output.uv.xyz = (-u_xlat4.xyz);
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
half3 u_xlat16_0;
half3 u_xlat16_1;
bool u_xlatb2;
half3 u_xlat16_3;

    u_xlat16_0.xyz = input.uv.xyz + _WorldSpaceLightPos0.xyz;
    u_xlat16_0.x = dot(u_xlat16_0.xyz, u_xlat16_0.xyz);
    u_xlat16_0.x = sqrt(u_xlat16_0.x);
    u_xlat16_3.x = float(1.0) / _SunSize;
    u_xlat16_0.x = u_xlat16_3.x * u_xlat16_0.x;
    u_xlat16_0.x = clamp(u_xlat16_0.x, 0.0, 1.0);
    u_xlat16_3.x = u_xlat16_0.x * -2.0 + 3.0;
    u_xlat16_0.x = u_xlat16_0.x * u_xlat16_0.x;
    u_xlat16_0.x = (-u_xlat16_3.x) * u_xlat16_0.x + 1.0;
    u_xlat16_0.x = u_xlat16_0.x * u_xlat16_0.x;
    u_xlat16_3.x = input.uv.y * 50.0;
    u_xlat16_3.x = clamp(u_xlat16_3.x, 0.0, 1.0);
    u_xlat16_1.xyz = input.world.xyz + (-input.mask.xyz);
    u_xlat16_3.xyz = u_xlat16_3.xxx * u_xlat16_1.xyz + input.mask.xyz;
    u_xlat16_1.xyz = input.uv3.xyz * u_xlat16_0.xxx + u_xlat16_3.xyz;
    u_xlatb2 = input.uv.y<0.0;
    result.xyz = (bool(u_xlatb2)) ? u_xlat16_1.xyz : u_xlat16_3.xyz;
    result.w = 1.0;
    return result;

}
#elif defined(_SUNDISK_HIGH_QUALITY) && !defined(_SUNDISK_NONE) && !defined(_SUNDISK_SIMPLE)
struct Input { float4 vertex:POSITION; };
struct Varying { float4 position:SV_POSITION; float3 uv:TEXCOORD0; float3 world:TEXCOORD1; float3 mask:TEXCOORD2; float3 uv3:TEXCOORD3; };

half _AtmosphereThickness;
half _Exposure;
half _SunSize;
half _SunSizeConvergence;
half3 _GroundColor;
half3 _SkyTint;
half4 _LightColor0;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
half3 u_xlat16_0;
bool u_xlatb0;
float4 u_xlat1;
half4 u_xlat16_1;
float4 u_xlat2;
half3 u_xlat16_3;
float3 u_xlat4;
float3 u_xlat5;
half3 u_xlat16_5;
float4 u_xlat6;
float3 u_xlat7;
float u_xlat8;
half3 u_xlat16_11;
float3 u_xlat14;
float u_xlat16;
float u_xlat22;
float u_xlat24;
float u_xlat26;
float u_xlat28;
float u_xlat29;

    u_xlat0 = input.vertex.yyyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]);
    u_xlat0 = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]) * input.vertex.xxxx + u_xlat0;
    u_xlat0 = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]) * input.vertex.zzzz + u_xlat0;
    u_xlat1 = u_xlat0 + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]);
    u_xlat2 = u_xlat1.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat2 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat1.xxxx + u_xlat2;
    u_xlat2 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat1.zzzz + u_xlat2;
    output.position = float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]) * u_xlat1.wwww + u_xlat2;
    u_xlat16_1 = log2(float4(_SkyTint.x,_SkyTint.y,_SkyTint.z,_AtmosphereThickness));
    u_xlat16_1 = u_xlat16_1 * float4(0.454545468,0.454545468,0.454545468,2.5);
    u_xlat16_1 = exp2(u_xlat16_1);
    u_xlat2.xyz = (-u_xlat16_1.xyz) + float3(1.0,1.0,1.0);
    u_xlat2.xyz = u_xlat2.xyz * float3(0.300000012,0.300000042,0.300000012) + float3(0.5,0.419999987,0.324999988);
    u_xlat2.xyz = u_xlat2.xyz * u_xlat2.xyz;
    u_xlat2.xyz = u_xlat2.xyz * u_xlat2.xyz;
    u_xlat2.xyz = float3(1.0,1.0,1.0) / u_xlat2.xyz;
    u_xlat16_3.xy = u_xlat16_1.ww * float2(0.049999997,0.0314159282);
    u_xlat24 = dot(u_xlat0.xyz, u_xlat0.xyz);
    u_xlat24 = rsqrt(u_xlat24);
    u_xlat4.xyz = (float3)(u_xlat24) * u_xlat0.xyz;
    u_xlatb0 = u_xlat4.y>=0.0;
    if(u_xlatb0){
        u_xlat0.x = u_xlat4.y * u_xlat4.y + 0.0506249666;
        u_xlat0.x = sqrt(u_xlat0.x);
        u_xlat0.x = (-u_xlat0.y) * u_xlat24 + u_xlat0.x;
        u_xlat8 = (-u_xlat0.y) * u_xlat24 + 1.0;
        u_xlat16 = u_xlat8 * 5.25 + -6.80000019;
        u_xlat16 = u_xlat8 * u_xlat16 + 3.82999992;
        u_xlat16 = u_xlat8 * u_xlat16 + 0.458999991;
        u_xlat8 = u_xlat8 * u_xlat16 + -0.00286999997;
        u_xlat8 = u_xlat8 * 1.44269502;
        u_xlat0.y = exp2(u_xlat8);
        u_xlat0.xyz = u_xlat0.xyx * float3(0.5,0.246031836,20.0);
        u_xlat5.xyz = u_xlat0.xxx * u_xlat4.xyz;
        u_xlat5.xyz = u_xlat5.xyz * float3(0.5,0.5,0.5) + float3(0.0,1.00010002,0.0);
        u_xlat24 = dot(u_xlat5.xyz, u_xlat5.xyz);
        u_xlat24 = sqrt(u_xlat24);
        u_xlat26 = (-u_xlat24) + 1.0;
        u_xlat26 = u_xlat26 * 230.831207;
        u_xlat26 = exp2(u_xlat26);
        u_xlat28 = dot(_WorldSpaceLightPos0.xyz, u_xlat5.xyz);
        u_xlat28 = u_xlat28 / u_xlat24;
        u_xlat29 = dot(u_xlat4.xyz, u_xlat5.xyz);
        u_xlat24 = u_xlat29 / u_xlat24;
        u_xlat28 = (-u_xlat28) + 1.0;
        u_xlat29 = u_xlat28 * 5.25 + -6.80000019;
        u_xlat29 = u_xlat28 * u_xlat29 + 3.82999992;
        u_xlat29 = u_xlat28 * u_xlat29 + 0.458999991;
        u_xlat28 = u_xlat28 * u_xlat29 + -0.00286999997;
        u_xlat28 = u_xlat28 * 1.44269502;
        u_xlat28 = exp2(u_xlat28);
        u_xlat24 = (-u_xlat24) + 1.0;
        u_xlat29 = u_xlat24 * 5.25 + -6.80000019;
        u_xlat29 = u_xlat24 * u_xlat29 + 3.82999992;
        u_xlat29 = u_xlat24 * u_xlat29 + 0.458999991;
        u_xlat24 = u_xlat24 * u_xlat29 + -0.00286999997;
        u_xlat24 = u_xlat24 * 1.44269502;
        u_xlat24 = exp2(u_xlat24);
        u_xlat24 = u_xlat24 * 0.25;
        u_xlat24 = u_xlat28 * 0.25 + (-u_xlat24);
        u_xlat24 = u_xlat26 * u_xlat24 + u_xlat0.y;
        u_xlat24 = max(u_xlat24, 0.0);
        u_xlat24 = min(u_xlat24, 50.0);
        u_xlat6.xyz = u_xlat2.xyz * u_xlat16_3.yyy + float3(0.0125663709,0.0125663709,0.0125663709);
        u_xlat7.xyz = (-(float3)(u_xlat24)) * u_xlat6.xyz;
        u_xlat7.xyz = u_xlat7.xyz * float3(1.44269502,1.44269502,1.44269502);
        u_xlat7.xyz = exp2(u_xlat7.xyz);
        u_xlat24 = u_xlat0.z * u_xlat26;
        u_xlat5.xyz = u_xlat4.xyz * u_xlat0.xxx + u_xlat5.xyz;
        u_xlat0.x = dot(u_xlat5.xyz, u_xlat5.xyz);
        u_xlat0.x = sqrt(u_xlat0.x);
        u_xlat26 = (-u_xlat0.x) + 1.0;
        u_xlat26 = u_xlat26 * 230.831207;
        u_xlat26 = exp2(u_xlat26);
        u_xlat28 = dot(_WorldSpaceLightPos0.xyz, u_xlat5.xyz);
        u_xlat28 = u_xlat28 / u_xlat0.x;
        u_xlat5.x = dot(u_xlat4.xyz, u_xlat5.xyz);
        u_xlat0.x = u_xlat5.x / u_xlat0.x;
        u_xlat28 = (-u_xlat28) + 1.0;
        u_xlat5.x = u_xlat28 * 5.25 + -6.80000019;
        u_xlat5.x = u_xlat28 * u_xlat5.x + 3.82999992;
        u_xlat5.x = u_xlat28 * u_xlat5.x + 0.458999991;
        u_xlat28 = u_xlat28 * u_xlat5.x + -0.00286999997;
        u_xlat28 = u_xlat28 * 1.44269502;
        u_xlat28 = exp2(u_xlat28);
        u_xlat0.x = (-u_xlat0.x) + 1.0;
        u_xlat5.x = u_xlat0.x * 5.25 + -6.80000019;
        u_xlat5.x = u_xlat0.x * u_xlat5.x + 3.82999992;
        u_xlat5.x = u_xlat0.x * u_xlat5.x + 0.458999991;
        u_xlat0.x = u_xlat0.x * u_xlat5.x + -0.00286999997;
        u_xlat0.x = u_xlat0.x * 1.44269502;
        u_xlat0.x = exp2(u_xlat0.x);
        u_xlat0.x = u_xlat0.x * 0.25;
        u_xlat0.x = u_xlat28 * 0.25 + (-u_xlat0.x);
        u_xlat0.x = u_xlat26 * u_xlat0.x + u_xlat0.y;
        u_xlat0.x = max(u_xlat0.x, 0.0);
        u_xlat0.x = min(u_xlat0.x, 50.0);
        u_xlat5.xyz = u_xlat6.xyz * (-u_xlat0.xxx);
        u_xlat5.xyz = u_xlat5.xyz * float3(1.44269502,1.44269502,1.44269502);
        u_xlat5.xyz = exp2(u_xlat5.xyz);
        u_xlat0.x = u_xlat0.z * u_xlat26;
        u_xlat0.xyz = u_xlat0.xxx * u_xlat5.xyz;
        u_xlat0.xyz = u_xlat7.xyz * (float3)(u_xlat24) + u_xlat0.xyz;
        u_xlat5.xyz = u_xlat2.xyz * u_xlat16_3.xxx;
        u_xlat5.xyz = u_xlat0.xyz * u_xlat5.xyz;
        u_xlat0.xyz = u_xlat0.xyz * float3(0.0199999996,0.0199999996,0.0199999996);
        u_xlat16_5.xyz = u_xlat5.xyz;
        u_xlat16_0.xyz = u_xlat0.xyz;
    } else {
        u_xlat28 = min(u_xlat4.y, -0.00100000005);
        u_xlat28 = -9.99999975e-05 / u_xlat28;
        u_xlat6.xyz = (float3)(u_xlat28) * u_xlat4.xyz + float3(0.0,1.00010002,0.0);
        u_xlat6.w = dot((-u_xlat4.xyz), u_xlat6.xyz);
        u_xlat6.x = dot(_WorldSpaceLightPos0.xyz, u_xlat6.xyz);
        u_xlat6.xy = (-u_xlat6.xw) + float2(1.0,1.0);
        u_xlat22 = u_xlat6.y * 5.25 + -6.80000019;
        u_xlat22 = u_xlat6.y * u_xlat22 + 3.82999992;
        u_xlat22 = u_xlat6.y * u_xlat22 + 0.458999991;
        u_xlat14.x = u_xlat6.y * u_xlat22 + -0.00286999997;
        u_xlat14.x = u_xlat14.x * 1.44269502;
        u_xlat6.y = exp2(u_xlat14.x);
        u_xlat22 = u_xlat6.x * 5.25 + -6.80000019;
        u_xlat22 = u_xlat6.x * u_xlat22 + 3.82999992;
        u_xlat22 = u_xlat6.x * u_xlat22 + 0.458999991;
        u_xlat6.x = u_xlat6.x * u_xlat22 + -0.00286999997;
        u_xlat6.xyz = u_xlat6.xyy * float3(1.44269502,0.25,0.249900013);
        u_xlat6.x = exp2(u_xlat6.x);
        u_xlat6.x = u_xlat6.x * 0.25 + u_xlat6.y;
        u_xlat14.xz = (float2)(u_xlat28) * float2(0.5,20.0);
        u_xlat7.xyz = u_xlat4.xyz * u_xlat14.xxx;
        u_xlat7.xyz = u_xlat7.xyz * float3(0.5,0.5,0.5) + float3(0.0,1.00010002,0.0);
        u_xlat28 = dot(u_xlat7.xyz, u_xlat7.xyz);
        u_xlat28 = sqrt(u_xlat28);
        u_xlat28 = (-u_xlat28) + 1.0;
        u_xlat28 = u_xlat28 * 230.831207;
        u_xlat28 = exp2(u_xlat28);
        u_xlat6.x = u_xlat28 * u_xlat6.x + (-u_xlat6.z);
        u_xlat6.x = max(u_xlat6.x, 0.0);
        u_xlat6.x = min(u_xlat6.x, 50.0);
        u_xlat7.xyz = u_xlat2.xyz * u_xlat16_3.yyy + float3(0.0125663709,0.0125663709,0.0125663709);
        u_xlat6.xyz = (-u_xlat6.xxx) * u_xlat7.xyz;
        u_xlat6.xyz = u_xlat6.xyz * float3(1.44269502,1.44269502,1.44269502);
        u_xlat0.xyz = exp2(u_xlat6.xyz);
        u_xlat28 = u_xlat14.z * u_xlat28;
        u_xlat6.xyz = u_xlat0.xyz * (float3)(u_xlat28);
        u_xlat7.xyz = u_xlat2.xyz * u_xlat16_3.xxx + float3(0.0199999996,0.0199999996,0.0199999996);
        u_xlat5.xyz = u_xlat6.xyz * u_xlat7.xyz;
        u_xlat16_5.xyz = u_xlat5.xyz;
        u_xlat16_0.xyz = u_xlat0.xyz;
    }
    u_xlat16_3.xyz = float3(_GroundColor.x,_GroundColor.y,_GroundColor.z) * u_xlat16_0.xyz + u_xlat16_5.xyz;
    output.world.xyz = u_xlat16_3.xyz * (float3)(_Exposure);
    u_xlat16_3.x = dot(_WorldSpaceLightPos0.xyz, (-u_xlat4.xyz));
    u_xlat16_3.x = u_xlat16_3.x * u_xlat16_3.x;
    u_xlat16_3.x = u_xlat16_3.x * 0.75 + 0.75;
    u_xlat16_3.xyz = u_xlat16_3.xxx * u_xlat16_5.xyz;
    output.mask.xyz = u_xlat16_3.xyz * (float3)(_Exposure);
    u_xlat16_3.x = dot(_LightColor0.xyz, _LightColor0.xyz);
    u_xlat16_3.x = sqrt(u_xlat16_3.x);
    u_xlat16_3.x = max(u_xlat16_3.x, 0.25);
    u_xlat16_3.x = min(u_xlat16_3.x, 1.0);
    u_xlat16_0.xyz = u_xlat16_0.xyz;
    u_xlat16_0.xyz = clamp(u_xlat16_0.xyz, 0.0, 1.0);
    u_xlat16_11.xyz = u_xlat16_0.xyz * _LightColor0.xyz;
    u_xlat16_11.xyz = u_xlat16_11.xyz * float3(15.0,15.0,15.0);
    output.uv3.xyz = u_xlat16_11.xyz / u_xlat16_3.xxx;
    output.uv.xyz = (-u_xlat4.xyz);
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
half2 u_xlat16_0;
float3 u_xlat1;
bool u_xlatb1;
half3 u_xlat16_2;
half3 u_xlat16_3;
half u_xlat16_6;

    u_xlat16_0.x = log2(_SunSize);
    u_xlat16_0.x = u_xlat16_0.x * 0.649999976;
    u_xlat16_0.x = exp2(u_xlat16_0.x);
    u_xlat1.x = dot(input.uv.xyz, input.uv.xyz);
    u_xlat1.x = rsqrt(u_xlat1.x);
    u_xlat1.xyz = u_xlat1.xxx * input.uv.xyz;
    u_xlat16_3.x = dot(_WorldSpaceLightPos0.xyz, (-u_xlat1.xyz));
    u_xlat16_3.x = clamp(u_xlat16_3.x, 0.0, 1.0);
    u_xlat16_3.x = log2(u_xlat16_3.x);
    u_xlat16_3.x = u_xlat16_3.x * _SunSizeConvergence;
    u_xlat16_3.x = exp2(u_xlat16_3.x);
    u_xlat16_6 = (-u_xlat16_3.x) * 1.98000002 + 1.98010004;
    u_xlat16_0.y = u_xlat16_3.x * u_xlat16_3.x + 1.0;
    u_xlat16_0.xy = u_xlat16_0.xy * float2(10.0,0.0100164423);
    u_xlat16_6 = log2(u_xlat16_6);
    u_xlat16_0.x = u_xlat16_6 * u_xlat16_0.x;
    u_xlat16_0.x = exp2(u_xlat16_0.x);
    u_xlat16_0.x = max(u_xlat16_0.x, 9.99999975e-05);
    u_xlat16_0.x = u_xlat16_0.y / u_xlat16_0.x;
    u_xlat16_3.x = u_xlat1.y * 50.0;
    u_xlat16_3.x = clamp(u_xlat16_3.x, 0.0, 1.0);
    u_xlatb1 = u_xlat1.y<0.0;
    u_xlat16_2.xyz = input.world.xyz + (-input.mask.xyz);
    u_xlat16_3.xyz = u_xlat16_3.xxx * u_xlat16_2.xyz + input.mask.xyz;
    u_xlat16_2.xyz = input.uv3.xyz * u_xlat16_0.xxx + u_xlat16_3.xyz;
    result.xyz = (bool(u_xlatb1)) ? u_xlat16_2.xyz : u_xlat16_3.xyz;
    result.w = 1.0;
    return result;

}
#endif
ENDCG
}
}
Fallback Off
}
