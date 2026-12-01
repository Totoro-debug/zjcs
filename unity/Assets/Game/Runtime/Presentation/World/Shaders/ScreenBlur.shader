Shader "Zjcs/Official/UI/ScreenBlur" {
Properties {

}
SubShader {
LOD 0
Tags { "RenderPipeline"="UniversalPipeline" "RenderType"="Opaque" }
Pass {
Name "Blur UI"
Tags { "RenderPipeline"="UniversalPipeline" "RenderType"="Opaque" }
Cull Off
ZWrite Off
ZTest Always
Blend One Zero, One Zero
BlendOp Add, Add
ColorMask RGBA
Stencil { Ref 0 ReadMask 255 WriteMask 255 Comp Always Pass Keep Fail Keep ZFail Keep }
AlphaToMask Off
CGPROGRAM
#pragma target 4.5
#pragma vertex vert
#pragma fragment frag
#include "UnityCG.cginc"
struct Input { uint vertexID:SV_VertexID; };
struct Varying { float4 position:SV_POSITION; float2 uv:TEXCOORD0; };

float2 _BlurDir;
float2 _GlobalMipBias;
float4 _BlitScaleBias;
float4 _BlitTexture_TexelSize;
sampler2D _BlitTexture;
uint ZjcsInsertBitsVertex(uint baseValue,uint inserted,int offset,int bits) { uint mask = bits == 0 ? 0u : bits == 32 ? 0xffffffffu : ((1u << bits)-1u); mask <<= offset; return (baseValue & ~mask) | ((inserted << offset) & mask); }
int int_ZjcsInsertBitsVertex(int base, int insert, int offset, int bits) {
    uint mask = uint(~(int(~0) << uint(bits)) << uint(offset));
    return int((uint(base) & ~mask) | ((uint(insert) << uint(offset)) & mask));
}
Varying vert(Input input) { Varying output = (Varying)0;
float2 u_xlat0;
uint3 u_xlatu0;


    u_xlatu0.x =  uint(int(int_ZjcsInsertBitsVertex(0, input.vertexID, 1 & int(0x1F), 1)));
    u_xlatu0.z = uint(uint(input.vertexID) & 2u);
    u_xlat0.xy = (float2)(u_xlatu0.xz);
    output.position.xy = u_xlat0.xy * float2(2.0,2.0) + float2(-1.0,-1.0);
    output.uv.xy = u_xlat0.xy * _BlitScaleBias.xy + _BlitScaleBias.zw;
    output.position.zw = float2(-1.0,1.0);
    output.position.z = UNITY_NEAR_CLIP_VALUE * output.position.w;
#if UNITY_UV_STARTS_AT_TOP
output.position.y = -output.position.y;
#endif
return output;

}
half4 frag(Varying input) : SV_Target { half4 result = 0;
float2 u_xlat0;
half3 u_xlat16_0;
float2 u_xlat1;
half3 u_xlat16_1;
half3 u_xlat16_2;
half3 u_xlat16_3;
float2 u_xlat8;
float2 u_xlat9;

    u_xlat0.xy = (-_BlurDir.xy) * _BlitTexture_TexelSize.xy + input.uv.xy;
    u_xlat16_0.xyz = tex2Dbias(_BlitTexture, float4(u_xlat0.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat1.xy = _BlitTexture_TexelSize.xy * _BlurDir.xy;
    u_xlat9.xy = (-u_xlat1.xy) * float2(2.0,2.0) + input.uv.xy;
    u_xlat16_2.xyz = tex2Dbias(_BlitTexture, float4(u_xlat9.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.0606257617,0.0606257617,0.0606257617);
    u_xlat9.xy = (-u_xlat1.xy) * float2(3.0,3.0) + input.uv.xy;
    u_xlat16_2.xyz = tex2Dbias(_BlitTexture, float4(u_xlat9.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_3.xyz = u_xlat16_2.xyz * float3(0.00597978989,0.00597978989,0.00597978989) + u_xlat16_3.xyz;
    u_xlat16_3.xyz = u_xlat16_0.xyz * float3(0.241842851,0.241842851,0.241842851) + u_xlat16_3.xyz;
    u_xlat16_0.xyz = tex2Dbias(_BlitTexture, float4(input.uv.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_3.xyz = u_xlat16_0.xyz * float3(0.383103192,0.383103192,0.383103192) + u_xlat16_3.xyz;
    u_xlat0.xy = _BlurDir.xy * _BlitTexture_TexelSize.xy + input.uv.xy;
    u_xlat16_0.xyz = tex2Dbias(_BlitTexture, float4(u_xlat0.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_3.xyz = u_xlat16_0.xyz * float3(0.241842851,0.241842851,0.241842851) + u_xlat16_3.xyz;
    u_xlat0.xy = u_xlat1.xy * float2(2.0,2.0) + input.uv.xy;
    u_xlat8.xy = u_xlat1.xy * float2(3.0,3.0) + input.uv.xy;
    u_xlat16_1.xyz = tex2Dbias(_BlitTexture, float4(u_xlat8.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_0.xyz = tex2Dbias(_BlitTexture, float4(u_xlat0.xy, 0, _GlobalMipBias.x)).xyz;
    u_xlat16_3.xyz = u_xlat16_0.xyz * float3(0.0606257617,0.0606257617,0.0606257617) + u_xlat16_3.xyz;
    result.xyz = u_xlat16_1.xyz * float3(0.00597978989,0.00597978989,0.00597978989) + u_xlat16_3.xyz;
    result.w = 1.0;
    return result;

}
ENDCG
}
}

}
