import os
import shutil
import xml.etree.ElementTree as ET

from megalog.core import cameras, ingest, painel, validar


def descarregar(amb, cartao, camera="CAM 01", classe=ingest.Ingest, **extra):
    dados = {"fonte": str(amb["cartoes"] / cartao), "trabalho": "Comercial Teste", "camera": camera,
             "diaria": "1", "responsavel": "QA", **extra}
    pre = ingest.pre_checar(dados, amb["cfg"])
    if not pre["pode_iniciar"]:
        return pre, None
    job = classe(pre["dados"], amb["cfg"], dados["fonte"], extra.get("retomar_pasta"), pre["mensagens"])
    job.thread.start()
    job.thread.join(60)
    return pre, job


def test_deteccao_cameras(ambiente):
    for nome, fab in (("SONY", "Sony"), ("LUMIX", "Panasonic"), ("BMPCC", "Blackmagic"), ("DJI", "DJI")):
        arqs, _ = ingest.escanear(str(ambiente["cartoes"] / nome))
        assert cameras.detectar([a["rel"] for a in arqs])["fabricante"] == fab


def test_ignora_lixo_do_sistema(ambiente):
    arqs, _ = ingest.escanear(str(ambiente["cartoes"] / "SONY"))
    nomes = {os.path.basename(a["rel"]) for a in arqs}
    assert ".DS_Store" not in nomes and "._C0001.MP4" not in nomes


def test_descarga_ok_gera_tudo(ambiente):
    pre, job = descarregar(ambiente, "SONY")
    assert job.status in ("ok", "aviso"), job.mensagens
    destino = ambiente["nas"] / "COMERCIAL TESTE" / "CAM 01" / pre["pasta_cartao"]
    # padrão: só a pasta dos clipes, sem o caminho do cartão
    assert (destino / "C0001.MP4").exists() and (destino / "C0001M01.XML").exists()
    assert not (destino / "PRIVATE").exists() and not (destino / "MEDIAPRO.XML").exists()
    assert (destino / "_RELATORIO/relatorio.html").exists()
    assert (ambiente["nas"] / "COMERCIAL TESTE/_LOG/ingest_log.csv").exists()
    mhls = [f for f in os.listdir(destino) if f.endswith(".mhl")]
    assert len(mhls) == 1
    raiz = ET.parse(destino / mhls[0]).getroot()
    assert [h.find("file").text for h in raiz.findall("hash")] == ["C0001.MP4", "C0001M01.XML", "C0002.MP4", "C0002M01.XML"]
    assert all(a["verificado"] == [True] for a in job.arquivos)


def test_bloqueia_clipe_zero_bytes(ambiente):
    open(ambiente["cartoes"] / "DJI/DCIM/100MEDIA/DJI_0002.MP4", "wb").close()
    pre, job = descarregar(ambiente, "DJI", "DRONE")
    assert job is None and not pre["pode_iniciar"]


def test_detecta_copia_corrompida(ambiente):
    class Corrompe(ingest.Ingest):
        def _copiar(self, src, alvos):
            h = super()._copiar(src, alvos)
            if src.endswith("P1000001.MOV"):
                with open(alvos[0], "r+b") as f:
                    f.seek(500)
                    b = f.read(1)
                    f.seek(500)
                    f.write(bytes([b[0] ^ 0xFF]))
            return h
    _, job = descarregar(ambiente, "LUMIX", classe=Corrompe)
    assert job.status == "erro"
    assert any("NÃO CONFERE" in m["texto"] for m in job.mensagens)


def test_cartao_repetido_e_camera_trocada(ambiente):
    descarregar(ambiente, "SONY")
    pre = ingest.pre_checar({"fonte": str(ambiente["cartoes"] / "SONY"), "trabalho": "COMERCIAL TESTE",
                             "camera": "DRONE", "diaria": "D01", "responsavel": "QA"}, ambiente["cfg"])
    textos = " ".join(m["texto"] for m in pre["mensagens"])
    assert "JÁ FOI descarregado" in textos and "DRONE" in textos


def test_cartao_removido_no_meio(ambiente):
    copia = ambiente["cartoes"] / "SONY_TEMP"
    shutil.copytree(ambiente["cartoes"] / "SONY", copia)

    class Remove(ingest.Ingest):
        n = 0

        def _copiar(self, src, alvos):
            Remove.n += 1
            if Remove.n == 2:
                shutil.rmtree(copia)
            return super()._copiar(src, alvos)
    _, job = descarregar(ambiente, "SONY_TEMP", classe=Remove)
    assert job.status == "erro"
    assert any("removido" in m["texto"] for m in job.mensagens)


def test_cancelar_e_retomar(ambiente):
    class Cancela(ingest.Ingest):
        def _copiar(self, src, alvos):
            r = super()._copiar(src, alvos)
            self.cancelar()
            return r
    pre, job = descarregar(ambiente, "SONY", classe=Cancela)
    assert job.status == "cancelado"
    pre2 = ingest.pre_checar({"fonte": str(ambiente["cartoes"] / "SONY"), "trabalho": "COMERCIAL TESTE",
                              "camera": "CAM 01", "diaria": "D01", "responsavel": "QA"}, ambiente["cfg"])
    pasta = pre2["duplicados"][0]["pasta_cartao"]
    _, job2 = descarregar(ambiente, "SONY", retomar_pasta=pasta)
    assert job2.status in ("ok", "aviso") and job2.pasta_cartao == pasta
    assert any(a.get("retomado") for a in job2.arquivos)
    # o painel considera só o registro mais recente da pasta
    p = painel.montar(ambiente["cfg"], forcar=True)
    assert [c["status"] for c in p["cartoes"] if c["pasta_cartao"] == pasta] == [job2.status]


def test_validacao_nomes():
    cfg = {"campos_obrigatorios": ["trabalho", "camera", "diaria", "responsavel"], "cameras": ["CAM 01"]}
    d, m = validar.validar({"trabalho": "coca cola", "camera": "CAM 01", "diaria": "3", "responsavel": "x"},
                           cfg, ["COCA-COLA"])
    assert d["trabalho"] == "COCA-COLA" and d["diaria"] == "D03"
    _, m = validar.validar({"trabalho": "a/b", "camera": "CAM 09", "diaria": "", "responsavel": ""}, cfg, [])
    assert sum(1 for x in m if x["nivel"] == "erro") >= 3  # trabalho com "/", câmera fora da lista, responsável


def test_painel_e_busca(ambiente):
    descarregar(ambiente, "SONY")
    descarregar(ambiente, "BMPCC", "CAM 02")
    p = painel.montar(ambiente["cfg"], forcar=True)
    assert p["trabalhos"][0]["cartoes"] == 2
    assert painel.buscar(ambiente["cfg"], "C0002.MP4")[0]["camera"] == "CAM 01"


def test_modo_cartao_completo(ambiente):
    ambiente["cfg"]["modo_copia"] = "completo"  # noqa
    pre, job = descarregar(ambiente, "SONY")
    destino = ambiente["nas"] / "COMERCIAL TESTE" / "CAM 01" / pre["pasta_cartao"]
    assert job.status in ("ok", "aviso")
    assert (destino / "PRIVATE/M4ROOT/CLIP/C0001.MP4").exists() and (destino / "PRIVATE/M4ROOT/MEDIAPRO.XML").exists()


def test_pasta_dos_clipes_por_camera(ambiente):
    from conftest import arq, video
    l = ambiente["cartoes"] / "LUMIX"
    video(str(l / "DCIM/101_PANA/P1000001.MOV"))        # mesmo nome em outra pasta
    arq(str(l / "PRIVATE/PANA_GRP/info.bin"))
    d = ambiente["cartoes"] / "DJI"
    arq(str(d / "DCIM/100MEDIA/DJI_0001.SRT"), b"1")
    arq(str(d / "MISC/THM/x.jpg"), b"x" * 2000)
    pre, job = descarregar(ambiente, "LUMIX", "CAM 02")
    nomes = sorted(a["rel"] for a in job.arquivos)
    assert nomes == ["100_PANA_P1000001.MOV", "101_PANA_P1000001.MOV", "P1000002.RW2"]
    assert any("receberam o nome da pasta" in m["texto"] for m in pre["mensagens"])
    _, job = descarregar(ambiente, "DJI", "DRONE")
    assert sorted(a["rel"] for a in job.arquivos) == ["DJI_0001.MP4", "DJI_0001.SRT"]
    _, job = descarregar(ambiente, "BMPCC", "CAM 02")
    assert [a["rel"] for a in job.arquivos] == ["A001_12111030_C001.braw"]


# ------------------------------------------------------------------ saúde do cartão
import subprocess  # noqa: E402

import pytest  # noqa: E402

from conftest import TEM_FFMPEG  # noqa: E402
from megalog.core import saude  # noqa: E402


def test_saude_cartao_bom(ambiente):
    _, job = descarregar(ambiente, "SONY")
    assert job.saude["nivel"] == "ok", job.saude
    if TEM_FFMPEG:
        assert job.saude["medidas"]["clipes_checados"] == 2
    assert job.registro["saude"]["nivel"] == "ok"


@pytest.mark.skipif(not TEM_FFMPEG, reason="precisa do ffmpeg")
def test_clipe_com_defeito_de_gravacao(ambiente):
    c = ambiente["cartoes"] / "SONY/PRIVATE/M4ROOT/CLIP/C0003.MP4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=25:duration=10",
                    "-c:v", "libx264", "-preset", "ultrafast", "-g", "25", "-movflags", "+faststart", str(c)], check=True)
    tam = c.stat().st_size
    with open(c, "r+b") as f:
        for frac in (0.45, 0.5, 0.55):
            f.seek(int(tam * frac))
            f.write(os.urandom(20000))
    _, job = descarregar(ambiente, "SONY")
    assert all(a["verificado"] == [True] for a in job.arquivos)      # a cópia é fiel...
    assert job.saude["nivel"] == "substituir"                         # ...mas o cartão gravou mal
    assert any("defeito de gravação" in m["texto"] for m in job.mensagens)
    assert job.status == "aviso"


def test_erro_de_leitura_recuperado(ambiente):
    class Falha(ingest.Ingest):
        falhou = False

        def _ler_bloco(self, fi, src, pos, tentativas=4):
            if not Falha.falhou and src.endswith(".braw"):
                Falha.falhou = True

                class Quebrado:
                    def read(self, n):
                        raise OSError(5, "Input/output error")

                    def close(self):
                        fi.close()
                return super()._ler_bloco(Quebrado(), src, pos, tentativas)
            return super()._ler_bloco(fi, src, pos, tentativas)
    _, job = descarregar(ambiente, "BMPCC", "CAM 02", classe=Falha)
    assert job.status in ("ok", "aviso") and all(a["verificado"] == [True] for a in job.arquivos)
    assert job.saude["medidas"]["erros_recuperados"] == 1
    assert job.saude["nivel"] == "substituir"


def test_leitura_travando(ambiente, monkeypatch):
    monkeypatch.setattr(saude, "TRAVAMENTO_SEG", -1.0)  # todo bloco >= 1 MB conta como travado
    _, job = descarregar(ambiente, "BMPCC", "CAM 02")
    assert job.saude["medidas"]["travamentos"] >= 1
    assert job.saude["nivel"] == "atencao"


def test_velocidade_comparada_com_cartoes_iguais():
    regs = [{"saude": {"medidas": {"velocidade_mb_s": v, "bytes_lidos": 5e9, "capacidade": 128e9, "modelo": "SDXC"}}}
            for v in (90, 95, 88, 92)]
    ref = saude.velocidade_referencia(regs, "SDXC", 127.8e9)
    assert 89 <= ref <= 93
    nivel, motivos = saude.classificar({"velocidade_mb_s": 40, "velocidade_ref": ref})
    assert nivel == "atencao" and "mais lenta" in motivos[0]["texto"]
    assert saude.classificar({"velocidade_mb_s": 88, "velocidade_ref": ref})[0] == "ok"
    assert saude.classificar({"smart": {"aprovado": True, "desgaste": 93}})[0] == "substituir"


# ------------------------------------------------------------------ reconhecimento só pela raiz
def test_nao_inventa_camera():
    # backup de Lumix dentro de uma pasta qualquer (ex.: Google Drive) NÃO é cartão Lumix
    assert cameras.detectar(["Fotos antigas/DCIM/100_PANA/P1000001.JPG"])["fabricante"] == "Desconhecida"
    assert cameras.detectar(["Meu Drive/P1000001.JPG", "Projetos/DJI_0001.MP4"])["fabricante"] == "Desconhecida"
    assert cameras.detectar(["Backup/Cartao/PRIVATE/M4ROOT/CLIP/C0001.MP4"])["fabricante"] == "Desconhecida"
    assert cameras.detectar(["Jobs/2025/Natal/X/A001_12111030_C001.braw"])["fabricante"] == "Desconhecida"
    # estrutura na raiz: reconhece e diz por quê
    r = cameras.detectar(["DCIM/100_PANA/P1000001.MOV"])
    assert r["fabricante"] == "Panasonic" and r["prova"] == "DCIM/100_PANA"
    assert cameras.detectar(["DCIM/DJI_001/DJI_20261212_0001_D.MP4"])["fabricante"] == "DJI"
    assert cameras.detectar(["A001_12111030_C001.braw"])["fabricante"] == "Blackmagic"


def test_deteccao_rapida_olha_so_a_raiz(tmp_path):
    from conftest import arq
    drive = tmp_path / "Google Drive"
    arq(str(drive / "Meu Drive/Backup/DCIM/100_PANA/P1000001.JPG"))
    arq(str(drive / "Meu Drive/P1000002.JPG"))
    assert cameras.deteccao_rapida(str(drive))["fabricante"] == "Desconhecida"
    cartao = tmp_path / "LUMIX"
    arq(str(cartao / "DCIM/100_PANA/P1000001.MOV"))
    assert cameras.deteccao_rapida(str(cartao))["fabricante"] == "Panasonic"


def test_unidades_de_nuvem_ficam_fora():
    from megalog.core import volumes
    for nome in ("Google Drive (G:)", "Google Drive", "OneDrive - Pessoal", "Dropbox", "iCloud Drive", "GoogleDrive"):
        assert volumes.eh_nuvem(nome), nome
    for nome in ("LUMIX (E:)", "Untitled", "NO NAME", "SONY_A7S", "EOS_DIGITAL", "MEGALUME 01", "MEGA 01 (E:)",
                 "BLACKBOX", "XBOX", "DRIVE A"):
        assert not volumes.eh_nuvem(nome), nome
    assert volumes.eh_fs_virtual("macfuse") and volumes.eh_fs_virtual("dfsfuse_DFS") and not volumes.eh_fs_virtual("exfat")


# ------------------------------------------------------------------ caso real: Lumix com "Warning" no Windows
def test_warning_do_windows_nao_manda_substituir(monkeypatch):
    monkeypatch.setattr(saude.platform, "system", lambda: "Windows")
    estado, txt = saude.checar_sistema_arquivos({"estado_windows": "Warning", "operacional_windows": "Scan Needed"})
    assert estado == "aviso" and "sem ejetar" in txt and "NA CÂMERA" in txt
    nivel, motivos = saude.classificar({"sistema_arquivos": estado, "sistema_arquivos_txt": txt, "bytes_lidos": 13e9,
                                        "clipes_checados": 24, "velocidade_mb_s": 280})
    assert nivel == "atencao"                                  # antes: "substituir" (errado)
    assert motivos[0]["nivel"] == "atencao" and "verificação" in motivos[0]["texto"]
    assert all(m["nivel"] == "ok" for m in motivos[1:])        # o que está bom aparece como bom
    assert saude.checar_sistema_arquivos({"estado_windows": "Healthy", "operacional_windows": "OK"})[0] == "ok"


def test_velocidade_impossivel_vem_do_cache(monkeypatch):
    monkeypatch.setattr(saude, "identificar", lambda f: {"barramento": "USB", "modelo": "Lexar RW310X",
                                                         "capacidade": 119e9, "sistema_arquivos": "exFAT"})
    monkeypatch.setattr(saude, "ler_smart", lambda info: None)
    r = saude.avaliar("E:\\", {"velocidade_mb_s": 1280, "bytes_lidos": 13e9}, checar_fs=False)
    assert r["medidas"].get("velocidade_cache") and "velocidade_mb_s" not in r["medidas"]
    assert r["nivel"] == "ok" and any("memória do computador" in m["texto"] for m in r["motivos"])


def test_descarga_incompleta_refeita(ambiente):
    class Cancela(ingest.Ingest):
        def _copiar(self, src, alvos):
            r = super()._copiar(src, alvos)
            self.cancelar()
            return r
    _, j1 = descarregar(ambiente, "SONY", classe=Cancela)
    assert j1.status == "cancelado"
    _, j2 = descarregar(ambiente, "SONY")   # pasta NOVA (não retomou)
    assert j2.pasta_cartao != j1.pasta_cartao
    msg = next(m for m in j2.mensagens if j1.pasta_cartao in m["texto"])
    assert msg["nivel"] == "info" and "pode ser apagada" in msg["texto"]
    alertas = painel.montar(ambiente["cfg"], forcar=True)["alertas"]
    sobre_j1 = [a for a in alertas if j1.pasta_cartao in a["texto"] and "incompleta" in a["texto"]]
    assert sobre_j1 and all(a["nivel"] == "aviso" for a in sobre_j1)


def test_checar_clipes_e_opcional(ambiente):
    ambiente["cfg"]["checar_clipes"] = False
    _, job = descarregar(ambiente, "SONY")
    assert job.med["clipes_checados"] == 0 and job.estado()["checar_clipes"] is False
    from megalog.core import config
    assert config.PADRAO["checar_clipes"] is False


def test_relatorio_explica_o_aviso(ambiente):
    from megalog.core import relatorio
    descarregar(ambiente, "SONY")
    _, job = descarregar(ambiente, "SONY")          # repetido -> aviso
    html = relatorio.html(job.registro)
    assert job.status == "aviso" and "Por quê:" in html and "JÁ FOI descarregado" in html


# ------------------------------------------------------------------ segurança do "pode formatar"
def _estragar(caminho):
    with open(caminho, "r+b") as f:
        f.seek(500)
        b = f.read(1)
        f.seek(500)
        f.write(bytes([b[0] ^ 0xFF]))


def test_retomar_refaz_copia_danificada(ambiente):
    pre, job = descarregar(ambiente, "LUMIX")
    alvo = os.path.join(job.destinos[0], "P1000001.MOV")
    _estragar(alvo)
    _, job2 = descarregar(ambiente, "LUMIX", retomar_pasta=job.pasta_cartao)
    assert job2.status != "erro", job2.mensagens
    assert any("foram refeitas: P1000001.MOV" in m["texto"] for m in job2.mensagens)
    with open(alvo, "rb") as a, open(ambiente["cartoes"] / "LUMIX/DCIM/100_PANA/P1000001.MOV", "rb") as b:
        assert a.read() == b.read()


def test_retomar_so_libera_se_a_nova_copia_conferir(ambiente):
    class SempreCorrompe(ingest.Ingest):
        def _copiar(self, src, alvos):
            h = super()._copiar(src, alvos)
            for x in alvos:
                _estragar(x)
            return h
    _, job = descarregar(ambiente, "LUMIX")
    _estragar(os.path.join(job.destinos[0], "P1000001.MOV"))
    _, job2 = descarregar(ambiente, "LUMIX", classe=SempreCorrompe, retomar_pasta=job.pasta_cartao)
    assert job2.status == "erro"


def test_retomar_com_cartao_instavel_nao_libera(ambiente):
    class LeituraMuda(ingest.Ingest):
        def _copiar(self, src, alvos):
            super()._copiar(src, alvos)
            return "0" * 16
    _, job = descarregar(ambiente, "LUMIX")
    _estragar(os.path.join(job.destinos[0], "P1000001.MOV"))
    _, job2 = descarregar(ambiente, "LUMIX", classe=LeituraMuda, retomar_pasta=job.pasta_cartao)
    assert job2.status == "erro"
    assert any("duas leituras" in m["texto"] for m in job2.mensagens)


def test_avisa_arquivo_que_ficou_no_cartao(ambiente):
    from conftest import arq
    arq(str(ambiente["cartoes"] / "SONY/DOCS/contrato.pdf"))
    pre, job = descarregar(ambiente, "SONY")
    assert any(m["nivel"] == "aviso" and "contrato.pdf" in m["texto"] for m in pre["mensagens"])
    assert job.status == "aviso"
    assert [m["texto"].count("contrato.pdf") for m in job.mensagens if "contrato.pdf" in m["texto"]] == [1]
    assert job.registro["fora_da_copia"] == ["DOCS/contrato.pdf"]


def test_arquivo_de_sistema_da_camera_nao_vira_aviso(ambiente):
    pre, _ = descarregar(ambiente, "SONY")  # tem MEDIAPRO.XML fora da pasta dos clipes
    assert not any("NÃO entram na cópia" in m["texto"] for m in pre["mensagens"])


def test_windows_confere_sem_cache(ambiente, monkeypatch):
    from megalog.core import leitura_direta, util
    lidos = []

    def blocos(caminho, n):
        lidos.append(caminho)
        with open(caminho, "rb") as f:
            while b := f.read(n):
                yield b
    monkeypatch.setattr(util.platform, "system", lambda: "Windows")
    monkeypatch.setattr(leitura_direta, "blocos", blocos)
    alvo = ambiente["cartoes"] / "BMPCC/A001_12111030_C001.braw"
    h = util.novo_hash("md5")
    h.update(alvo.read_bytes())
    avisos = []
    assert util.hash_arquivo(str(alvo), "md5", com_cache=lambda: avisos.append(1)) == h.hexdigest()
    assert lidos and not avisos

    def recusa(caminho, n):
        raise leitura_direta.SemLeituraDireta(87)
        yield
    monkeypatch.setattr(leitura_direta, "blocos", recusa)
    assert util.hash_arquivo(str(alvo), "md5", com_cache=lambda: avisos.append(1)) == h.hexdigest()
    assert avisos == [1]


@pytest.mark.skipif(os.name != "nt", reason="usa a API do Windows")
@pytest.mark.parametrize("tamanho", [0, 1, 4096, 4097, 8 * 1024 * 1024, 8 * 1024 * 1024 + 123])
def test_leitura_direta_no_windows(tmp_path, tamanho):
    from megalog.core import leitura_direta
    p = tmp_path / "ção.bin"
    dados = os.urandom(tamanho)
    p.write_bytes(dados)
    assert b"".join(leitura_direta.blocos(str(p), 8 * 1024 * 1024)) == dados
