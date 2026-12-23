using Microsoft.Win32.SafeHandles;
using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Text;

namespace Marfagenez.Harness.Broker;

/// <summary>
/// Experimental, handle-relative child-open primitive. This is a narrow API
/// probe, not a complete artifact store or a claim of H4 isolation.
/// </summary>
internal static class WindowsRelativeOpenProbe
{
    private const uint FileReadData = 0x00000001;
    private const uint FileReadAttributes = 0x00000080;
    private const uint Synchronize = 0x00100000;
    private const uint ShareRead = 0x00000001;
    private const uint ShareWrite = 0x00000002;
    private const uint ShareDelete = 0x00000004;
    private const uint FileOpen = 1;
    private const uint FileOpenReparsePoint = 0x00200000;
    private const uint FileDirectoryFile = 0x00000001;
    private const uint FileNonDirectoryFile = 0x00000040;
    private const uint ObjectCaseInsensitive = 0x00000040;

    internal static SafeFileHandle OpenChild(
        SafeFileHandle parentDirectory,
        string component,
        bool expectDirectory)
    {
        ArgumentNullException.ThrowIfNull(parentDirectory);
        ValidateComponent(component);
        if (!OperatingSystem.IsWindows())
            throw new PlatformNotSupportedException("Handle-relative opens require Windows NT.");

        if (parentDirectory.IsInvalid || parentDirectory.IsClosed)
            throw new ArgumentException("A live parent directory handle is required.", nameof(parentDirectory));

        var nameBytes = Encoding.Unicode.GetBytes(component);
        if (nameBytes.Length > ushort.MaxValue - 2)
            throw new ArgumentException("The child component is too long.", nameof(component));

        var nameBuffer = Marshal.AllocHGlobal(nameBytes.Length + 2);
        var unicodeName = Marshal.AllocHGlobal(Marshal.SizeOf<UnicodeString>());
        var attributesBuffer = Marshal.AllocHGlobal(Marshal.SizeOf<ObjectAttributes>());
        try
        {
            Marshal.Copy(nameBytes, 0, nameBuffer, nameBytes.Length);
            Marshal.WriteInt16(nameBuffer, nameBytes.Length, 0);
            Marshal.StructureToPtr(new UnicodeString
            {
                Length = checked((ushort)nameBytes.Length),
                MaximumLength = checked((ushort)(nameBytes.Length + 2)),
                Buffer = nameBuffer
            }, unicodeName, false);

            var attributes = new ObjectAttributes
            {
                Length = Marshal.SizeOf<ObjectAttributes>(),
                RootDirectory = parentDirectory.DangerousGetHandle(),
                ObjectName = unicodeName,
                Attributes = ObjectCaseInsensitive
            };
            Marshal.StructureToPtr(attributes, attributesBuffer, false);

            var addRefSucceeded = false;
            parentDirectory.DangerousAddRef(ref addRefSucceeded);
            try
            {
                var status = NtCreateFile(
                    out var rawHandle,
                    FileReadData | FileReadAttributes | Synchronize,
                    attributesBuffer,
                    out _,
                    IntPtr.Zero,
                    0,
                    ShareRead | ShareWrite | ShareDelete,
                    FileOpen,
                    FileOpenReparsePoint | (expectDirectory ? FileDirectoryFile : FileNonDirectoryFile),
                    IntPtr.Zero,
                    0);
                if (status < 0)
                {
                    var error = unchecked((int)RtlNtStatusToDosError(status));
                    throw new Win32Exception(error, $"NtCreateFile failed (NTSTATUS 0x{status:X8}).");
                }
                return new SafeFileHandle(rawHandle, ownsHandle: true);
            }
            finally
            {
                if (addRefSucceeded) parentDirectory.DangerousRelease();
            }
        }
        finally
        {
            Marshal.FreeHGlobal(attributesBuffer);
            Marshal.FreeHGlobal(unicodeName);
            Marshal.FreeHGlobal(nameBuffer);
        }
    }

    private static void ValidateComponent(string component)
    {
        if (string.IsNullOrEmpty(component) || component.Length > 255 ||
            component is "." or ".." || component.EndsWith(' ') || component.EndsWith('.') ||
            component.Any(character =>
                !(character is >= 'a' and <= 'z' or >= 'A' and <= 'Z' or
                  >= '0' and <= '9' or '.' or '_' or '-')))
            throw new ArgumentException("Exactly one bounded ASCII child name is required.", nameof(component));

        var deviceStem = component.Split('.')[0];
        if (deviceStem.Equals("CON", StringComparison.OrdinalIgnoreCase) ||
            deviceStem.Equals("PRN", StringComparison.OrdinalIgnoreCase) ||
            deviceStem.Equals("AUX", StringComparison.OrdinalIgnoreCase) ||
            deviceStem.Equals("NUL", StringComparison.OrdinalIgnoreCase) ||
            (deviceStem.Length == 4 &&
             (deviceStem.StartsWith("COM", StringComparison.OrdinalIgnoreCase) ||
              deviceStem.StartsWith("LPT", StringComparison.OrdinalIgnoreCase)) &&
             deviceStem[3] is >= '1' and <= '9'))
            throw new ArgumentException("Reserved DOS device names are not accepted.", nameof(component));
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct UnicodeString
    {
        public ushort Length;
        public ushort MaximumLength;
        public IntPtr Buffer;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct ObjectAttributes
    {
        public int Length;
        public IntPtr RootDirectory;
        public IntPtr ObjectName;
        public uint Attributes;
        public IntPtr SecurityDescriptor;
        public IntPtr SecurityQualityOfService;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct IoStatusBlock
    {
        public IntPtr Status;
        public UIntPtr Information;
    }

    [DllImport("ntdll.dll")]
    private static extern int NtCreateFile(
        out IntPtr fileHandle,
        uint desiredAccess,
        IntPtr objectAttributes,
        out IoStatusBlock ioStatusBlock,
        IntPtr allocationSize,
        uint fileAttributes,
        uint shareAccess,
        uint createDisposition,
        uint createOptions,
        IntPtr eaBuffer,
        uint eaLength);

    [DllImport("ntdll.dll")]
    private static extern uint RtlNtStatusToDosError(int status);
}
