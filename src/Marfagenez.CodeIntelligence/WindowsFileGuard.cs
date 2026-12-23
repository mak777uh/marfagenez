using Microsoft.Win32.SafeHandles;
using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Security.Cryptography;
using System.Text;

namespace Marfagenez.CodeIntelligence;

internal sealed record VerifiedTextRead(
    bool IsRead,
    string? Text,
    string? Sha256,
    string? Reason,
    int BytePreambleLength);

internal sealed record VerifiedFileRead(
    bool IsHashed,
    bool IsWarning,
    long SizeBytes,
    string? Sha256,
    string? Reason);

internal static class WindowsFileGuard
{
    private const uint GenericRead = 0x80000000;
    private const uint FileReadAttributes = 0x00000080;
    private const uint ShareRead = 0x00000001;
    private const uint ShareWrite = 0x00000002;
    private const uint ShareDelete = 0x00000004;
    private const uint OpenExisting = 3;
    private const uint FileFlagSequentialScan = 0x08000000;
    private const uint FileFlagBackupSemantics = 0x02000000;
    private const uint FileFlagOpenReparsePoint = 0x00200000;
    private const uint FileAttributeDirectory = 0x00000010;
    private const uint FileAttributeReparsePoint = 0x00000400;
    private const int FileAttributeTagInfoClass = 9;

    public static string ValidateWorkspaceRoot(string workspacePath)
    {
        if (!OperatingSystem.IsWindows())
        {
            throw new PlatformNotSupportedException("Code Intelligence currently supports Windows only.");
        }

        if (string.IsNullOrWhiteSpace(workspacePath) || !Path.IsPathFullyQualified(workspacePath))
        {
            throw new ArgumentException("An absolute workspace path is required.", nameof(workspacePath));
        }

        if (workspacePath.StartsWith(@"\", StringComparison.Ordinal) ||
            workspacePath.StartsWith(@"\\?\", StringComparison.Ordinal) ||
            workspacePath.StartsWith(@"\\.\", StringComparison.Ordinal))
        {
            throw new ArgumentException("UNC and Windows device paths are not accepted as workspaces.", nameof(workspacePath));
        }

        var fullPath = NormalizePath(Path.GetFullPath(workspacePath));
        var driveRoot = Path.GetPathRoot(fullPath);
        if (driveRoot is null || driveRoot.Length < 3 || driveRoot[1] != ':')
        {
            throw new ArgumentException("Workspace must be on a local drive-letter volume.", nameof(workspacePath));
        }

        var drive = new DriveInfo(driveRoot);
        if (drive.DriveType != DriveType.Fixed)
        {
            throw new ArgumentException("Workspace must be on a fixed local drive.", nameof(workspacePath));
        }

        if (!Directory.Exists(fullPath))
        {
            throw new DirectoryNotFoundException("Workspace directory does not exist.");
        }

        RejectReparsePointAncestors(fullPath, driveRoot);

        using var rootHandle = CreateHandle(
            fullPath,
            FileReadAttributes,
            ShareRead | ShareWrite | ShareDelete,
            FileFlagBackupSemantics | FileFlagOpenReparsePoint);

        var rootAttributes = GetAttributes(rootHandle);
        if ((rootAttributes & FileAttributeReparsePoint) != 0)
        {
            throw new ArgumentException("Workspace root is a reparse point.", nameof(workspacePath));
        }

        if ((rootAttributes & FileAttributeDirectory) == 0)
        {
            throw new ArgumentException("Workspace root is not a directory.", nameof(workspacePath));
        }

        var finalPath = GetFinalPath(rootHandle);
        if (!string.Equals(finalPath, fullPath, StringComparison.OrdinalIgnoreCase))
        {
            throw new ArgumentException("Workspace path resolves through an unexpected filesystem alias.", nameof(workspacePath));
        }

        return finalPath;
    }

    public static bool IsVerifiedDirectory(string directoryPath, string workspaceFinalPath, out string? reason)
    {
        reason = null;
        try
        {
            if (!Directory.Exists(directoryPath))
            {
                reason = "directory_missing_or_unreadable";
                return false;
            }

            using var handle = CreateHandle(
                directoryPath,
                FileReadAttributes,
                ShareRead | ShareWrite | ShareDelete,
                FileFlagBackupSemantics | FileFlagOpenReparsePoint);

            var attributes = GetAttributes(handle);
            if ((attributes & FileAttributeReparsePoint) != 0)
            {
                reason = "reparse_point";
                return false;
            }

            if ((attributes & FileAttributeDirectory) == 0)
            {
                reason = "not_a_directory";
                return false;
            }

            var finalPath = GetFinalPath(handle);
            if (!IsWithinWorkspace(finalPath, workspaceFinalPath))
            {
                reason = "outside_workspace";
                return false;
            }

            return true;
        }
        catch (UnauthorizedAccessException)
        {
            reason = "access_denied";
            return false;
        }
        catch (Win32Exception ex)
        {
            reason = ex.NativeErrorCode == 5 ? "access_denied" : "directory_open_failed";
            return false;
        }
        catch (IOException)
        {
            reason = "directory_open_failed";
            return false;
        }
    }

    public static bool IsRegularFileOrAbsent(
        string filePath,
        string workspaceFinalPath,
        out bool exists,
        out string? reason)
    {
        exists = false;
        reason = null;

        try
        {
            using var handle = CreateHandle(
                filePath,
                FileReadAttributes,
                ShareRead | ShareWrite | ShareDelete,
                FileFlagOpenReparsePoint);

            exists = true;
            var attributes = GetAttributes(handle);
            if ((attributes & FileAttributeReparsePoint) != 0)
            {
                reason = "reparse_point";
                return false;
            }

            if ((attributes & FileAttributeDirectory) != 0)
            {
                reason = "not_a_regular_file";
                return false;
            }

            var info = GetFileInformation(handle);
            if (info.NumberOfLinks != 1)
            {
                reason = "hard_link_or_multiple_links";
                return false;
            }

            if (!IsWithinWorkspace(GetFinalPath(handle), workspaceFinalPath))
            {
                reason = "outside_workspace";
                return false;
            }

            return true;
        }
        catch (Win32Exception ex) when (ex.NativeErrorCode is 2 or 3)
        {
            // ERROR_FILE_NOT_FOUND / ERROR_PATH_NOT_FOUND: safe absence, including
            // the case where OPEN_REPARSE_POINT avoids following a dangling link.
            exists = false;
            return true;
        }
        catch (UnauthorizedAccessException)
        {
            exists = true;
            reason = "access_denied";
            return false;
        }
        catch (Win32Exception ex)
        {
            exists = true;
            reason = ex.NativeErrorCode == 5 ? "access_denied" : "file_open_failed";
            return false;
        }
        catch (IOException)
        {
            exists = true;
            reason = "file_open_failed";
            return false;
        }
    }

    public static VerifiedFileRead ReadRegularFile(
        string filePath,
        string workspaceFinalPath,
        long maxFileBytes)
    {
        try
        {
            using var handle = CreateHandle(
                filePath,
                GenericRead | FileReadAttributes,
                ShareRead | ShareWrite | ShareDelete,
                FileFlagOpenReparsePoint | FileFlagSequentialScan);

            var attributes = GetAttributes(handle);
            if ((attributes & FileAttributeReparsePoint) != 0)
            {
                return new VerifiedFileRead(false, false, 0, null, "reparse_point");
            }

            if ((attributes & FileAttributeDirectory) != 0)
            {
                return new VerifiedFileRead(false, false, 0, null, "not_a_regular_file");
            }

            var finalPath = GetFinalPath(handle);
            if (!IsWithinWorkspace(finalPath, workspaceFinalPath))
            {
                return new VerifiedFileRead(false, false, 0, null, "outside_workspace");
            }

            var before = GetFileInformation(handle);
            if (before.NumberOfLinks != 1)
            {
                return new VerifiedFileRead(false, false, CombineFileSize(before), null, "hard_link_or_multiple_links");
            }

            var sizeBefore = CombineFileSize(before);
            if (sizeBefore > maxFileBytes)
            {
                return new VerifiedFileRead(false, false, sizeBefore, null, "file_too_large");
            }

            using var stream = new FileStream(handle, FileAccess.Read, 128 * 1024, isAsync: false);
            var digest = Convert.ToHexString(SHA256.HashData(stream)).ToLowerInvariant();

            var after = GetFileInformation(stream.SafeFileHandle);
            var finalPathAfterRead = GetFinalPath(stream.SafeFileHandle);
            if (before.NumberOfLinks != after.NumberOfLinks ||
                sizeBefore != CombineFileSize(after) ||
                before.LastWriteTime.dwHighDateTime != after.LastWriteTime.dwHighDateTime ||
                before.LastWriteTime.dwLowDateTime != after.LastWriteTime.dwLowDateTime ||
                !IsWithinWorkspace(finalPathAfterRead, workspaceFinalPath))
            {
                return new VerifiedFileRead(false, true, sizeBefore, null, "file_changed_or_moved_during_read");
            }

            return new VerifiedFileRead(true, false, sizeBefore, digest, null);
        }
        catch (UnauthorizedAccessException)
        {
            return new VerifiedFileRead(false, true, 0, null, "access_denied");
        }
        catch (Win32Exception ex)
        {
            return new VerifiedFileRead(false, true, 0, null, ex.NativeErrorCode == 5 ? "access_denied" : "file_open_failed");
        }
        catch (IOException)
        {
            return new VerifiedFileRead(false, true, 0, null, "file_read_failed");
        }
    }

    private static void RejectReparsePointAncestors(string fullPath, string driveRoot)
    {
        var current = new DirectoryInfo(fullPath);
        while (current is not null)
        {
            var attributes = File.GetAttributes(current.FullName);
            if ((attributes & FileAttributes.ReparsePoint) != 0)
            {
                throw new ArgumentException("Workspace path contains a reparse-point ancestor.", nameof(fullPath));
            }

            if (string.Equals(NormalizePath(current.FullName), NormalizePath(driveRoot), StringComparison.OrdinalIgnoreCase))
            {
                break;
            }

            current = current.Parent;
        }
    }

    private static SafeFileHandle CreateHandle(
        string path,
        uint desiredAccess,
        uint shareMode,
        uint flags)
    {
        var handle = CreateFileW(
            path,
            desiredAccess,
            shareMode,
            IntPtr.Zero,
            OpenExisting,
            flags,
            IntPtr.Zero);

        if (handle.IsInvalid)
        {
            var error = Marshal.GetLastWin32Error();
            handle.Dispose();
            throw new Win32Exception(error);
        }

        return handle;
    }

    private static uint GetAttributes(SafeFileHandle handle)
    {
        if (!GetFileInformationByHandleEx(
                handle,
                FileAttributeTagInfoClass,
                out var info,
                (uint)Marshal.SizeOf<FileAttributeTagInfo>()))
        {
            throw new Win32Exception(Marshal.GetLastWin32Error());
        }

        return info.FileAttributes;
    }

    private static ByHandleFileInformation GetFileInformation(SafeFileHandle handle)
    {
        if (!GetFileInformationByHandle(handle, out var info))
        {
            throw new Win32Exception(Marshal.GetLastWin32Error());
        }

        return info;
    }

    private static string GetFinalPath(SafeFileHandle handle)
    {
        var buffer = new StringBuilder(32768);
        var length = GetFinalPathNameByHandleW(handle, buffer, (uint)buffer.Capacity, 0);
        if (length == 0 || length >= buffer.Capacity)
        {
            throw new Win32Exception(Marshal.GetLastWin32Error());
        }

        return NormalizeFinalPath(buffer.ToString());
    }

    private static bool IsWithinWorkspace(string candidatePath, string workspaceFinalPath)
    {
        var root = NormalizePath(workspaceFinalPath);
        var candidate = NormalizePath(candidatePath);
        if (string.Equals(root, candidate, StringComparison.OrdinalIgnoreCase))
        {
            return true;
        }

        var rootPrefix = root.EndsWith(Path.DirectorySeparatorChar)
            ? root
            : root + Path.DirectorySeparatorChar;
        return candidate.StartsWith(rootPrefix, StringComparison.OrdinalIgnoreCase);
    }

    private static string NormalizePath(string path)
    {
        var full = Path.GetFullPath(path);
        var root = Path.GetPathRoot(full) ?? string.Empty;
        while (full.Length > root.Length &&
               (full.EndsWith(Path.DirectorySeparatorChar) || full.EndsWith(Path.AltDirectorySeparatorChar)))
        {
            full = full[..^1];
        }

        return full;
    }

    private static string NormalizeFinalPath(string path)
    {
        if (path.StartsWith(@"\\?\UNC\", StringComparison.OrdinalIgnoreCase))
        {
            return @"\\" + path[8..];
        }

        if (path.StartsWith(@"\\?\", StringComparison.OrdinalIgnoreCase))
        {
            return path[4..];
        }

        return NormalizePath(path);
    }

    private static long CombineFileSize(ByHandleFileInformation info) =>
        ((long)info.FileSizeHigh << 32) | info.FileSizeLow;

    [StructLayout(LayoutKind.Sequential)]
    private struct FileAttributeTagInfo
    {
        public uint FileAttributes;
        public uint ReparseTag;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct ByHandleFileInformation
    {
        public uint FileAttributes;
        public FILETIME CreationTime;
        public FILETIME LastAccessTime;
        public FILETIME LastWriteTime;
        public uint VolumeSerialNumber;
        public uint FileSizeHigh;
        public uint FileSizeLow;
        public uint NumberOfLinks;
        public uint FileIndexHigh;
        public uint FileIndexLow;
    }

    [DllImport("kernel32.dll", EntryPoint = "CreateFileW", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern SafeFileHandle CreateFileW(
        string fileName,
        uint desiredAccess,
        uint shareMode,
        IntPtr securityAttributes,
        uint creationDisposition,
        uint flagsAndAttributes,
        IntPtr templateFile);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetFileInformationByHandleEx(
        SafeFileHandle hFile,
        int fileInformationClass,
        out FileAttributeTagInfo lpFileInformation,
        uint dwBufferSize);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetFileInformationByHandle(
        SafeFileHandle hFile,
        out ByHandleFileInformation lpFileInformation);

    [DllImport("kernel32.dll", EntryPoint = "GetFinalPathNameByHandleW", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern uint GetFinalPathNameByHandleW(
        SafeFileHandle hFile,
        StringBuilder lpszFilePath,
        uint cchFilePath,
        uint dwFlags);
    public static VerifiedTextRead ReadVerifiedUtf8File(
        string filePath,
        string workspaceFinalPath,
        long maxFileBytes,
        string expectedSha256)
    {
        try
        {
            using var handle = CreateHandle(
                filePath,
                GenericRead | FileReadAttributes,
                ShareRead | ShareWrite | ShareDelete,
                FileFlagOpenReparsePoint | FileFlagSequentialScan);

            var attributes = GetAttributes(handle);
            if ((attributes & FileAttributeReparsePoint) != 0 ||
                (attributes & FileAttributeDirectory) != 0)
            {
                return new VerifiedTextRead(false, null, null, "not_a_regular_file", 0);
            }

            var finalPath = GetFinalPath(handle);
            if (!IsWithinWorkspace(finalPath, workspaceFinalPath))
            {
                return new VerifiedTextRead(false, null, null, "outside_workspace", 0);
            }

            var before = GetFileInformation(handle);
            if (before.NumberOfLinks != 1)
            {
                return new VerifiedTextRead(false, null, null, "hard_link_or_multiple_links", 0);
            }

            var sizeBefore = CombineFileSize(before);
            if (sizeBefore > maxFileBytes || sizeBefore > int.MaxValue)
            {
                return new VerifiedTextRead(false, null, null, "file_too_large", 0);
            }

            using var stream = new FileStream(handle, FileAccess.Read, 128 * 1024, isAsync: false);
            var buffer = new byte[(int)sizeBefore];
            var offset = 0;
            while (offset < buffer.Length)
            {
                var read = stream.Read(buffer, offset, buffer.Length - offset);
                if (read == 0)
                {
                    return new VerifiedTextRead(false, null, null, "file_changed_during_read", 0);
                }

                offset += read;
            }

            if (stream.ReadByte() != -1)
            {
                return new VerifiedTextRead(false, null, null, "file_changed_during_read", 0);
            }

            var after = GetFileInformation(stream.SafeFileHandle);
            var finalPathAfterRead = GetFinalPath(stream.SafeFileHandle);
            if (before.NumberOfLinks != after.NumberOfLinks ||
                sizeBefore != CombineFileSize(after) ||
                before.LastWriteTime.dwHighDateTime != after.LastWriteTime.dwHighDateTime ||
                before.LastWriteTime.dwLowDateTime != after.LastWriteTime.dwLowDateTime ||
                !IsWithinWorkspace(finalPathAfterRead, workspaceFinalPath))
            {
                return new VerifiedTextRead(false, null, null, "file_changed_or_moved_during_read", 0);
            }

            var digest = Convert.ToHexString(SHA256.HashData(buffer)).ToLowerInvariant();
            if (!string.Equals(digest, expectedSha256, StringComparison.Ordinal))
            {
                return new VerifiedTextRead(false, null, digest, "snapshot_hash_mismatch", 0);
            }

            var encoding = new UTF8Encoding(encoderShouldEmitUTF8Identifier: false, throwOnInvalidBytes: true);
            var bytePreambleLength = buffer.AsSpan().StartsWith(new byte[] { 0xEF, 0xBB, 0xBF }) ? 3 : 0;
            var text = encoding.GetString(buffer, bytePreambleLength, buffer.Length - bytePreambleLength);
            return new VerifiedTextRead(true, text, digest, null, bytePreambleLength);
        }
        catch (UnauthorizedAccessException)
        {
            return new VerifiedTextRead(false, null, null, "access_denied", 0);
        }
        catch (DecoderFallbackException)
        {
            return new VerifiedTextRead(false, null, null, "invalid_utf8", 0);
        }
        catch (Win32Exception ex)
        {
            return new VerifiedTextRead(false, null, null, ex.NativeErrorCode == 5 ? "access_denied" : "file_open_failed", 0);
        }
        catch (IOException)
        {
            return new VerifiedTextRead(false, null, null, "file_read_failed", 0);
        }
    }

}
