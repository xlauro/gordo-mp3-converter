# Converter MP3

Aplicativo desktop simples para Windows focado em transformar áudios do WhatsApp, gravações, músicas e vídeos em **MP3** (192 kbps, 44,1 kHz, estéreo) com um único passo, sem jargão técnico e 100% offline.

## Escolha técnica

- **Python 3.13 + Tkinter + `tkinterdnd2`**: interface nativa leve, sem navegador embarcado (como Electron), abrindo rápido em PCs modestos e suportando arrastar e soltar arquivos e pastas.
- **`uv` (`pyproject.toml` + `uv.lock`)**: ambiente e dependências reproduzíveis com Python 3.13 gerenciado, usados tanto localmente quanto no GitHub Actions.
- **`ffmpeg.exe` embutido** (`GyanD/codexffmpeg` essentials, versão fixada e verificada por SHA-256 no build): cobre com confiabilidade todos os formatos de celular/WhatsApp (`.ogg`, `.opus`, `.m4a`, `.aac`, `.amr`, `.3gp`), áudios comuns (`.wav`, `.flac`, `.wma`, `.aiff`, `.mp3`) e extração de áudio de vídeos (`.mp4`, `.webm`, `.mov`), rodando em paralelo em todos os núcleos sem abrir janela de terminal.
- **PyInstaller `--onedir`**: inicia quase instantaneamente (sem descompactação temporária a cada abertura).
- **Inno Setup por usuário (`PrivilegesRequired=lowest`)**: instala sem senha de administrador, cria automaticamente o atalho **Converter MP3** na Área de Trabalho e no Menu Iniciar, e oferece abrir o aplicativo ao concluir.

## Estrutura do projeto

```text
.
├── .github/workflows/build.yml  # Checks (ruff/basedpyright/pytest) + build Windows + Release
├── .python-version              # Versão fixa do Python (3.13)
├── app/
│   ├── converter_mp3.pyw        # Interface gráfica (3 telas, arrastar e soltar, DPI)
│   ├── core.py                  # Busca de arquivos, pasta de destino e conversão ffmpeg
│   └── icone.ico                # Ícone multi-resolução do aplicativo e do instalador
├── docs/
│   ├── DECISOES.md              # Decisões técnicas do projeto
│   └── ESPECIFICACAO.md         # Requisitos funcionais e de UX
├── tests/
│   └── test_core.py             # Testes automatizados da lógica de conversão
├── tools/
│   └── make_icon.py             # Script opcional (Pillow) que gera app/icone.ico
├── typings/
│   └── tkinterdnd2/             # Stubs de tipagem para basedpyright em modo strict
├── build.ps1                    # Baixa ffmpeg (SHA-256), roda PyInstaller via uv e Inno Setup
├── installer.iss                # Script do instalador Inno Setup (pt-BR)
├── pyproject.toml               # Dependências e configuração de ruff/basedpyright/pytest
├── uv.lock                      # Lockfile reproduzível do uv
└── README.md
```

## Como gerar o instalador

### Pelo GitHub Actions (recomendado)

1. Faça `git push` para a branch `main` (ou execute o workflow **Build Windows Installer** manualmente em *Actions*).
2. O workflow valida `ruff`, `basedpyright` (Linux e Windows) e `pytest -W error` antes de compilar.
3. Ao terminar o build, baixe `Instalador-Converter-MP3.exe` diretamente na página **Releases** do repositório (release `latest`).

### Manualmente no Windows

Pré-requisitos: [uv](https://docs.astral.sh/uv/) e [Inno Setup 6](https://jrsoftware.org/isinfo.php).

```powershell
uv sync --frozen
.\build.ps1
```

O instalador será gerado em `Output\Instalador-Converter-MP3.exe`.

## Como rodar verificações e testes no Linux

Com `uv` e `ffmpeg` instalados no sistema:

```bash
uv sync
uv run ruff check
uv run basedpyright
uv run basedpyright --pythonplatform Windows
uv run pytest -W error
```

## Checklist de validação (Windows)

- [ ] **SmartScreen na primeira instalação**: por não possuir certificado pago de assinatura digital, o Windows exibe *"O Windows protegeu o computador"*; clique em **Mais informações → Executar assim mesmo** e confirme a instalação e o atalho **Converter MP3** na Área de Trabalho.
- [ ] **Áudios do WhatsApp**: converter `.ogg`/`.opus`, `.m4a`, `.amr` e confirmar reprodução dos `.mp3` gerados em `Área de Trabalho\Audios_MP3` sem alterar os originais.
- [ ] **Lote misto com arquivo inválido**: arrastar áudios válidos junto com uma foto `.jpg`; os áudios devem converter e o aviso amarelo final deve listar apenas o arquivo inválido.
- [ ] **Nomes duplicados**: converter novamente o mesmo arquivo e confirmar que gera `nome (1).mp3` sem sobrescrever o anterior.
- [ ] **Nomes com acento, espaço e emoji**: testar arquivos como `Áudio da Vovó 🎵.ogg`.
- [ ] **Escala de tela (DPI 125% e 150%)**: conferir que nenhum texto ou botão é cortado em nenhuma das 3 telas.
- [ ] **Fechar no meio da conversão**: clicar no X durante um lote, testar **CONTINUAR** e **PARAR** (ao parar, não devem sobrar arquivos `.part` na pasta de destino).
- [ ] **Trocar pasta de destino**: usar **TROCAR PASTA ONDE SALVAR**, conferir rejeição amigável para pasta sem permissão de escrita, fechar e abrir o programa para validar a persistência e verificar que apagar/desconectar a pasta faz voltar ao padrão.
