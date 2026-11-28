using System;
using System.Globalization;
using System.Text;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Zjcs.Official.BattleHudUI
{
    // Logging adapter; original catch boundaries and subsequent control flow stay intact.
    public struct GLoggerErrorInterpolatedStringHandler
    {
        StringBuilder text;
        public GLoggerErrorInterpolatedStringHandler(int literalLength,int formattedCount,out bool enabled)
        {
            enabled=Debug.unityLogger.IsLogTypeAllowed(LogType.Error);
            text=enabled ? new StringBuilder(literalLength+formattedCount*16) : null;
        }
        public void AppendLiteral(string value) {text?.Append(value);}
        public void AppendFormatted<T>(T value,int alignment=0,string format=null,string expression=null)
        {
            if(text==null) return;
            string result=value is IFormattable formattable
                ? formattable.ToString(format,CultureInfo.CurrentCulture) : value?.ToString();
            if(alignment<0) result=(result??string.Empty).PadRight(-alignment);
            else if(alignment>0) result=(result??string.Empty).PadLeft(alignment);
            text.Append(result);
        }
        public override string ToString() => text?.ToString() ?? string.Empty;
    }
    public static class Log
    {
        public static void Error(ref GLoggerErrorInterpolatedStringHandler message,Object context=null,
            string member=null,string file=null,int line=0)
        { if(Debug.unityLogger.IsLogTypeAllowed(LogType.Error)) Debug.LogError(message.ToString(),context); }
        public static void Error(Exception error,ref GLoggerErrorInterpolatedStringHandler message,Object context=null,
            string member=null,string file=null,int line=0)
        {
            if(!Debug.unityLogger.IsLogTypeAllowed(LogType.Error)) return;
            Debug.LogError(message+"\n"+error,context);
        }
    }
}
