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
    private const uint FileAttributeDirectory = 0x00000010;
    private const uint FileAttributeReparsePoint = 0x00000400;
    private const int FileAttributeTagInfoClass = 9;
    private const uint FileOpen = 1;
    private const uint FileOpenReparsePoint = 0x00200000;
    private const uint FileNonDirectoryFile = 0x00000040;
    private const uint FileSynchronousIoNonAlert = 0x00000020;
    private const uint ObjectCaseInsensitive = 0x00000040;

    internal static SafeFileHandle OpenChild(
        SafeFileHandle parentDirectory,
        string component)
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
                VerifyHandleAttributes(parentDirectory, requireDirectory: true, requireSingleLink: false);
                var status = NtCreateFile(
                    out var rawHandle,
                    FileReadData | FileReadAttributes | Synchronize,
                    attributesBuffer,
                    out _,
                    IntPtr.Zero,
                    0,
                    ShareRead,
                    FileOpen,
                    FileOpenReparsePoint | FileNonDirectoryFile | FileSynchronousIoNonAlert,
                    IntPtr.Zero,
                    0);
                if (status < 0)
                {
                    var error = unchecked((int)RtlNtStatusToDosError(status));
                    throw new Win32Exception(error, $"NtCreateFile failed (NTSTATUS 0x{status:X8}).");
                }

                var child = new SafeFileHandle(rawHandle, ownsHandle: true);
                try
                {
                    VerifyHandleAttributes(child, requireDirectory: false, requireSingleLink: true);
                    return child;
                }
                catch
                {
                    child.Dispose();
                    throw;
                }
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

    private static void VerifyHandleAttributes(SafeFileHandle handle, bool requireDirectory, bool requireSingleLink)
    {
        if (!GetFileInformationByHandleEx(
                handle, FileAttributeTagInfoClass, out var information,
                (uint)Marshal.SizeOf<FileAttributeTagInfo>()))
            throw new Win32Exception(Marshal.GetLastWin32Error(),
                "GetFileInformationByHandleEx(FileAttributeTagInfo) failed.");

        if ((information.FileAttributes & FileAttributeReparsePoint) != 0)
            throw new InvalidDataException("Handle-relative opens reject reparse points.");
        var isDirectory = (information.FileAttributes & FileAttributeDirectory) != 0;
        if (isDirectory != requireDirectory)
            throw new InvalidDataException("Handle-relative open returned an unexpected filesystem object type.");
        if (requireSingleLink)
        {
            if (!GetFileInformationByHandle(handle, out var identity))
                throw new Win32Exception(Marshal.GetLastWin32Error(),
                    "GetFileInformationByHandle failed while checking link count.");
            if (identity.NumberOfLinks != 1)
                throw new InvalidDataException("Handle-relative artifact opens reject files with multiple hard links.");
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

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetFileInformationByHandle(
        SafeFileHandle file,
        out ByHandleFileInformation information);

    [StructLayout(LayoutKind.Sequential)]
    private struct ByHandleFileInformation
    {
        public uint FileAttributes;
        public System.Runtime.InteropServices.ComTypes.FILETIME CreationTime;
        public System.Runtime.InteropServices.ComTypes.FILETIME LastAccessTime;
        public System.Runtime.InteropServices.ComTypes.FILETIME LastWriteTime;
        public uint VolumeSerialNumber;
        public uint FileSizeHigh;
        public uint FileSizeLow;
        public uint NumberOfLinks;
        public uint FileIndexHigh;
        public uint FileIndexLow;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetFileInformationByHandleEx(
        SafeFileHandle file,
        int fileInformationClass,
        out FileAttributeTagInfo information,
        uint bufferSize);

    [StructLayout(LayoutKind.Sequential)]
    private struct FileAttributeTagInfo
    {
        public uint FileAttributes;
        public uint ReparseTag;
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
