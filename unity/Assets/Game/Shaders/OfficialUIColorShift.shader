// Current UI/ColorShift Windows conversion: 911_156995.
Shader "Zjcs/Official/UI/ColorShift" {
Properties {

_MainTex ("Sprite Texture", 2D) = "white" { }

_Color ("Tint", Color) = (1,1,1,1)

_StencilComp ("Stencil Comparison", Float) = 8.0

_Stencil ("Stencil ID", Float) = 0.0

_StencilOp ("Stencil Operation", Float) = 0.0

_StencilWriteMask ("Stencil Write Mask", Float) = 255.0

_StencilReadMask ("Stencil Read Mask", Float) = 255.0

_ColorMask ("Color Mask", Float) = 15.0

[Toggle(UNITY_UI_ALPHACLIP)] _UseUIAlphaClip ("Use Alpha Clip", Float) = 0.0

}
SubShader {
LOD 0
Tags { "CanUseSpriteAtlas"="true" "IGNOREPROJECTOR"="true" "PreviewType"="Plane" "QUEUE"="Transparent" "RenderType"="Transparent" }
Pass {
Name "Default"
Tags { "CanUseSpriteAtlas"="true" "IGNOREPROJECTOR"="true" "PreviewType"="Plane" "QUEUE"="Transparent" "RenderType"="Transparent" }
Cull Off
ZWrite Off
ZTest [unity_GUIZTestMode]
Blend One OneMinusSrcAlpha, One OneMinusSrcAlpha
BlendOp Add, Add
ColorMask [_ColorMask]
Stencil { Ref [_Stencil] ReadMask [_StencilReadMask] WriteMask [_StencilWriteMask] Comp [_StencilComp] Pass [_StencilOp] Fail Keep ZFail Keep }
AlphaToMask Off
CGPROGRAM
#pragma target 4.5
#pragma vertex vert
#pragma fragment frag
#pragma multi_compile_local __ UNITY_UI_ALPHACLIP
#pragma multi_compile_local __ UNITY_UI_CLIP_RECT
#include "UnityCG.cginc"
#if !defined(UNITY_UI_ALPHACLIP) && !defined(UNITY_UI_CLIP_RECT)
struct Input { float4 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float4 world:TEXCOORD1; float4 mask:TEXCOORD2; };

float Epsilon;
float _UIMaskSoftnessX;
float _UIMaskSoftnessY;
float4 _ClipRect;
float4 _MainTex_ST;
half4 _Color;
half4 _TextureSampleAdd;
int _UIVertexColorAlwaysGammaSpace;
sampler2D _MainTex;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
bool3 u_xlatb0;
float4 u_xlat1;
half3 u_xlat16_2;
half3 u_xlat16_3;

    u_xlat0 = input.vertex.yyyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]);
    u_xlat0 = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]) * input.vertex.xxxx + u_xlat0;
    u_xlat0 = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]) * input.vertex.zzzz + u_xlat0;
    u_xlat0 = u_xlat0 + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]);
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    u_xlat0 = float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]) * u_xlat0.wwww + u_xlat1;
    output.position = u_xlat0;
    u_xlat16_2.xyz = input.color.xyz * float3(0.265884995,0.265884995,0.265884995) + float3(0.736584008,0.736584008,0.736584008);
    u_xlat16_2.xyz = input.color.xyz * u_xlat16_2.xyz + float3(-0.00980184041,-0.00980184041,-0.00980184041);
    u_xlat16_2.xyz = input.color.xyz * u_xlat16_2.xyz + float3(0.00319697009,0.00319697009,0.00319697009);
    u_xlat16_3.xyz = input.color.xyz * float3(0.0849710032,0.0849710032,0.0849710032) + float3(-0.000163029006,-0.000163029006,-0.000163029006);
    u_xlatb0.xyz = (input.color.xyzx < float4(0.0725490004,0.0725490004,0.0725490004,0.0)).xyz;
    {
        float3 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb0.x) ? u_xlat16_3.x : u_xlat16_2.x;
        hlslcc_movcTemp.y = (u_xlatb0.y) ? u_xlat16_3.y : u_xlat16_2.y;
        hlslcc_movcTemp.z = (u_xlatb0.z) ? u_xlat16_3.z : u_xlat16_2.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlat1.xyz = (int(_UIVertexColorAlwaysGammaSpace) != 0) ? u_xlat16_2.xyz : input.color.xyz;
    u_xlat1.w = input.color.w;
    u_xlat1 = u_xlat1 * _Color;
    u_xlat16_2.xyz = max(u_xlat1.xyz, float3(0.0,0.0,0.0));
    u_xlat0.xyz = log2(u_xlat16_2.xyz);
    u_xlat0.xyz = u_xlat0.xyz * float3(0.416666657,0.416666657,0.416666657);
    u_xlat0.xyz = exp2(u_xlat0.xyz);
    u_xlat0.xyz = u_xlat0.xyz * float3(1.05499995,1.05499995,1.05499995) + float3(-0.0549999997,-0.0549999997,-0.0549999997);
    u_xlat1.xyz = max(u_xlat0.xyz, float3(0.0,0.0,0.0));
    output.color = u_xlat1;
    output.uv.xy = input.uv.xy * _MainTex_ST.xy + _MainTex_ST.zw;
    output.world = input.vertex;
    u_xlat0.xy = _ScreenParams.yy * float4(UNITY_MATRIX_P[0][1],UNITY_MATRIX_P[1][1],UNITY_MATRIX_P[2][1],UNITY_MATRIX_P[3][1]).xy;
    u_xlat0.xy = float4(UNITY_MATRIX_P[0][0],UNITY_MATRIX_P[1][0],UNITY_MATRIX_P[2][0],UNITY_MATRIX_P[3][0]).xy * _ScreenParams.xx + u_xlat0.xy;
    u_xlat0.xy = u_xlat0.ww / abs(u_xlat0.xy);
    u_xlat0.xy = float2(_UIMaskSoftnessX,_UIMaskSoftnessY) * float2(0.25,0.25) + abs(u_xlat0.xy);
    output.mask.zw = float2(0.25,0.25) / u_xlat0.xy;
    u_xlat0 = max(_ClipRect, float4(-2e+10,-2e+10,-2e+10,-2e+10));
    u_xlat0 = min(u_xlat0, float4(2e+10,2e+10,2e+10,2e+10));
    u_xlat0.xy = input.vertex.xy * float2(2.0,2.0) + (-u_xlat0.xy);
    output.mask.xy = (-u_xlat0.zw) + u_xlat0.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float4 u_xlat0;
float4 u_xlat1;
bool2 u_xlatb1;
float4 u_xlat2;
half4 u_xlat16_2;
bool3 u_xlatb2;
float u_xlat3;
bool u_xlatb3;
half2 u_xlat16_4;
half2 u_xlat16_5;
float u_xlat6;
float u_xlat8;
bool u_xlatb8;
float u_xlat12;
float u_xlat13;
half2 u_xlat16_16;
float u_xlat18;

    u_xlat0.z = float(-1.0);
    u_xlat0.w = float(0.666666687);
    u_xlat1.z = float(1.0);
    u_xlat1.w = float(-1.0);
    u_xlat16_2 = tex2D(_MainTex, input.uv.xy);
    u_xlat2 = u_xlat16_2 + _TextureSampleAdd;
    u_xlatb3 = u_xlat2.y>=u_xlat2.z;
    u_xlat3 = u_xlatb3 ? 1.0 : float(0.0);
    u_xlat0.xy = u_xlat2.zy;
    u_xlat1.xy = (-u_xlat0.xy) + u_xlat2.yz;
    u_xlat0 = (float4)(u_xlat3) * u_xlat1.xywz + u_xlat0.xywz;
    u_xlat1.z = u_xlat0.w;
    u_xlatb8 = u_xlat2.x>=u_xlat0.x;
    u_xlat8 = u_xlatb8 ? 1.0 : float(0.0);
    u_xlat0.w = u_xlat2.x;
    u_xlat1.xyw = u_xlat0.wyx;
    u_xlat1 = (-u_xlat0) + u_xlat1;
    u_xlat0 = (float4)(u_xlat8) * u_xlat1 + u_xlat0;
    u_xlat1.x = (-u_xlat0.y) + u_xlat0.w;
    u_xlat6 = min(u_xlat0.y, u_xlat0.w);
    u_xlat6 = (-u_xlat6) + u_xlat0.x;
    u_xlat18 = u_xlat6 * 6.0 + Epsilon;
    u_xlat18 = u_xlat1.x / u_xlat18;
    u_xlat12 = u_xlat0.z + u_xlat18;
    u_xlat1.y = (-u_xlat6) * 0.5 + u_xlat0.x;
    u_xlat16_4.x = input.color.x + -0.5;
    u_xlat16_4.x = abs(u_xlat12) + u_xlat16_4.x;
    u_xlat0.x = frac(u_xlat16_4.x);
    u_xlat0.xzw = u_xlat0.xxx * float3(6.0,6.0,6.0) + float3(0.0,4.0,2.0);
    u_xlat0.xzw = u_xlat0.xzw * float3(0.166666672,0.166666672,0.166666672);
    u_xlatb2.xyz = (u_xlat0.xzwx >= (-u_xlat0.xzwx)).xyz;
    u_xlat0.xzw = frac(u_xlat0.xzw);
    {
        float4 hlslcc_movcTemp = u_xlat0;
        hlslcc_movcTemp.x = (u_xlatb2.x) ? u_xlat0.x : (-u_xlat0.x);
        hlslcc_movcTemp.z = (u_xlatb2.y) ? u_xlat0.z : (-u_xlat0.z);
        hlslcc_movcTemp.w = (u_xlatb2.z) ? u_xlat0.w : (-u_xlat0.w);
        u_xlat0 = hlslcc_movcTemp;
    }
    u_xlat0.xzw = u_xlat0.xzw * float3(6.0,6.0,6.0) + float3(-3.0,-3.0,-3.0);
    u_xlat0.xzw = abs(u_xlat0.xzw) + float3(-1.0,-1.0,-1.0);
    u_xlat0.xzw = clamp(u_xlat0.xzw, 0.0, 1.0);
    u_xlat0.xzw = u_xlat0.xzw + float3(-0.5,-0.5,-0.5);
    u_xlat13 = u_xlat1.y * 2.0 + -1.0;
    u_xlat13 = -abs(u_xlat13) + Epsilon;
    u_xlat13 = u_xlat13 + 1.0;
    u_xlat1.x = u_xlat6 / u_xlat13;
    u_xlat16_4.xy = (-u_xlat1.xy) + float2(1.0,1.0);
    u_xlat16_16.xy = input.color.yz * float2(2.0,2.0) + float2(-1.0,-1.0);
    u_xlat16_4.xy = u_xlat16_16.xy * u_xlat16_4.xy + u_xlat1.xy;
    u_xlat16_5.xy = u_xlat16_16.xy * u_xlat1.xy + u_xlat1.xy;
    u_xlatb1.xy = (float4(0.0,0.0,0.0,0.0) < u_xlat16_16.xyxx).xy;
    u_xlat1.x = (u_xlatb1.x) ? u_xlat16_4.x : u_xlat16_5.x;
    u_xlat1.y = (u_xlatb1.y) ? u_xlat16_4.y : u_xlat16_5.y;
    u_xlat1.xy = clamp(u_xlat1.xy, 0.0, 1.0);
    u_xlat0.xyz = u_xlat0.xzw * u_xlat1.xxx;
    u_xlat18 = u_xlat1.y * 2.0 + -1.0;
    u_xlat18 = -abs(u_xlat18) + 1.0;
    u_xlat0.xyz = u_xlat0.xyz * (float3)(u_xlat18) + u_xlat1.yyy;
    u_xlat16_4.x = input.color.w * 255.0;
    u_xlat16_4.x = round(u_xlat16_4.x);
    u_xlat16_4.x = u_xlat16_4.x * 0.00392156886;
    u_xlat16_4.x = u_xlat2.w * u_xlat16_4.x;
    result.xyz = u_xlat0.xyz * u_xlat16_4.xxx;
    result.w = u_xlat16_4.x;
    return result;

}
#elif defined(UNITY_UI_ALPHACLIP) && !defined(UNITY_UI_CLIP_RECT)
struct Input { float4 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float4 world:TEXCOORD1; float4 mask:TEXCOORD2; };

float Epsilon;
float _UIMaskSoftnessX;
float _UIMaskSoftnessY;
float4 _ClipRect;
float4 _MainTex_ST;
half4 _Color;
half4 _TextureSampleAdd;
int _UIVertexColorAlwaysGammaSpace;
sampler2D _MainTex;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
bool3 u_xlatb0;
float4 u_xlat1;
half3 u_xlat16_2;
half3 u_xlat16_3;

    u_xlat0 = input.vertex.yyyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]);
    u_xlat0 = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]) * input.vertex.xxxx + u_xlat0;
    u_xlat0 = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]) * input.vertex.zzzz + u_xlat0;
    u_xlat0 = u_xlat0 + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]);
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    u_xlat0 = float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]) * u_xlat0.wwww + u_xlat1;
    output.position = u_xlat0;
    u_xlat16_2.xyz = input.color.xyz * float3(0.265884995,0.265884995,0.265884995) + float3(0.736584008,0.736584008,0.736584008);
    u_xlat16_2.xyz = input.color.xyz * u_xlat16_2.xyz + float3(-0.00980184041,-0.00980184041,-0.00980184041);
    u_xlat16_2.xyz = input.color.xyz * u_xlat16_2.xyz + float3(0.00319697009,0.00319697009,0.00319697009);
    u_xlat16_3.xyz = input.color.xyz * float3(0.0849710032,0.0849710032,0.0849710032) + float3(-0.000163029006,-0.000163029006,-0.000163029006);
    u_xlatb0.xyz = (input.color.xyzx < float4(0.0725490004,0.0725490004,0.0725490004,0.0)).xyz;
    {
        float3 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb0.x) ? u_xlat16_3.x : u_xlat16_2.x;
        hlslcc_movcTemp.y = (u_xlatb0.y) ? u_xlat16_3.y : u_xlat16_2.y;
        hlslcc_movcTemp.z = (u_xlatb0.z) ? u_xlat16_3.z : u_xlat16_2.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlat1.xyz = (int(_UIVertexColorAlwaysGammaSpace) != 0) ? u_xlat16_2.xyz : input.color.xyz;
    u_xlat1.w = input.color.w;
    u_xlat1 = u_xlat1 * _Color;
    u_xlat16_2.xyz = max(u_xlat1.xyz, float3(0.0,0.0,0.0));
    u_xlat0.xyz = log2(u_xlat16_2.xyz);
    u_xlat0.xyz = u_xlat0.xyz * float3(0.416666657,0.416666657,0.416666657);
    u_xlat0.xyz = exp2(u_xlat0.xyz);
    u_xlat0.xyz = u_xlat0.xyz * float3(1.05499995,1.05499995,1.05499995) + float3(-0.0549999997,-0.0549999997,-0.0549999997);
    u_xlat1.xyz = max(u_xlat0.xyz, float3(0.0,0.0,0.0));
    output.color = u_xlat1;
    output.uv.xy = input.uv.xy * _MainTex_ST.xy + _MainTex_ST.zw;
    output.world = input.vertex;
    u_xlat0.xy = _ScreenParams.yy * float4(UNITY_MATRIX_P[0][1],UNITY_MATRIX_P[1][1],UNITY_MATRIX_P[2][1],UNITY_MATRIX_P[3][1]).xy;
    u_xlat0.xy = float4(UNITY_MATRIX_P[0][0],UNITY_MATRIX_P[1][0],UNITY_MATRIX_P[2][0],UNITY_MATRIX_P[3][0]).xy * _ScreenParams.xx + u_xlat0.xy;
    u_xlat0.xy = u_xlat0.ww / abs(u_xlat0.xy);
    u_xlat0.xy = float2(_UIMaskSoftnessX,_UIMaskSoftnessY) * float2(0.25,0.25) + abs(u_xlat0.xy);
    output.mask.zw = float2(0.25,0.25) / u_xlat0.xy;
    u_xlat0 = max(_ClipRect, float4(-2e+10,-2e+10,-2e+10,-2e+10));
    u_xlat0 = min(u_xlat0, float4(2e+10,2e+10,2e+10,2e+10));
    u_xlat0.xy = input.vertex.xy * float2(2.0,2.0) + (-u_xlat0.xy);
    output.mask.xy = (-u_xlat0.zw) + u_xlat0.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
half u_xlat16_0;
float4 u_xlat1;
half4 u_xlat16_1;
float4 u_xlat2;
bool2 u_xlatb2;
float4 u_xlat3;
bool u_xlatb3;
float u_xlat4;
bool u_xlatb4;
half2 u_xlat16_5;
half2 u_xlat16_6;
float u_xlat7;
float u_xlat8;
bool3 u_xlatb8;
half2 u_xlat16_17;
float u_xlat19;

    u_xlat16_0 = input.color.w * 255.0;
    u_xlat16_0 = round(u_xlat16_0);
    u_xlat16_0 = u_xlat16_0 * 0.00392156886;
    u_xlat16_1 = tex2D(_MainTex, input.uv.xy);
    u_xlat1 = u_xlat16_1.yzwx + _TextureSampleAdd.yzwx;
    u_xlat16_6.x = u_xlat16_0 * u_xlat1.z + -0.00100000005;
    u_xlat16_0 = u_xlat16_0 * u_xlat1.z;
    u_xlatb2.x = u_xlat16_6.x<0.0;
    if(u_xlatb2.x){clip(-1);}
    u_xlat2.z = float(-1.0);
    u_xlat2.w = float(0.666666687);
    u_xlat3.z = float(1.0);
    u_xlat3.w = float(-1.0);
    u_xlat2.xy = u_xlat1.yx;
    u_xlat3.xy = u_xlat1.xy + (-u_xlat2.xy);
    u_xlatb4 = u_xlat2.y>=u_xlat1.y;
    u_xlat4 = u_xlatb4 ? 1.0 : float(0.0);
    u_xlat2 = (float4)(u_xlat4) * u_xlat3 + u_xlat2;
    u_xlatb3 = u_xlat1.w>=u_xlat2.x;
    u_xlat3.x = u_xlatb3 ? 1.0 : float(0.0);
    u_xlat1.xyz = u_xlat2.xyw;
    u_xlat2.xyw = u_xlat1.wyx;
    u_xlat2 = (-u_xlat1) + u_xlat2;
    u_xlat1 = u_xlat3.xxxx * u_xlat2 + u_xlat1;
    u_xlat2.x = min(u_xlat1.y, u_xlat1.w);
    u_xlat2.x = u_xlat1.x + (-u_xlat2.x);
    u_xlat8 = u_xlat2.x * 6.0 + Epsilon;
    u_xlat7 = (-u_xlat1.y) + u_xlat1.w;
    u_xlat7 = u_xlat7 / u_xlat8;
    u_xlat7 = u_xlat1.z + u_xlat7;
    u_xlat3.y = (-u_xlat2.x) * 0.5 + u_xlat1.x;
    u_xlat16_6.x = input.color.x + -0.5;
    u_xlat16_6.x = u_xlat16_6.x + abs(u_xlat7);
    u_xlat1.x = frac(u_xlat16_6.x);
    u_xlat1.xyz = u_xlat1.xxx * float3(6.0,6.0,6.0) + float3(0.0,4.0,2.0);
    u_xlat1.xyz = u_xlat1.xyz * float3(0.166666672,0.166666672,0.166666672);
    u_xlatb8.xyz = (u_xlat1.xyzz >= (-u_xlat1.xyzz)).xyz;
    u_xlat1.xyz = frac(u_xlat1.xyz);
    {
        float4 hlslcc_movcTemp = u_xlat1;
        hlslcc_movcTemp.x = (u_xlatb8.x) ? u_xlat1.x : (-u_xlat1.x);
        hlslcc_movcTemp.y = (u_xlatb8.y) ? u_xlat1.y : (-u_xlat1.y);
        hlslcc_movcTemp.z = (u_xlatb8.z) ? u_xlat1.z : (-u_xlat1.z);
        u_xlat1 = hlslcc_movcTemp;
    }
    u_xlat1.xyz = u_xlat1.xyz * float3(6.0,6.0,6.0) + float3(-3.0,-3.0,-3.0);
    u_xlat1.xyz = abs(u_xlat1.xyz) + float3(-1.0,-1.0,-1.0);
    u_xlat1.xyz = clamp(u_xlat1.xyz, 0.0, 1.0);
    u_xlat1.xyz = u_xlat1.xyz + float3(-0.5,-0.5,-0.5);
    u_xlat19 = u_xlat3.y * 2.0 + -1.0;
    u_xlat19 = -abs(u_xlat19) + Epsilon;
    u_xlat19 = u_xlat19 + 1.0;
    u_xlat3.x = u_xlat2.x / u_xlat19;
    u_xlat16_6.xy = (-u_xlat3.xy) + float2(1.0,1.0);
    u_xlat16_5.xy = input.color.yz * float2(2.0,2.0) + float2(-1.0,-1.0);
    u_xlat16_6.xy = u_xlat16_5.xy * u_xlat16_6.xy + u_xlat3.xy;
    u_xlat16_17.xy = u_xlat16_5.xy * u_xlat3.xy + u_xlat3.xy;
    u_xlatb2.xy = (float4(0.0,0.0,0.0,0.0) < u_xlat16_5.xyxx).xy;
    u_xlat2.x = (u_xlatb2.x) ? u_xlat16_6.x : u_xlat16_17.x;
    u_xlat2.y = (u_xlatb2.y) ? u_xlat16_6.y : u_xlat16_17.y;
    u_xlat2.xy = clamp(u_xlat2.xy, 0.0, 1.0);
    u_xlat1.xyz = u_xlat1.xyz * u_xlat2.xxx;
    u_xlat19 = u_xlat2.y * 2.0 + -1.0;
    u_xlat19 = -abs(u_xlat19) + 1.0;
    u_xlat1.xyz = u_xlat1.xyz * (float3)(u_xlat19) + u_xlat2.yyy;
    result.xyz = (float3)(u_xlat16_0) * u_xlat1.xyz;
    result.w = u_xlat16_0;
    return result;

}
#elif !defined(UNITY_UI_ALPHACLIP) && defined(UNITY_UI_CLIP_RECT)
struct Input { float4 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float4 world:TEXCOORD1; float4 mask:TEXCOORD2; };

float Epsilon;
float _UIMaskSoftnessX;
float _UIMaskSoftnessY;
float4 _ClipRect;
float4 _MainTex_ST;
half4 _Color;
half4 _TextureSampleAdd;
int _UIVertexColorAlwaysGammaSpace;
sampler2D _MainTex;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
bool3 u_xlatb0;
float4 u_xlat1;
half3 u_xlat16_2;
half3 u_xlat16_3;

    u_xlat0 = input.vertex.yyyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]);
    u_xlat0 = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]) * input.vertex.xxxx + u_xlat0;
    u_xlat0 = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]) * input.vertex.zzzz + u_xlat0;
    u_xlat0 = u_xlat0 + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]);
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    u_xlat0 = float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]) * u_xlat0.wwww + u_xlat1;
    output.position = u_xlat0;
    u_xlat16_2.xyz = input.color.xyz * float3(0.265884995,0.265884995,0.265884995) + float3(0.736584008,0.736584008,0.736584008);
    u_xlat16_2.xyz = input.color.xyz * u_xlat16_2.xyz + float3(-0.00980184041,-0.00980184041,-0.00980184041);
    u_xlat16_2.xyz = input.color.xyz * u_xlat16_2.xyz + float3(0.00319697009,0.00319697009,0.00319697009);
    u_xlat16_3.xyz = input.color.xyz * float3(0.0849710032,0.0849710032,0.0849710032) + float3(-0.000163029006,-0.000163029006,-0.000163029006);
    u_xlatb0.xyz = (input.color.xyzx < float4(0.0725490004,0.0725490004,0.0725490004,0.0)).xyz;
    {
        float3 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb0.x) ? u_xlat16_3.x : u_xlat16_2.x;
        hlslcc_movcTemp.y = (u_xlatb0.y) ? u_xlat16_3.y : u_xlat16_2.y;
        hlslcc_movcTemp.z = (u_xlatb0.z) ? u_xlat16_3.z : u_xlat16_2.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlat1.xyz = (int(_UIVertexColorAlwaysGammaSpace) != 0) ? u_xlat16_2.xyz : input.color.xyz;
    u_xlat1.w = input.color.w;
    u_xlat1 = u_xlat1 * _Color;
    u_xlat16_2.xyz = max(u_xlat1.xyz, float3(0.0,0.0,0.0));
    u_xlat0.xyz = log2(u_xlat16_2.xyz);
    u_xlat0.xyz = u_xlat0.xyz * float3(0.416666657,0.416666657,0.416666657);
    u_xlat0.xyz = exp2(u_xlat0.xyz);
    u_xlat0.xyz = u_xlat0.xyz * float3(1.05499995,1.05499995,1.05499995) + float3(-0.0549999997,-0.0549999997,-0.0549999997);
    u_xlat1.xyz = max(u_xlat0.xyz, float3(0.0,0.0,0.0));
    output.color = u_xlat1;
    output.uv.xy = input.uv.xy * _MainTex_ST.xy + _MainTex_ST.zw;
    output.world = input.vertex;
    u_xlat0.xy = _ScreenParams.yy * float4(UNITY_MATRIX_P[0][1],UNITY_MATRIX_P[1][1],UNITY_MATRIX_P[2][1],UNITY_MATRIX_P[3][1]).xy;
    u_xlat0.xy = float4(UNITY_MATRIX_P[0][0],UNITY_MATRIX_P[1][0],UNITY_MATRIX_P[2][0],UNITY_MATRIX_P[3][0]).xy * _ScreenParams.xx + u_xlat0.xy;
    u_xlat0.xy = u_xlat0.ww / abs(u_xlat0.xy);
    u_xlat0.xy = float2(_UIMaskSoftnessX,_UIMaskSoftnessY) * float2(0.25,0.25) + abs(u_xlat0.xy);
    output.mask.zw = float2(0.25,0.25) / u_xlat0.xy;
    u_xlat0 = max(_ClipRect, float4(-2e+10,-2e+10,-2e+10,-2e+10));
    u_xlat0 = min(u_xlat0, float4(2e+10,2e+10,2e+10,2e+10));
    u_xlat0.xy = input.vertex.xy * float2(2.0,2.0) + (-u_xlat0.xy);
    output.mask.xy = (-u_xlat0.zw) + u_xlat0.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float4 u_xlat0;
float4 u_xlat1;
bool2 u_xlatb1;
float4 u_xlat2;
half4 u_xlat16_2;
bool3 u_xlatb2;
float u_xlat3;
bool u_xlatb3;
half2 u_xlat16_4;
half2 u_xlat16_5;
float u_xlat6;
float u_xlat8;
bool u_xlatb8;
half u_xlat16_10;
float u_xlat12;
float u_xlat13;
half2 u_xlat16_16;
float u_xlat18;

    u_xlat0.z = float(-1.0);
    u_xlat0.w = float(0.666666687);
    u_xlat1.z = float(1.0);
    u_xlat1.w = float(-1.0);
    u_xlat16_2 = tex2D(_MainTex, input.uv.xy);
    u_xlat2 = u_xlat16_2 + _TextureSampleAdd;
    u_xlatb3 = u_xlat2.y>=u_xlat2.z;
    u_xlat3 = u_xlatb3 ? 1.0 : float(0.0);
    u_xlat0.xy = u_xlat2.zy;
    u_xlat1.xy = (-u_xlat0.xy) + u_xlat2.yz;
    u_xlat0 = (float4)(u_xlat3) * u_xlat1.xywz + u_xlat0.xywz;
    u_xlat1.z = u_xlat0.w;
    u_xlatb8 = u_xlat2.x>=u_xlat0.x;
    u_xlat8 = u_xlatb8 ? 1.0 : float(0.0);
    u_xlat0.w = u_xlat2.x;
    u_xlat1.xyw = u_xlat0.wyx;
    u_xlat1 = (-u_xlat0) + u_xlat1;
    u_xlat0 = (float4)(u_xlat8) * u_xlat1 + u_xlat0;
    u_xlat1.x = (-u_xlat0.y) + u_xlat0.w;
    u_xlat6 = min(u_xlat0.y, u_xlat0.w);
    u_xlat6 = (-u_xlat6) + u_xlat0.x;
    u_xlat18 = u_xlat6 * 6.0 + Epsilon;
    u_xlat18 = u_xlat1.x / u_xlat18;
    u_xlat12 = u_xlat0.z + u_xlat18;
    u_xlat1.y = (-u_xlat6) * 0.5 + u_xlat0.x;
    u_xlat16_4.x = input.color.x + -0.5;
    u_xlat16_4.x = abs(u_xlat12) + u_xlat16_4.x;
    u_xlat0.x = frac(u_xlat16_4.x);
    u_xlat0.xzw = u_xlat0.xxx * float3(6.0,6.0,6.0) + float3(0.0,4.0,2.0);
    u_xlat0.xzw = u_xlat0.xzw * float3(0.166666672,0.166666672,0.166666672);
    u_xlatb2.xyz = (u_xlat0.xzwx >= (-u_xlat0.xzwx)).xyz;
    u_xlat0.xzw = frac(u_xlat0.xzw);
    {
        float4 hlslcc_movcTemp = u_xlat0;
        hlslcc_movcTemp.x = (u_xlatb2.x) ? u_xlat0.x : (-u_xlat0.x);
        hlslcc_movcTemp.z = (u_xlatb2.y) ? u_xlat0.z : (-u_xlat0.z);
        hlslcc_movcTemp.w = (u_xlatb2.z) ? u_xlat0.w : (-u_xlat0.w);
        u_xlat0 = hlslcc_movcTemp;
    }
    u_xlat0.xzw = u_xlat0.xzw * float3(6.0,6.0,6.0) + float3(-3.0,-3.0,-3.0);
    u_xlat0.xzw = abs(u_xlat0.xzw) + float3(-1.0,-1.0,-1.0);
    u_xlat0.xzw = clamp(u_xlat0.xzw, 0.0, 1.0);
    u_xlat0.xzw = u_xlat0.xzw + float3(-0.5,-0.5,-0.5);
    u_xlat13 = u_xlat1.y * 2.0 + -1.0;
    u_xlat13 = -abs(u_xlat13) + Epsilon;
    u_xlat13 = u_xlat13 + 1.0;
    u_xlat1.x = u_xlat6 / u_xlat13;
    u_xlat16_4.xy = (-u_xlat1.xy) + float2(1.0,1.0);
    u_xlat16_16.xy = input.color.yz * float2(2.0,2.0) + float2(-1.0,-1.0);
    u_xlat16_4.xy = u_xlat16_16.xy * u_xlat16_4.xy + u_xlat1.xy;
    u_xlat16_5.xy = u_xlat16_16.xy * u_xlat1.xy + u_xlat1.xy;
    u_xlatb1.xy = (float4(0.0,0.0,0.0,0.0) < u_xlat16_16.xyxx).xy;
    u_xlat1.x = (u_xlatb1.x) ? u_xlat16_4.x : u_xlat16_5.x;
    u_xlat1.y = (u_xlatb1.y) ? u_xlat16_4.y : u_xlat16_5.y;
    u_xlat1.xy = clamp(u_xlat1.xy, 0.0, 1.0);
    u_xlat0.xyz = u_xlat0.xzw * u_xlat1.xxx;
    u_xlat18 = u_xlat1.y * 2.0 + -1.0;
    u_xlat18 = -abs(u_xlat18) + 1.0;
    u_xlat0.xyz = u_xlat0.xyz * (float3)(u_xlat18) + u_xlat1.yyy;
    u_xlat16_4.x = input.color.w * 255.0;
    u_xlat16_4.x = round(u_xlat16_4.x);
    u_xlat16_4.x = u_xlat16_4.x * 0.00392156886;
    u_xlat16_4.x = u_xlat2.w * u_xlat16_4.x;
    u_xlat1.xy = (-_ClipRect.xy) + _ClipRect.zw;
    u_xlat1.xy = u_xlat1.xy + -abs(input.mask.xy);
    u_xlat1.xy = u_xlat1.xy * input.mask.zw;
    u_xlat1.xy = clamp(u_xlat1.xy, 0.0, 1.0);
    u_xlat16_10 = u_xlat1.y * u_xlat1.x;
    u_xlat16_4.x = u_xlat16_10 * u_xlat16_4.x;
    result.xyz = u_xlat0.xyz * u_xlat16_4.xxx;
    result.w = u_xlat16_4.x;
    return result;

}
#elif defined(UNITY_UI_ALPHACLIP) && defined(UNITY_UI_CLIP_RECT)
struct Input { float4 vertex:POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; };
struct Varying { float4 position:SV_POSITION; float4 color:COLOR0; float2 uv:TEXCOORD0; float4 world:TEXCOORD1; float4 mask:TEXCOORD2; };

float Epsilon;
float _UIMaskSoftnessX;
float _UIMaskSoftnessY;
float4 _ClipRect;
float4 _MainTex_ST;
half4 _Color;
half4 _TextureSampleAdd;
int _UIVertexColorAlwaysGammaSpace;
sampler2D _MainTex;
Varying vert(Input input) { Varying output = (Varying)0;
float4 u_xlat0;
bool3 u_xlatb0;
float4 u_xlat1;
half3 u_xlat16_2;
half3 u_xlat16_3;

    u_xlat0 = input.vertex.yyyy * float4(unity_ObjectToWorld[0][1],unity_ObjectToWorld[1][1],unity_ObjectToWorld[2][1],unity_ObjectToWorld[3][1]);
    u_xlat0 = float4(unity_ObjectToWorld[0][0],unity_ObjectToWorld[1][0],unity_ObjectToWorld[2][0],unity_ObjectToWorld[3][0]) * input.vertex.xxxx + u_xlat0;
    u_xlat0 = float4(unity_ObjectToWorld[0][2],unity_ObjectToWorld[1][2],unity_ObjectToWorld[2][2],unity_ObjectToWorld[3][2]) * input.vertex.zzzz + u_xlat0;
    u_xlat0 = u_xlat0 + float4(unity_ObjectToWorld[0][3],unity_ObjectToWorld[1][3],unity_ObjectToWorld[2][3],unity_ObjectToWorld[3][3]);
    u_xlat1 = u_xlat0.yyyy * float4(UNITY_MATRIX_VP[0][1],UNITY_MATRIX_VP[1][1],UNITY_MATRIX_VP[2][1],UNITY_MATRIX_VP[3][1]);
    u_xlat1 = float4(UNITY_MATRIX_VP[0][0],UNITY_MATRIX_VP[1][0],UNITY_MATRIX_VP[2][0],UNITY_MATRIX_VP[3][0]) * u_xlat0.xxxx + u_xlat1;
    u_xlat1 = float4(UNITY_MATRIX_VP[0][2],UNITY_MATRIX_VP[1][2],UNITY_MATRIX_VP[2][2],UNITY_MATRIX_VP[3][2]) * u_xlat0.zzzz + u_xlat1;
    u_xlat0 = float4(UNITY_MATRIX_VP[0][3],UNITY_MATRIX_VP[1][3],UNITY_MATRIX_VP[2][3],UNITY_MATRIX_VP[3][3]) * u_xlat0.wwww + u_xlat1;
    output.position = u_xlat0;
    u_xlat16_2.xyz = input.color.xyz * float3(0.265884995,0.265884995,0.265884995) + float3(0.736584008,0.736584008,0.736584008);
    u_xlat16_2.xyz = input.color.xyz * u_xlat16_2.xyz + float3(-0.00980184041,-0.00980184041,-0.00980184041);
    u_xlat16_2.xyz = input.color.xyz * u_xlat16_2.xyz + float3(0.00319697009,0.00319697009,0.00319697009);
    u_xlat16_3.xyz = input.color.xyz * float3(0.0849710032,0.0849710032,0.0849710032) + float3(-0.000163029006,-0.000163029006,-0.000163029006);
    u_xlatb0.xyz = (input.color.xyzx < float4(0.0725490004,0.0725490004,0.0725490004,0.0)).xyz;
    {
        float3 hlslcc_movcTemp = u_xlat16_2;
        hlslcc_movcTemp.x = (u_xlatb0.x) ? u_xlat16_3.x : u_xlat16_2.x;
        hlslcc_movcTemp.y = (u_xlatb0.y) ? u_xlat16_3.y : u_xlat16_2.y;
        hlslcc_movcTemp.z = (u_xlatb0.z) ? u_xlat16_3.z : u_xlat16_2.z;
        u_xlat16_2 = hlslcc_movcTemp;
    }
    u_xlat1.xyz = (int(_UIVertexColorAlwaysGammaSpace) != 0) ? u_xlat16_2.xyz : input.color.xyz;
    u_xlat1.w = input.color.w;
    u_xlat1 = u_xlat1 * _Color;
    u_xlat16_2.xyz = max(u_xlat1.xyz, float3(0.0,0.0,0.0));
    u_xlat0.xyz = log2(u_xlat16_2.xyz);
    u_xlat0.xyz = u_xlat0.xyz * float3(0.416666657,0.416666657,0.416666657);
    u_xlat0.xyz = exp2(u_xlat0.xyz);
    u_xlat0.xyz = u_xlat0.xyz * float3(1.05499995,1.05499995,1.05499995) + float3(-0.0549999997,-0.0549999997,-0.0549999997);
    u_xlat1.xyz = max(u_xlat0.xyz, float3(0.0,0.0,0.0));
    output.color = u_xlat1;
    output.uv.xy = input.uv.xy * _MainTex_ST.xy + _MainTex_ST.zw;
    output.world = input.vertex;
    u_xlat0.xy = _ScreenParams.yy * float4(UNITY_MATRIX_P[0][1],UNITY_MATRIX_P[1][1],UNITY_MATRIX_P[2][1],UNITY_MATRIX_P[3][1]).xy;
    u_xlat0.xy = float4(UNITY_MATRIX_P[0][0],UNITY_MATRIX_P[1][0],UNITY_MATRIX_P[2][0],UNITY_MATRIX_P[3][0]).xy * _ScreenParams.xx + u_xlat0.xy;
    u_xlat0.xy = u_xlat0.ww / abs(u_xlat0.xy);
    u_xlat0.xy = float2(_UIMaskSoftnessX,_UIMaskSoftnessY) * float2(0.25,0.25) + abs(u_xlat0.xy);
    output.mask.zw = float2(0.25,0.25) / u_xlat0.xy;
    u_xlat0 = max(_ClipRect, float4(-2e+10,-2e+10,-2e+10,-2e+10));
    u_xlat0 = min(u_xlat0, float4(2e+10,2e+10,2e+10,2e+10));
    u_xlat0.xy = input.vertex.xy * float2(2.0,2.0) + (-u_xlat0.xy);
    output.mask.xy = (-u_xlat0.zw) + u_xlat0.xy;
    return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float4 u_xlat0;
half4 u_xlat16_0;
half u_xlat16_1;
float4 u_xlat2;
bool2 u_xlatb2;
float4 u_xlat3;
bool u_xlatb3;
float u_xlat4;
bool u_xlatb4;
half2 u_xlat16_5;
float u_xlat6;
half2 u_xlat16_7;
float u_xlat8;
bool3 u_xlatb8;
half u_xlat16_13;
half2 u_xlat16_17;
float u_xlat18;

    u_xlat0.xy = (-_ClipRect.xy) + _ClipRect.zw;
    u_xlat0.xy = u_xlat0.xy + -abs(input.mask.xy);
    u_xlat0.xy = u_xlat0.xy * input.mask.zw;
    u_xlat0.xy = clamp(u_xlat0.xy, 0.0, 1.0);
    u_xlat16_1 = u_xlat0.y * u_xlat0.x;
    u_xlat16_7.x = input.color.w * 255.0;
    u_xlat16_7.x = round(u_xlat16_7.x);
    u_xlat16_7.x = u_xlat16_7.x * 0.00392156886;
    u_xlat16_0 = tex2D(_MainTex, input.uv.xy);
    u_xlat0 = u_xlat16_0.yzwx + _TextureSampleAdd.yzwx;
    u_xlat16_7.x = u_xlat0.z * u_xlat16_7.x;
    u_xlat16_13 = u_xlat16_7.x * u_xlat16_1 + -0.00100000005;
    u_xlat16_1 = u_xlat16_1 * u_xlat16_7.x;
    u_xlatb2.x = u_xlat16_13<0.0;
    if(u_xlatb2.x){clip(-1);}
    u_xlat2.z = float(-1.0);
    u_xlat2.w = float(0.666666687);
    u_xlat3.z = float(1.0);
    u_xlat3.w = float(-1.0);
    u_xlat2.xy = u_xlat0.yx;
    u_xlat3.xy = u_xlat0.xy + (-u_xlat2.xy);
    u_xlatb4 = u_xlat2.y>=u_xlat0.y;
    u_xlat4 = u_xlatb4 ? 1.0 : float(0.0);
    u_xlat2 = (float4)(u_xlat4) * u_xlat3 + u_xlat2;
    u_xlatb3 = u_xlat0.w>=u_xlat2.x;
    u_xlat3.x = u_xlatb3 ? 1.0 : float(0.0);
    u_xlat0.xyz = u_xlat2.xyw;
    u_xlat2.xyw = u_xlat0.wyx;
    u_xlat2 = (-u_xlat0) + u_xlat2;
    u_xlat0 = u_xlat3.xxxx * u_xlat2 + u_xlat0;
    u_xlat2.x = min(u_xlat0.y, u_xlat0.w);
    u_xlat2.x = u_xlat0.x + (-u_xlat2.x);
    u_xlat8 = u_xlat2.x * 6.0 + Epsilon;
    u_xlat6 = (-u_xlat0.y) + u_xlat0.w;
    u_xlat6 = u_xlat6 / u_xlat8;
    u_xlat6 = u_xlat0.z + u_xlat6;
    u_xlat3.y = (-u_xlat2.x) * 0.5 + u_xlat0.x;
    u_xlat16_7.x = input.color.x + -0.5;
    u_xlat16_7.x = abs(u_xlat6) + u_xlat16_7.x;
    u_xlat0.x = frac(u_xlat16_7.x);
    u_xlat0.xyz = u_xlat0.xxx * float3(6.0,6.0,6.0) + float3(0.0,4.0,2.0);
    u_xlat0.xyz = u_xlat0.xyz * float3(0.166666672,0.166666672,0.166666672);
    u_xlatb8.xyz = (u_xlat0.xyzz >= (-u_xlat0.xyzz)).xyz;
    u_xlat0.xyz = frac(u_xlat0.xyz);
    {
        float4 hlslcc_movcTemp = u_xlat0;
        hlslcc_movcTemp.x = (u_xlatb8.x) ? u_xlat0.x : (-u_xlat0.x);
        hlslcc_movcTemp.y = (u_xlatb8.y) ? u_xlat0.y : (-u_xlat0.y);
        hlslcc_movcTemp.z = (u_xlatb8.z) ? u_xlat0.z : (-u_xlat0.z);
        u_xlat0 = hlslcc_movcTemp;
    }
    u_xlat0.xyz = u_xlat0.xyz * float3(6.0,6.0,6.0) + float3(-3.0,-3.0,-3.0);
    u_xlat0.xyz = abs(u_xlat0.xyz) + float3(-1.0,-1.0,-1.0);
    u_xlat0.xyz = clamp(u_xlat0.xyz, 0.0, 1.0);
    u_xlat0.xyz = u_xlat0.xyz + float3(-0.5,-0.5,-0.5);
    u_xlat18 = u_xlat3.y * 2.0 + -1.0;
    u_xlat18 = -abs(u_xlat18) + Epsilon;
    u_xlat18 = u_xlat18 + 1.0;
    u_xlat3.x = u_xlat2.x / u_xlat18;
    u_xlat16_7.xy = (-u_xlat3.xy) + float2(1.0,1.0);
    u_xlat16_5.xy = input.color.yz * float2(2.0,2.0) + float2(-1.0,-1.0);
    u_xlat16_7.xy = u_xlat16_5.xy * u_xlat16_7.xy + u_xlat3.xy;
    u_xlat16_17.xy = u_xlat16_5.xy * u_xlat3.xy + u_xlat3.xy;
    u_xlatb2.xy = (float4(0.0,0.0,0.0,0.0) < u_xlat16_5.xyxx).xy;
    u_xlat2.x = (u_xlatb2.x) ? u_xlat16_7.x : u_xlat16_17.x;
    u_xlat2.y = (u_xlatb2.y) ? u_xlat16_7.y : u_xlat16_17.y;
    u_xlat2.xy = clamp(u_xlat2.xy, 0.0, 1.0);
    u_xlat0.xyz = u_xlat0.xyz * u_xlat2.xxx;
    u_xlat18 = u_xlat2.y * 2.0 + -1.0;
    u_xlat18 = -abs(u_xlat18) + 1.0;
    u_xlat0.xyz = u_xlat0.xyz * (float3)(u_xlat18) + u_xlat2.yyy;
    result.xyz = (float3)(u_xlat16_1) * u_xlat0.xyz;
    result.w = u_xlat16_1;
    return result;

}
#endif
ENDCG
}
}

}
