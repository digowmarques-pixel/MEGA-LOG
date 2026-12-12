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
    assert (destino / "PRIVATE/M4ROOT/CLIP/C0001.MP4").exists()
    assert (destino / "_RELATORIO/relatorio.html").exists()
    assert (ambiente["nas"] / "COMERCIAL TESTE/_LOG/ingest_log.csv").exists()
    mhls = [f for f in os.listdir(destino) if f.endswith(".mhl")]
    assert len(mhls) == 1
    raiz = ET.parse(destino / mhls[0]).getroot()
    assert len(raiz.findall("hash")) == 5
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
    assert sum(1 for x in m if x["nivel"] == "erro") >= 4


def test_painel_e_busca(ambiente):
    descarregar(ambiente, "SONY")
    descarregar(ambiente, "BMPCC", "CAM 02")
    p = painel.montar(ambiente["cfg"], forcar=True)
    assert p["trabalhos"][0]["cartoes"] == 2
    assert painel.buscar(ambiente["cfg"], "C0002.MP4")[0]["camera"] == "CAM 01"
