# vigilante8-nx: on Windows, another program (VS Code's C++ extension, the search indexer, an antivirus) can hold a
# freshly generated file open for a moment, and open(path, 'w') then fails with PermissionError (seen twice in
# tools/loop_barriers.py on app/generated, 2026-12-19). With this folder on PYTHONPATH, every open() for writing
# retries for up to ~30 s before giving up. It changes nothing else. Use: tools\post_codegen_win.bat.
import builtins, time, os
if os.name == 'nt':
    _open = builtins.open
    def _retry_open(file, mode='r', *a, **k):
        if not any(c in mode for c in 'wax+'):
            return _open(file, mode, *a, **k)
        for i in range(60):
            try:
                return _open(file, mode, *a, **k)
            except PermissionError:
                if i == 59:
                    raise
                time.sleep(0.5)
    builtins.open = _retry_open
