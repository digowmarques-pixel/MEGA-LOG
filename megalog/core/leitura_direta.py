"""Leitura sem o cache do Windows (FILE_FLAG_NO_BUFFERING).

Sem isso, reler um arquivo que acabou de ser gravado pode devolver o que está na memória do
computador, e não o que foi mesmo para o disco/NAS — e um defeito de gravação passaria na conferência."""
import ctypes
import mmap

GENERIC_READ = 0x80000000
COMPARTILHAR = 0x1 | 0x2 | 0x4       # leitura, escrita, exclusão
ABRIR_EXISTENTE = 3
SEM_BUFFER = 0x20000000              # FILE_FLAG_NO_BUFFERING
SEQUENCIAL = 0x08000000              # FILE_FLAG_SEQUENTIAL_SCAN
ERRO_PARAMETRO, ERRO_FIM, ERRO_NAO_SUPORTADO = 87, 38, 50
INVALIDO = ctypes.c_void_p(-1).value


class SemLeituraDireta(Exception):
    """Este disco/NAS não aceita leitura sem cache."""


def _kernel32():
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = ctypes.c_void_p
    k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                              wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    k.ReadFile.restype = wintypes.BOOL
    k.ReadFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD,
                           ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    return k


def blocos(caminho, tamanho_bloco):
    """Gera os blocos do arquivo lidos direto do disco. Levanta SemLeituraDireta, sempre antes do
    primeiro bloco, se o sistema não aceitar; OSError se a leitura falhar no meio."""
    from ctypes import wintypes
    k = _kernel32()
    h = k.CreateFileW(caminho, GENERIC_READ, COMPARTILHAR, None, ABRIR_EXISTENTE, SEM_BUFFER | SEQUENCIAL, None)
    if h is None or h == INVALIDO:
        raise SemLeituraDireta(ctypes.get_last_error())
    # a leitura sem cache exige memória alinhada; o mmap anônimo começa sempre no início de uma página
    memoria = mmap.mmap(-1, tamanho_bloco)
    apontador = ctypes.c_char.from_buffer(memoria)
    try:
        primeiro = True
        while True:
            lidos = wintypes.DWORD(0)
            if not k.ReadFile(h, ctypes.addressof(apontador), tamanho_bloco, ctypes.byref(lidos), None):
                erro = ctypes.get_last_error()
                if erro == ERRO_FIM:
                    return
                if primeiro and erro in (ERRO_PARAMETRO, ERRO_NAO_SUPORTADO):
                    raise SemLeituraDireta(erro)
                raise ctypes.WinError(erro)
            if not lidos.value:
                return
            primeiro = False
            yield memoria[:lidos.value]
            if lidos.value < tamanho_bloco:
                return  # fim do arquivo (a posição deixou de ser alinhada)
    finally:
        del apontador
        memoria.close()
        k.CloseHandle(h)
