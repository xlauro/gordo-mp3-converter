# Converter MP3: decisões

## Escolhidas por você
| # | Decisão |
|---|---|
| 1 | Python + Tkinter + **tkinterdnd2** (arrastar e soltar) + **ffmpeg.exe** embutido |
| 2 | PyInstaller **--onedir** (abre rápido) + instalador **Inno Setup** por usuário, sem admin, com atalho "Converter MP3" na Área de Trabalho |
| 3 | Build no **GitHub Actions** (windows-latest), repo **xlauro/gordo-mp3-converter** privado; instalador sai como artifact |
| 4 | Fechar no meio da conversão: janela "Ainda estou convertendo. Quer parar?" [CONTINUAR] [PARAR]; PARAR apaga o MP3 pela metade |
| 5 | Pasta solta na janela: entra em **todas as subpastas** |
| 6 | Ícone gerado (nota branca sobre verde), usado no .exe, no atalho e na janela |

## Escolhidas por mim (o caminho mais simples que trata os casos de borda)
- **Área de Trabalho real** via `SHGetKnownFolderPath`, porque em muitos PCs ela fica dentro do OneDrive; `~/Desktop` erraria.
- Nunca sobrescreve: grava num `.part` temporário e depois renomeia para `nome.mp3`, `nome (1).mp3` etc. Se der erro, apaga o temporário. Os originais só são lidos.
- Sempre reconverte, inclusive `.mp3`: um único caminho no código e saída sempre em 192 kbps/44,1 kHz/estéreo. Vídeo e capa são descartados.
- Arquivo solto de qualquer tipo passa pelo ffmpeg; se falhar, entra no aviso amarelo. **Dentro de pastas**, só pega as extensões suportadas, para uma pasta cheia de fotos não lotar o aviso. Arquivos que já estão em `Audios_MP3` são ignorados (não reconverte as próprias saídas). Pasta sem nenhum áudio mostra "Não encontrei áudios".
- **Paralelo, usando todos os núcleos** (pedido seu): `os.cpu_count()` processos ffmpeg ao mesmo tempo, coordenados por uma thread separada da interface. "Convertendo X de Y" conta os arquivos que já terminaram; o nome exibido é o do último arquivo que começou. O nome final é escolhido sob uma trava só quando o arquivo termina, então duas conversões nunca pegam o mesmo nome.
- **Pasta de destino trocável** (pedido seu): o padrão continua `Área de Trabalho\Audios_MP3`. A tela inicial mostra "Os MP3 vão para: …" e tem um botão discreto **TROCAR PASTA ONDE SALVAR**. A escolha fica gravada em `%APPDATA%\Converter MP3\pasta.txt`. Se a pasta escolhida não existir mais (por exemplo, pendrive removido), usa o padrão.
- O ".mp3 já dentro da pasta de destino é ignorado" vale para qualquer pasta de destino, mas só para `.mp3`.
- O ffmpeg roda com `CREATE_NO_WINDOW` e stdin/stdout/stderr redirecionados (necessário no PyInstaller sem console).
- ffmpeg do **GyanD/codexffmpeg** com versão fixa e checksum conferido no build; não fica commitado no repo.
- O ícone `.ico` é gerado uma vez e commitado.

## Pulado de propósito
Barra de progresso dentro de cada arquivo, conversão paralela, configurações, auto-update, assinatura de código.

> [!WARNING]
> Sem certificado de assinatura, o Windows mostra "O Windows protegeu o computador" na primeira vez (clicar em *Mais informações → Executar assim mesmo*). Quem instala é você, uma vez só.

## Plano do swarm (4 workers + 1 monitor)
| Worker | É dono de |
|---|---|
| `core` | `app/core.py` + `tests/test_core.py` (achar arquivos, pasta de destino, nome único, chamada do ffmpeg, cancelamento) |
| `ui` | `app/converter_mp3.pyw` (3 telas, arrastar e soltar, DPI, janela de fechar) |
| `build` | `git init`, repo no GitHub, `build.ps1`, `installer.iss`, `.github/workflows/build.yml`, ícone, `requirements.txt`, `README.md` (justificativa, estrutura, guia, checklist); roda o workflow até ficar verde |
| `verifier` | revisa tudo, roda os testes, converte arquivos de exemplo (ogg/opus no estilo WhatsApp, amr, foto inválida, nomes duplicados e com emoji) e devolve os problemas para quem escreveu |
