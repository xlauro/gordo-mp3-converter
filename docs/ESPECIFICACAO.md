# Projeto: Conversor Desktop Simples de Áudio para MP3 (Windows)

## 1. Objetivo
Projetar e implementar um aplicativo desktop para Windows focado em converter rapidamente arquivos de áudio de diversos formatos — com atenção especial aos áudios baixados do WhatsApp — para o formato **MP3**.

## 2. Público-Alvo e Diretrizes de Experiência (UX)
O usuário final será uma pessoa idosa com pouca familiaridade com tecnologia. A simplicidade, a clareza visual e a previsibilidade são requisitos obrigatórios, mais importantes do que qualquer recurso avançado.

- **Zero jargão técnico:** Não exibir termos como bitrate, codec, frequência, taxa de amostragem, canais ou extensões técnicas nos textos principais.
- **Zero configurações:** O usuário não deve escolher qualidade, formato de saída ou pasta de destino a cada conversão. Tudo deve vir pré-configurado com o melhor padrão universal.
- **Interface acessível:**
  - Alto contraste (fundo claro limpo, texto escuro legível, botões com cores distintas e claras).
  - Tipografia grande e de fácil leitura.
  - Botões largos, espaçados e com rótulos em português direto, usando verbos de ação claros.
  - Apenas uma ação principal evidente por tela, sem menus suspensos, abas, barras de ferramentas ou janelas secundárias desnecessárias.
  - Compatibilidade com diferentes escalas de tela do Windows (100%, 125%, 150% de DPI) sem cortar textos ou botões.
- **Sem janelas técnicas:** Nenhuma janela preta de linha de comando ou prompt do sistema pode piscar ou abrir durante o uso.

## 3. Requisitos Funcionais

### 3.1 Formatos Suportados
O aplicativo deve aceitar múltiplos arquivos de uma só vez e converter com confiabilidade:
- **Áudios do WhatsApp e celulares:** `.ogg`, `.opus`, `.m4a`, `.aac`, `.amr`, `.3gp`.
- **Áudios comuns e de alta qualidade:** `.wav`, `.flac`, `.wma`, `.aiff`, `.mp3`.
- **Extração de áudio de vídeos comuns:** `.mp4`, `.webm`, `.mov` (descartando a faixa de vídeo e mantendo apenas o áudio).

### 3.2 Entrada de Arquivos e Fluxo de 1 Passo
- **Botão principal:** Abre o seletor nativo de arquivos do Windows permitindo selecionar um ou vários arquivos simultaneamente.
- **Arrastar e soltar (Drag and Drop):** Permitir arrastar um ou vários arquivos diretamente para dentro da janela do aplicativo, com destaque visual claro quando os arquivos estiverem sobre a área de soltura.
- **Início automático:** Assim que os arquivos forem escolhidos ou soltos, a conversão deve iniciar imediatamente, sem exigir cliques extras de confirmação.

### 3.3 Padrão de Saída e Organização
- **Qualidade fixa e universal:** Gerar arquivos MP3 em qualidade alta padrão (equivalente a 192 kbps e 44.1 kHz), garantindo compatibilidade com celulares, pendrives, caixas de som Bluetooth, som de carro e reenvio no WhatsApp.
- **Pasta fixa e fácil de encontrar:** Criar automaticamente (caso não exista) e salvar todos os arquivos convertidos na pasta `Audios_MP3` dentro da **Área de Trabalho** do usuário.
- **Proteção de arquivos:**
  - Nunca apagar, mover ou modificar os arquivos originais.
  - Nunca sobrescrever arquivos já existentes na pasta de destino; caso haja conflito de nome, numerar automaticamente (ex.: `audio (1).mp3`, `audio (2).mp3`).

### 3.4 Fluxo de Telas (3 Estados)
1. **Tela Inicial:**
   - Título claro (ex.: *"Transformar Áudio em MP3"*).
   - Subtítulo curto explicando que funciona com áudios do WhatsApp, gravações e músicas.
   - Área grande de arrastar e soltar contendo o botão principal destacado: **"ESCOLHER ÁUDIOS"**.
   - Botão secundário discreto abaixo: **"ABRIR PASTA DOS MP3 SALVOS"**.
2. **Tela de Conversão (Progresso):**
   - Indicador claro de progresso (barra de progresso + texto *"Convertendo X de Y..."*).
   - Exibição do nome do arquivo em processamento.
   - Mensagem calma orientando a aguardar sem fechar a janela.
   - Bloqueio de novas interações enquanto a conversão estiver em andamento para evitar cliques acidentais.
3. **Tela de Conclusão:**
   - Indicador visual grande e inequívoco de sucesso.
   - Mensagem direta informando quantos áudios foram salvos e o nome da pasta na Área de Trabalho.
   - Caso algum arquivo tenha falhado, exibir um aviso amarelo simples listando apenas os nomes dos arquivos que não puderam ser convertidos.
   - Botão principal verde: **"ABRIR PASTA DOS ÁUDIOS"** (abre a pasta diretamente no Explorador de Arquivos do Windows).
   - Botão secundário: **"CONVERTER MAIS ÁUDIOS"** (retorna à Tela Inicial).

## 4. Tratamento de Erros e Casos de Borda
- **Resiliência em lote:** Se o usuário selecionar 10 arquivos e 1 estiver corrompido ou não contiver áudio (ex.: uma foto arrastada por engano), o programa deve converter os outros 9 normalmente e avisar no final apenas sobre o arquivo que falhou.
- **Caracteres especiais:** Suportar corretamente nomes de arquivos e caminhos do Windows com espaços, acentuação em português, símbolos e emojis.
- **Responsividade:** A interface gráfica nunca deve travar ("Não está respondendo") durante a conversão de arquivos grandes ou lotes extensos.
- **Mensagens humanas:** Qualquer erro inesperado deve ser exibido em português simples, sem códigos técnicos ou rastreamentos de pilha (stack traces).

## 5. Requisitos Não Funcionais e Distribuição
- **100% offline e autossuficiente:** Deve funcionar sem conexão com a internet e sem exigir que o usuário final instale programas auxiliares, pacotes adicionais ou configure o sistema operacional. Todo o mecanismo de conversão precisa vir embutido na aplicação.
- **Desempenho:** Abertura rápida (quase instantânea) e conversão ágil, funcionando bem mesmo em computadores Windows mais modestos.
- **Instalação simplificada:** O projeto deve incluir a configuração necessária para gerar um instalador simples para Windows (com criação de atalho na Área de Trabalho com nome claro, como *"Converter MP3"*) ou um pacote portátil pronto para uso imediato.

## 6. Entregáveis Esperados
1. **Escolha técnica justificada:** Defina a arquitetura e as ferramentas mais adequadas para entregar um aplicativo leve, estável, rápido e de fácil empacotamento no Windows.
2. **Estrutura do projeto:** Apresente a organização completa de pastas e arquivos.
3. **Código completo e pronto para execução:** Forneça todos os arquivos necessários sem omitir trechos essenciais.
4. **Guia de compilação e empacotamento:** Passo a passo objetivo para gerar o instalador/executável final para Windows.
5. **Checklist de validação:** Lista curta de testes práticos (incluindo áudios do WhatsApp, lote misto com arquivo inválido e nomes duplicados) para confirmar que o programa está pronto para ser entregue ao usuário final.
