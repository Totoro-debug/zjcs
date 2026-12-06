"""Run a validation launcher on a private, non-input Windows desktop.

The desktop is never switched to. The launched script still uses the normal
Unity internal-display guard and owns all child-process cleanup.
"""
import argparse
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import subprocess
import sys
import uuid

from official_apk import ROOT


class SECURITY_ATTRIBUTES(ctypes.Structure):
    _fields_ = [('nLength', wintypes.DWORD), ('lpSecurityDescriptor', wintypes.LPVOID),
                ('bInheritHandle', wintypes.BOOL)]


class STARTUPINFO(ctypes.Structure):
    _fields_ = [('cb', wintypes.DWORD), ('lpReserved', wintypes.LPWSTR), ('lpDesktop', wintypes.LPWSTR),
                ('lpTitle', wintypes.LPWSTR), ('dwX', wintypes.DWORD), ('dwY', wintypes.DWORD),
                ('dwXSize', wintypes.DWORD), ('dwYSize', wintypes.DWORD), ('dwXCountChars', wintypes.DWORD),
                ('dwYCountChars', wintypes.DWORD), ('dwFillAttribute', wintypes.DWORD), ('dwFlags', wintypes.DWORD),
                ('wShowWindow', wintypes.WORD), ('cbReserved2', wintypes.WORD), ('lpReserved2', ctypes.c_void_p),
                ('hStdInput', wintypes.HANDLE), ('hStdOutput', wintypes.HANDLE), ('hStdError', wintypes.HANDLE)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [('hProcess', wintypes.HANDLE), ('hThread', wintypes.HANDLE),
                ('dwProcessId', wintypes.DWORD), ('dwThreadId', wintypes.DWORD)]


def run(work, script, retry):
    if sys.platform != 'win32':
        raise RuntimeError('A private Windows desktop is required.')
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    script = script.resolve()
    assert script.parent == (ROOT / 'scripts').resolve() and script.suffix == '.ps1'
    user32, kernel = ctypes.WinDLL('user32', use_last_error=True), ctypes.WinDLL('kernel32', use_last_error=True)
    user32.CreateDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPVOID,
                                      wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(SECURITY_ATTRIBUTES)]
    user32.CreateDesktopW.restype = wintypes.HANDLE
    user32.CloseDesktop.argtypes = [wintypes.HANDLE]
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                   ctypes.POINTER(SECURITY_ATTRIBUTES), wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateProcessW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p, ctypes.c_void_p,
        wintypes.BOOL, wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.POINTER(STARTUPINFO),
        ctypes.POINTER(PROCESS_INFORMATION)]
    kernel.CreateProcessW.restype = wintypes.BOOL
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    name = 'Zjcs.Validation.' + uuid.uuid4().hex
    desktop = user32.CreateDesktopW(name, None, None, 0, 0x10000000, None)
    if not desktop:
        raise ctypes.WinError(ctypes.get_last_error())
    attrs = SECURITY_ATTRIBUTES(ctypes.sizeof(SECURITY_ATTRIBUTES), None, True)
    log = work / ('desktop-launch-' + uuid.uuid4().hex + '.log')
    stdout = kernel.CreateFileW(str(log), 0x40000000, 1, ctypes.byref(attrs), 1, 0x80, None)
    stdin = kernel.CreateFileW('NUL', 0x80000000, 3, ctypes.byref(attrs), 3, 0x80, None)
    invalid = ctypes.c_void_p(-1).value
    if stdout == invalid or stdin == invalid:
        raise ctypes.WinError(ctypes.get_last_error())
    info = STARTUPINFO()
    info.cb = ctypes.sizeof(info)
    info.lpDesktop = name
    info.dwFlags = 0x00000101  # STARTF_USESTDHANDLES | STARTF_USESHOWWINDOW
    info.wShowWindow = 0
    info.hStdInput, info.hStdOutput, info.hStdError = stdin, stdout, stdout
    process = PROCESS_INFORMATION()
    command = ['pwsh.exe', '-NoProfile', '-File', str(script), '-Workspace', str(work)]
    if retry:
        command.append('-Retry')
    command_line = ctypes.create_unicode_buffer(subprocess.list2cmdline(command))
    try:
        if not kernel.CreateProcessW(None, command_line, None, None, True, 0x08000000,
                                     None, str(ROOT), ctypes.byref(info), ctypes.byref(process)):
            raise ctypes.WinError(ctypes.get_last_error())
        print('Started guarded validation on private non-input desktop:', name, 'launcher PID:', process.dwProcessId,
              'log:', log, flush=True)
        while kernel.WaitForSingleObject(process.hProcess, 10000) == 0x102:
            pass
        result = wintypes.DWORD()
        if not kernel.GetExitCodeProcess(process.hProcess, ctypes.byref(result)):
            raise ctypes.WinError(ctypes.get_last_error())
        print('Private validation launcher exited:', result.value, flush=True)
        if result.value:
            details = log.read_text('utf8', errors='replace')[-5000:]
            encoding = sys.stdout.encoding or 'utf8'
            print(details.encode(encoding, errors='backslashreplace').decode(encoding), flush=True)
            raise SystemExit(result.value)
    finally:
        if process.hThread:
            kernel.CloseHandle(process.hThread)
        if process.hProcess:
            kernel.CloseHandle(process.hProcess)
        kernel.CloseHandle(stdin)
        kernel.CloseHandle(stdout)
        user32.CloseDesktop(desktop)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--script', required=True, type=Path)
    parser.add_argument('--retry', action='store_true')
    args = parser.parse_args()
    run(args.work, args.script, args.retry)
