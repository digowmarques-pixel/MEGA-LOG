"""Integração com o sistema: não deixar o computador dormir, ejetar cartão, abrir pastas."""
import os
import platform
import subprocess
import threading

_SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class SemSuspensao:
    """Enquanto houver descarga, o computador não entra em repouso (Mac: caffeinate; Windows: API)."""

    def __init__(self):
        self._n = 0
        self._trava = threading.Lock()
        self._proc = None

    def __enter__(self):
        with self._trava:
            self._n += 1
            if self._n == 1:
                self._ligar()
        return self

    def __exit__(self, *a):
        with self._trava:
            self._n -= 1
            if self._n == 0:
                self._desligar()

    def _ligar(self):
        try:
            if platform.system() == "Darwin":
                self._proc = subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
            elif platform.system() == "Windows":
                import ctypes
                ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
                ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
        except Exception:
            pass

    def _desligar(self):
        try:
            if self._proc:
                self._proc.terminate()
                self._proc = None
            elif platform.system() == "Windows":
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
        except Exception:
            pass


SEM_SUSPENSAO = SemSuspensao()


def ejetar(caminho):
    """Ejeta o cartão com segurança. Retorna (ok, mensagem)."""
    so = platform.system()
    try:
        if so == "Darwin":
            r = subprocess.run(["diskutil", "eject", caminho], capture_output=True, text=True, timeout=60)
            return r.returncode == 0, (r.stdout or r.stderr).strip()
        if so == "Windows":
            letra = os.path.splitdrive(caminho)[0] or caminho[:2]
            ps = (f"$s=New-Object -comObject Shell.Application;"
                  f"$s.Namespace(17).ParseName('{letra}').InvokeVerb('Eject')")
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                               timeout=60, creationflags=_SEM_JANELA)
            return r.returncode == 0, "Cartão ejetado." if r.returncode == 0 else r.stderr.strip()
        r = subprocess.run(["umount", caminho], capture_output=True, text=True, timeout=60)
        return r.returncode == 0, r.stderr.strip()
    except Exception as e:
        return False, str(e)


def som(ok=True):
    """Toca um som do sistema ao terminar uma descarga."""
    try:
        so = platform.system()
        if so == "Darwin":
            arq = "/System/Library/Sounds/Glass.aiff" if ok else "/System/Library/Sounds/Basso.aiff"
            subprocess.Popen(["afplay", arq])
        elif so == "Windows":
            import winsound
            winsound.MessageBeep(winsound.MB_OK if ok else winsound.MB_ICONHAND)
    except Exception:
        pass
