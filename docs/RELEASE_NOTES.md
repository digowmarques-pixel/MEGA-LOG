## Mega Log 1.2.1

Descarga, verificação e log dos cartões das câmeras para o NAS.

### Downloads
| Arquivo | Para |
|---|---|
| `MegaLog-macOS-arm64.dmg` | Mac M1, M2, M3, M4 |
| `MegaLog-macOS-x86_64.dmg` | Mac Intel |
| `MegaLog-Setup-1.2.1.exe` | Windows (instalador) |
| `MegaLog-Windows-x64-portable.zip` | Windows (sem instalar) |

### Primeira abertura
- **Mac:** abra o `.dmg`, arraste o Mega Log para Aplicativos e, na primeira vez, clique com o botão direito no app → **Abrir** → **Abrir**.
  Se o Mac não oferecer "Abrir": Ajustes do Sistema → Privacidade e Segurança → **Abrir Mesmo Assim**.
- **Windows:** se o SmartScreen avisar, clique em **Mais informações → Executar assim mesmo**.

Não precisa instalar mais nada: o leitor de clipes (ffprobe) e o checksum xxHash64 já vêm dentro do app.

### Correções da 1.2.1
- **Google Drive, OneDrive, Dropbox, iCloud e outras unidades virtuais não aparecem mais como cartão.** No Windows o app
  pergunta ao sistema se a unidade é um disco físico (leitor USB/SD); discos internos só aparecem se tiverem estrutura de câmera.
- **A câmera só é reconhecida pela estrutura na raiz do cartão** (ex.: `DCIM/100_PANA`, `PRIVATE/M4ROOT`). Arquivos de câmera
  guardados em pastas quaisquer (backups) não fazem mais o app "chutar" uma marca — na dúvida aparece **Não reconhecido**.
  Passe o mouse no cartão para ver por qual pasta ele foi reconhecido.

### Novidades da 1.2 — Saúde do cartão
Depois da cópia, o Mega Log dá um veredito sobre o cartão — 🟢 **Cartão saudável**, 🟡 **Atenção** ou 🔴 **Substitua este cartão** — com os motivos:
- **erros de leitura** que só passaram na segunda tentativa (defeito físico);
- **travamentos** na leitura (memória desgastada);
- **velocidade** comparada com cartões iguais já descarregados;
- **clipes com defeito de gravação**: decodifica início, meio e fim de cada vídeo (pega clipe corrompido que "abre" normalmente);
- **sistema de arquivos** (checagem somente leitura no Mac; estado informado pelo Windows);
- **SMART** de CFexpress e SSDs quando o smartmontools está instalado (cartões SD não têm SMART).

Aparece na descarga, no relatório e no Painel (coluna "Saúde do cartão" + alerta para substituir).

### Novidades da 1.1
- **Só a mídia, sem o caminho do cartão:** o Mega Log procura fotos, vídeos, proxies e áudio de **todas as extensões em todas as pastas** do cartão
  (MP4, MOV, MXF, BRAW, R3D, ARRI, CR3, NEF, ARW, RW2, DNG, HEIC, LRF, WAV…) e copia direto na pasta do cartão — ex.: `CAM 01/2026-12-12_CARTAO01/C0001.MP4`.
  Junto vão os arquivos de apoio da mesma pasta (XML da Sony, SRT do drone, sidecar da Blackmagic). Miniaturas da câmera ficam de fora.
  Para copiar o cartão inteiro com as pastas: Configurações → "O que copiar do cartão".
- Formulário mais simples: **Trabalho, Câmera, Responsável e Observações** (saíram Diária e Etiqueta). A pasta do cartão agora é `DATA_CARTAO01`.
- Painel: gráfico de volume **por data**.
