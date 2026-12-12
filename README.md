# Mega Log

Descarga e verificação dos **cartões das câmeras** para o **NAS**, com log de cada cartão
e um painel de status da produtora. Roda em **macOS** (Apple Silicon e Intel) e **Windows**.

Fluxo em três passos: **① coloque o cartão → ② preencha o log → ③ COPIAR E VERIFICAR**.
O cartão aparece sozinho, com a câmera reconhecida (Sony, Lumix, Blackmagic, DJI), e no fim
o app diz com todas as letras: **PODE FORMATAR** ou **NÃO FORMATE**.

![Descarregar](docs/tela-descarregar.png)

## Instalar

Baixe na página de [Releases](../../releases/latest):

| Arquivo | Para |
|---|---|
| `MegaLog-macOS-arm64.dmg` | Mac M1, M2, M3, M4 |
| `MegaLog-macOS-x86_64.dmg` | Mac Intel |
| `MegaLog-Setup-x.y.z.exe` | Windows (instalador) |
| `MegaLog-Windows-x64-portable.zip` | Windows (sem instalar) |

- **Mac:** abra o `.dmg`, arraste o **Mega Log** para **Aplicativos**. Na primeira vez: botão direito no app → **Abrir** → **Abrir**
  (ou Ajustes do Sistema → Privacidade e Segurança → **Abrir Mesmo Assim**).
- **Windows:** rode o instalador. Se o SmartScreen avisar: **Mais informações → Executar assim mesmo**.

Não precisa instalar mais nada — o leitor de clipes (ffprobe) e o checksum xxHash64 já vêm dentro do app.

**Atualização automática:** a partir da 1.3.0 o Mega Log procura versão nova nas Releases deste repositório,
baixa em segundo plano, confere o SHA-256 e instala quando o app é fechado (ou na hora, pelo botão
**Atualizar agora** na barra lateral). Nunca atualiza durante uma descarga. No Mac, deixe o app em **Aplicativos**.

## Usar

1. **Primeira vez:** o app pede a **pasta do NAS** (Mac: `/Volumes/…` · Windows: a unidade de rede, ex. `Z:\`).
2. **Coloque o cartão no leitor.** Ele aparece na tela com a marca da câmera e já fica selecionado.
3. **Preencha:** trabalho (a lista mostra os que já existem no NAS), câmera (CAM 01 / CAM 02 / DRONE)
   e responsável. A conferência roda sozinha enquanto você digita.
4. Clique em **COPIAR E VERIFICAR**. Pode colocar o próximo cartão enquanto o anterior copia.
5. Espere o resultado:
   - 🟩 **TUDO CONFERE — PODE FORMATAR O CARTÃO** → clique em **Ejetar cartão**.
   - 🟧 **CÓPIAS CONFEREM — LEIA OS AVISOS** → leia antes de formatar.
   - 🟥 **ERRO — NÃO FORMATE O CARTÃO** → descarregue de novo (o botão **Retomar** continua de onde parou).

### Estrutura no NAS

```
NAS/
└── NOME DO TRABALHO/
    ├── CAM 01/
    │   └── 2026-12-12_CARTAO01/              ← só a mídia, sem o caminho do cartão
    │       ├── C0001.MP4  C0001M01.XML  C0002.MP4 …
    │       ├── 2026-12-12_CARTAO01_<hora>.mhl  ← checksums (padrão da indústria)
    │       └── _RELATORIO/  relatorio.html · relatorio.json · arquivos.csv
    ├── CAM 02/
    ├── DRONE/
    └── _LOG/
        ├── ingest_log.csv                     ← uma linha por cartão (abre no Excel)
        └── cartoes/*.json                     ← usado pelo Painel
```

O Mega Log procura **fotos, vídeos, proxies e áudio de todas as extensões em todas as pastas** do cartão
(MP4, MOV, MXF, BRAW, R3D, ARRI, CR3, NEF, ARW, RW2, DNG, HEIC, LRF, WAV…) e copia direto na pasta do cartão,
junto com os arquivos de apoio da mesma pasta (XML da Sony, SRT do drone, sidecar da Blackmagic).
Miniaturas geradas pela câmera ficam de fora. Se duas pastas tiverem arquivos com o mesmo nome, o nome da pasta
vai na frente (`100_PANA_P1000001.MOV`). Para copiar o cartão inteiro com as pastas:
Configurações → **O que copiar do cartão**. O relatório (`arquivos.csv`) guarda de qual pasta do cartão veio cada arquivo.

## O que o Mega Log confere

| Antes de copiar | Durante e depois |
|---|---|
| Campos obrigatórios | Checksum xxHash64 calculado na leitura do cartão |
| Nome do trabalho: caracteres proibidos, acentos, **nome parecido com trabalho existente** | **Releitura de cada cópia no NAS** e comparação |
| Câmera escolhida × câmera detectada | Quantidade de arquivos conferidos |
| Clipes com 0 bytes / suspeitos | Clipes que não abrem (possível defeito na origem) |
| Estrutura do cartão (ex.: Sony sem XML) | Cartão removido ou NAS desconectado no meio → para e avisa |
| **Cartão já descarregado antes** | Computador não dorme durante a descarga |
| Espaço livre no NAS | Arquivo `.mhl`, relatório para imprimir/PDF, log CSV |

## Saúde do cartão

Cartões SD/microSD não informam a própria saúde ao computador, então o Mega Log mede sinais concretos durante e
depois da cópia e dá um veredito — 🟢 **saudável**, 🟡 **atenção** ou 🔴 **substitua este cartão** — com os motivos:

| Sinal | O que indica |
|---|---|
| Erro de leitura que só passou na nova tentativa | defeito físico no cartão |
| Blocos que travam na leitura (> 2 s) | memória desgastada fazendo correção de erros |
| Velocidade bem abaixo de cartões iguais já descarregados | cartão degradado ou falsificado |
| Clipe que não decodifica no início/meio/fim | gravação corrompida (a cópia é fiel — o defeito veio do cartão/câmera) |
| Sistema de arquivos com erro (Mac: checagem somente leitura; Windows: estado do volume) | cartão precisa ser formatado na câmera / pode estar falhando |
| SMART (CFexpress e SSDs, com [smartmontools](https://www.smartmontools.org) instalado) | desgaste, erros internos, alerta crítico |

## Painel

Trabalhos, cartões, volume no NAS, horas de material, gráficos por câmera e por data, alertas
(erro, descarga incompleta, cartão repetido, pasta fora do padrão) e busca "onde está o clipe C0042?".
Qualquer computador com o Mega Log e acesso ao NAS vê o mesmo painel.

![Painel](docs/tela-painel.png)

## Desenvolvimento

```bash
pip install -r requirements-dev.txt
python run.py            # abre o app
pytest -q                # testes do motor (cópia, verificação, corrupção, retomada…)
```

Os instaladores são gerados pelo GitHub Actions (`.github/workflows/build.yml`) a cada push na `main`:
testes → build macOS arm64 / macOS Intel / Windows → Release `v<versão>`.
Para lançar uma nova versão, aumente `__version__` em `megalog/__init__.py` e atualize `docs/RELEASE_NOTES.md`:
os apps instalados recebem a atualização sozinhos. O repositório precisa ser público para isso funcionar.
