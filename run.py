"""Abre o Mega Log (também é o ponto de entrada do PyInstaller)."""
import multiprocessing
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()
    if "--version" in sys.argv:
        from megalog import __version__
        print(__version__)
        sys.exit(0)
    if "--teste" in sys.argv:  # usado no build para conferir o executável
        from megalog.core import config, ingest, metadados, util
        cfg = config.carregar()
        from megalog.core import atualizador
        atualizador._contexto_ssl()  # certificados HTTPS embutidos (atualização automática)
        print("ok", util.algoritmo_disponivel("auto"), metadados.achar_ffprobe(cfg) or "sem-ffprobe")
        sys.exit(0)
    from megalog.gui.app import rodar
    sys.exit(rodar())
