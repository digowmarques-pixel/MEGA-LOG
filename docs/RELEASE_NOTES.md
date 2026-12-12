## Mega Log 1.3.1

Descarga, verificação e log dos cartões das câmeras para o NAS.

### Downloads
| Arquivo | Para |
|---|---|
| `MegaLog-macOS-arm64.dmg` | Mac M1, M2, M3, M4 |
| `MegaLog-macOS-x86_64.dmg` | Mac Intel |
| `MegaLog-Setup-1.3.1.exe` | Windows (instalador) |
| `MegaLog-Windows-x64-portable.zip` | Windows (sem instalar) |

### Primeira abertura
- **Mac:** abra o `.dmg`, arraste o Mega Log para Aplicativos e, na primeira vez, clique com o botão direito no app → **Abrir** → **Abrir**.
  Se o Mac não oferecer "Abrir": Ajustes do Sistema → Privacidade e Segurança → **Abrir Mesmo Assim**.
- **Windows:** se o SmartScreen avisar, clique em **Mais informações → Executar assim mesmo**.

Não precisa instalar mais nada: o leitor de clipes (ffprobe) e o checksum xxHash64 já vêm dentro do app.

### Correções da 1.3.1
- **Todo aviso agora diz o porquê**: no app e no relatório aparece "Por quê:" logo abaixo da faixa colorida.
- **"Warning" do Windows não manda mais substituir o cartão.** Ele quase sempre significa que o cartão foi retirado sem
  ejetar ou a câmera desligou gravando — não é defeito físico. Agora aparece como **Atenção**, com a explicação e a dica
  (formatar na câmera). "Substitua" fica só para sinais físicos: erro de leitura, gravação corrompida, SMART, travamentos.
- Na saúde do cartão, cada item tem o seu ícone: ✖ problema, ▲ atenção, ✔ ok (antes tudo aparecia em vermelho).
- Velocidade de leitura impossível para o leitor (ex.: 1280 MB/s num leitor USB) é reconhecida como "veio da memória do
  computador" e não é usada.
- Descarga anterior incompleta do mesmo cartão: depois que a nova termina bem, vira informação ("a pasta X pode ser
  apagada") — no relatório e no Painel.
- **Checar clipes agora é opcional** (caixinha na tela de descarga, desligada por padrão), porque demora em cartões grandes.
- Caminhos do NAS no Windows com barras corretas (Z:\TESTE\CAM 01…).

### Novidades da 1.3 — Atualização automática
- Ao abrir (e a cada 6 horas), o Mega Log procura versão nova aqui no GitHub, **baixa sozinho em segundo plano**,
  confere o arquivo (SHA-256) e **instala quando você fecha o app**. Na barra lateral aparece **Atualizar agora**
  para quem não quiser esperar: o app fecha, atualiza e abre de novo. Nunca atualiza no meio de uma descarga.
- Configurações → Atualização: ligar/desligar e "Procurar atualização agora".
- **Esta versão (1.3.0) precisa ser instalada manualmente uma vez.** Daí em diante, as próximas chegam sozinhas.
- Windows: o instalador agora instala "só para mim" sem pedir administrador (atualizações silenciosas).
  Quem já tinha o app em Arquivos de Programas continua lá — o Windows pede uma confirmação a cada atualização.
- Mac: deixe o Mega Log na pasta **Aplicativos** (fora dela o app avisa e não se atualiza sozinho).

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
