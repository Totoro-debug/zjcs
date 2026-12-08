# Create a dedicated non-input desktop, then use the existing guarded launcher
# inside it. No input-desktop switch or thread-desktop mutation is exposed.
if (-not ('Zjcs.ValidationDesktop' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;

namespace Zjcs {
    public static class ValidationDesktop {
        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        struct StartupInfo {
            public int Size;
            public string Reserved, Desktop, Title;
            public int X, Y, XSize, YSize, XChars, YChars, Fill;
            public uint Flags;
            public short Show, ReservedBytes;
            public IntPtr ReservedPointer, Input, Output, Error;
        }
        [StructLayout(LayoutKind.Sequential)]
        struct ProcessInfo {
            public IntPtr Process, Thread;
            public uint ProcessId, ThreadId;
        }
        [DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        static extern IntPtr CreateDesktop(string name, IntPtr device, IntPtr mode, uint flags, uint access, IntPtr security);
        [DllImport("user32.dll", SetLastError = true)] static extern bool CloseDesktop(IntPtr desktop);
        [DllImport("user32.dll", SetLastError = true)] static extern IntPtr OpenInputDesktop(uint flags, bool inherit, uint access);
        [DllImport("user32.dll")] static extern IntPtr GetProcessWindowStation();
        [DllImport("kernel32.dll")] static extern uint GetCurrentThreadId();
        [DllImport("user32.dll")] static extern IntPtr GetThreadDesktop(uint thread);
        [DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        static extern bool GetUserObjectInformation(IntPtr handle, int index, StringBuilder name, int bytes, out int needed);
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        static extern bool CreateProcess(string application, StringBuilder command, IntPtr processSecurity,
            IntPtr threadSecurity, bool inherit, uint flags, IntPtr environment, string directory,
            ref StartupInfo startup, out ProcessInfo process);
        [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);
        [DllImport("kernel32.dll")] static extern uint WaitForSingleObject(IntPtr handle, uint milliseconds);
        [DllImport("kernel32.dll")] static extern bool GetExitCodeProcess(IntPtr process, out uint exitCode);
        [DllImport("kernel32.dll")] static extern bool TerminateProcess(IntPtr process, uint exitCode);

        static string Name(IntPtr handle) {
            if (handle == IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error());
            int needed;
            var name = new StringBuilder(256);
            if (!GetUserObjectInformation(handle, 2, name, name.Capacity * 2, out needed))
                throw new Win32Exception(Marshal.GetLastWin32Error());
            return name.ToString();
        }
        public static string CurrentName { get { return Name(GetThreadDesktop(GetCurrentThreadId())); } }
        public static string InputName {
            get {
                var desktop = OpenInputDesktop(0, false, 1);
                if (desktop == IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error());
                try { return Name(desktop); } finally { CloseDesktop(desktop); }
            }
        }
        static string Quote(string path) {
            if (path.IndexOf('"') >= 0 || path.EndsWith("\\", StringComparison.Ordinal))
                throw new ArgumentException("Expected an absolute file path.");
            return "\"" + path + "\"";
        }
        public static int Start(string desktopName, string worker, string config, string status) {
            if (!Regex.IsMatch(desktopName, @"^Zjcs\.Validation\.[a-f0-9]{32}$"))
                throw new ArgumentException("Use a unique dedicated validation desktop.");
            if (!File.Exists(worker) || !File.Exists(config)) throw new FileNotFoundException();
            var desktop = CreateDesktop(desktopName, IntPtr.Zero, IntPtr.Zero, 0, 0x10000000, IntPtr.Zero);
            if (desktop == IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error());
            try {
                if (String.Equals(Name(desktop), InputName, StringComparison.OrdinalIgnoreCase))
                    throw new InvalidOperationException("Validation requires a non-input desktop.");
                string engine = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe");
                var startup = new StartupInfo {
                    Size = Marshal.SizeOf(typeof(StartupInfo)), Desktop = Name(GetProcessWindowStation()) + "\\" + desktopName,
                    Flags = 1, Show = 0
                };
                ProcessInfo process;
                var command = new StringBuilder(Quote(engine) + " -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "
                    + Quote(worker) + " -ConfigPath " + Quote(config));
                if (!CreateProcess(engine, command, IntPtr.Zero, IntPtr.Zero, false, 0x08000000,
                    IntPtr.Zero, Path.GetDirectoryName(worker), ref startup, out process))
                    throw new Win32Exception(Marshal.GetLastWin32Error());
                try {
                    // A new process opens its startup desktop during GUI DLL
                    // initialization, after CreateProcess returns. Keep our
                    // desktop handle until the worker has verified its own
                    // thread desktop; otherwise that desktop can disappear.
                    var until = DateTime.UtcNow.AddSeconds(30);
                    while (!File.Exists(status) && DateTime.UtcNow < until
                        && WaitForSingleObject(process.Process, 50) == 0x102) { }
                    if (!File.Exists(status)) {
                        uint code;
                        if (WaitForSingleObject(process.Process, 0) == 0x102) {
                            TerminateProcess(process.Process, 1);
                            WaitForSingleObject(process.Process, 1000);
                            throw new TimeoutException("Isolated worker did not verify its startup desktop.");
                        }
                        if (!GetExitCodeProcess(process.Process, out code)) throw new Win32Exception(Marshal.GetLastWin32Error());
                        throw new InvalidOperationException("Isolated worker exited before desktop verification: 0x" + code.ToString("X8"));
                    }
                    return checked((int)process.ProcessId);
                }
                finally { CloseHandle(process.Thread); CloseHandle(process.Process); }
            } finally { CloseDesktop(desktop); }
        }
    }
}
'@
}

function Write-UnityIsolatedDesktopState([string]$Path, $State) {
    $json = $State | ConvertTo-Json -Depth 4
    for ($attempt = 0; ; $attempt++) {
        try {
            [IO.File]::WriteAllText($Path, $json, [Text.UTF8Encoding]::new($false))
            return
        } catch [IO.IOException] {
            if ($attempt -ge 99) { throw }
            Start-Sleep -Milliseconds 50
        }
    }
}

function Start-UnityOnIsolatedDesktop {
    [CmdletBinding(DefaultParameterSetName = 'Run')]
    param(
        [Parameter(Mandatory)][string]$Workspace,
        [string]$RepositoryRoot,
        [Parameter(Mandatory, ParameterSetName = 'Run')][string]$Editor,
        [Parameter(Mandatory, ParameterSetName = 'Run')][string[]]$ArgumentList,
        [Parameter(Mandatory, ParameterSetName = 'Probe')][switch]$Probe
    )
    $repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
    $sourceRepository = if ($RepositoryRoot) { [IO.Path]::GetFullPath($RepositoryRoot) } else { $repository }
    if (-not (Test-Path -LiteralPath $sourceRepository -PathType Container)) {
        throw 'The source repository root does not exist.'
    }
    $work = [IO.Path]::GetFullPath($Workspace)
    $validationRoot = [IO.Path]::GetFullPath((Join-Path $repository 'output/validation'))
    if ([IO.Path]::GetDirectoryName($work) -ne $validationRoot -or
        -not (Test-Path -LiteralPath (Join-Path $work '.zjcs-validation.json') -PathType Leaf)) {
        throw 'Use an owned validation workspace directly under output/validation.'
    }
    $token = [guid]::NewGuid().ToString('N')
    $desktop = 'Zjcs.Validation.' + $token
    $prefix = Join-Path $work ('unity-desktop-' + $token)
    $configPath = $prefix + '.json'
    $workerPath = $prefix + '.ps1'
    $statusPath = $prefix + '-status.json'
    $config = @{
        Mode = $(if ($Probe) { 'Probe' } else { 'Run' })
        Desktop = $desktop; Workspace = $work; Repository = $sourceRepository
        Helper = $MyInvocation.MyCommand.ScriptBlock.File
        Guard = (Join-Path $PSScriptRoot 'unity_internal_display.ps1')
        Editor = $Editor; Arguments = @($ArgumentList)
        Status = $statusPath; Log = $prefix + '-worker.log'
    }
    [IO.File]::WriteAllText($configPath, ($config | ConvertTo-Json -Depth 4), [Text.UTF8Encoding]::new($false))
    $worker = @'
param([Parameter(Mandatory)][string]$ConfigPath)
$ErrorActionPreference = 'Stop'
$config = [IO.File]::ReadAllText($ConfigPath) | ConvertFrom-Json
$state = @{ Phase = 'checking'; WorkerId = $PID; Desktop = $config.Desktop }
function Save-State {
    Write-UnityIsolatedDesktopState -Path $config.Status -State $state
}
try {
    . $config.Helper
    . $config.Guard
    $state.CurrentDesktop = [Zjcs.ValidationDesktop]::CurrentName
    $state.InputDesktop = [Zjcs.ValidationDesktop]::InputName
    if ($state.CurrentDesktop -ne $config.Desktop) { throw 'Worker desktop differs from its dedicated launch target.' }
    [Zjcs.UnityDisplay]::AssertNonInputDesktop()
    $env:ZJCS_VALIDATION_DIR = $config.Workspace
    $env:ZJCS_REPOSITORY_ROOT = $config.Repository
    $state.RepositoryRoot = $env:ZJCS_REPOSITORY_ROOT
    Save-State
    if ($config.Mode -eq 'Probe') {
        $state.Phase = 'completed'; $state.ExitCode = 0; Save-State; exit 0
    }
    $unity = Start-UnityOnInternalDisplay -Editor $config.Editor -ArgumentList ([string[]]$config.Arguments) 6>> $config.Log
    $state.UnityId = $unity.Id; $state.Phase = 'running'; Save-State
    $unity.WaitForExit()
    $state.ExitCode = $unity.ExitCode; $state.Phase = 'completed'; Save-State
    exit $state.ExitCode
} catch {
    $state.Phase = 'failed'; $state.Error = $_.Exception.ToString(); $state.ExitCode = 1; Save-State; exit 1
}
'@
    [IO.File]::WriteAllText($workerPath, $worker, [Text.UTF8Encoding]::new($false))
    $workerId = [Zjcs.ValidationDesktop]::Start($desktop, $workerPath, $configPath, $statusPath)
    [pscustomobject]@{ WorkerId = $workerId; Desktop = $desktop; StatusPath = $statusPath }
}

function Wait-UnityOnIsolatedDesktop($Launch, [string]$Log, [int]$TimeoutMinutes = 30) {
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $prioritized = $false
    $lastLogCheck = -10.0
    $lastWorkerSeen = 0.0
    try {
        while ($true) {
            $state = $null
            try { $state = [IO.File]::ReadAllText($Launch.StatusPath) | ConvertFrom-Json } catch { }
            if ($state) {
                if ($state.Phase -eq 'failed') { throw $state.Error }
                if ($state.WorkerId -ne $Launch.WorkerId -or $state.CurrentDesktop -ne $Launch.Desktop -or
                    $state.CurrentDesktop -eq $state.InputDesktop) { throw 'Unity validation desktop identity changed.' }
                if ($state.Phase -eq 'completed') { return $state }
                if ($state.UnityId -and -not $prioritized) {
                    $native = Get-Process -Id $state.UnityId -ErrorAction SilentlyContinue
                    if ($native) {
                        try { $native.PriorityClass = 'BelowNormal' }
                        catch { if (-not $native.HasExited) { throw } }
                        $prioritized = $true
                    }
                }
            }
            $worker = Get-Process -Id $Launch.WorkerId -ErrorAction SilentlyContinue
            if ($worker) { $lastWorkerSeen = $timer.Elapsed.TotalSeconds }
            elseif ($timer.Elapsed.TotalSeconds - $lastWorkerSeen -gt 2) { throw 'Unity validation worker exited without a terminal result.' }
            $compilerFailed = $false
            if ($timer.Elapsed.TotalSeconds - $lastLogCheck -ge 10) {
                $lastLogCheck = $timer.Elapsed.TotalSeconds
                $compilerFailed = (Test-Path -LiteralPath $Log) -and
                    (Select-String -LiteralPath $Log -Pattern 'error CS\d+|Scripts have compiler errors' -Quiet)
            }
            if ($timer.Elapsed.TotalMinutes -gt $TimeoutMinutes -or $compilerFailed) {
                throw "Unity validation stopped after timeout or compiler failure: $Log"
            }
            Start-Sleep -Milliseconds 500
        }
    } catch {
        $logKey = $Log.Replace('\','/')
        Get-CimInstance Win32_Process -Filter "ParentProcessId=$($Launch.WorkerId)" -ErrorAction SilentlyContinue |
            Where-Object { $_.CommandLine -and $_.CommandLine.Replace('\','/').Contains($logKey) } |
            ForEach-Object { Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }
        $configPath = $Launch.StatusPath.Replace('-status.json','.json')
        $worker = Get-CimInstance Win32_Process -Filter "ProcessId=$($Launch.WorkerId)" -ErrorAction SilentlyContinue
        if ($worker -and $worker.CommandLine -and $worker.CommandLine.Contains($configPath)) {
            Stop-Process -Id $Launch.WorkerId -ErrorAction SilentlyContinue
        }
        throw
    }
}
