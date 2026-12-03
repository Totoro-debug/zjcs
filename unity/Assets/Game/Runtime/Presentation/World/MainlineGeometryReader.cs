using System;
using System.IO;
using System.Text;

namespace Zjcs.Presentation.World
{
    internal static class MainlineGeometryReader
    {
        public static string ReadMetadata(byte[] data, ref int offset)
        {
            if (offset >= data.Length || data[offset] != (byte)'{')
                throw new InvalidDataException("Mainline metadata does not start with an object.");
            int start = offset;
            int depth = 0;
            bool inString = false;
            bool escaped = false;
            for (; offset < data.Length; offset++)
            {
                byte value = data[offset];
                if (inString)
                {
                    if (escaped) escaped = false;
                    else if (value == (byte)'\\') escaped = true;
                    else if (value == (byte)'"') inString = false;
                    continue;
                }
                if (value == (byte)'"') inString = true;
                else if (value == (byte)'{') depth++;
                else if (value == (byte)'}' && --depth == 0)
                {
                    int length = offset - start + 1;
                    offset++;
                    return Encoding.UTF8.GetString(data, start, length);
                }
            }
            throw new InvalidDataException("Mainline metadata is truncated.");
        }

        public static int ReadCount(byte[] data, ref int offset, string label)
        {
            uint count = ReadUInt32(data, ref offset);
            if (count == 0 || count > 1000000)
                throw new InvalidDataException("Mainline " + label + " count is invalid.");
            return (int)count;
        }

        public static uint ReadUInt32(byte[] data, ref int offset, int explicitOffset = -1)
        {
            if (explicitOffset >= 0) offset = explicitOffset;
            RequireBytes(data, offset, sizeof(uint));
            uint value = (uint)(data[offset] | data[offset + 1] << 8 | data[offset + 2] << 16)
                | (uint)data[offset + 3] << 24;
            offset += sizeof(uint);
            return value;
        }

        public static float ReadSingle(byte[] data, ref int offset)
        {
            RequireBytes(data, offset, sizeof(float));
            byte[] bytes = { data[offset], data[offset + 1], data[offset + 2], data[offset + 3] };
            offset += sizeof(float);
            if (!BitConverter.IsLittleEndian) Array.Reverse(bytes);
            return BitConverter.ToSingle(bytes, 0);
        }

        public static void RequireBytes(byte[] data, int offset, int count)
        {
            if (offset < 0 || count < 0 || offset > data.Length - count)
                throw new InvalidDataException("Mainline geometry is truncated.");
        }

    }
}
