# DiarioDevTk

**Seu diário de desenvolvimento em um executável que roda em qualquer computador.**

## O que é o DiarioDevTk?

O DiarioDevTk é um aplicativo desktop simples e poderoso para registrar tarefas diárias, planejar o dia e anotar aprendizados. Desenvolvido em Python + Tkinter, ele se transforma em um executável único que roda em Windows, macOS e Linux — sem precisar instalar Python ou configurar nada na máquina-alvo.

## Por que isso existe?

Você já perdeu tempo configurando ambientes para distribuir um app simples? Ou esqueceu de tarefas importantes porque o sistema era complexo demais? O DiarioDevTk nasceu para resolver isso: uma ferramenta prática que qualquer pessoa pode usar, distribuir e manter sem dores de cabeça técnicas.

## Como resolve?

Com persistência automática por dia, interface intuitiva e geração de executável único via PyInstaller, o DiarioDevTk elimina barreiras entre desenvolvimento e distribuição.

## Principais benefícios

- **Portabilidade total**: Executável único roda em qualquer Windows/macOS/Linux sem instalação
- **Zero configuração**: Não precisa de Python, venv ou dependências na máquina-alvo
- **Persistência inteligente**: Dados salvos automaticamente por dia, com backup de arquivos corrompidos
- **Distribuição fácil**: Compartilhe o `.exe` como qualquer outro programa
- **Foco no essencial**: Interface limpa para tarefas, plano e notas — sem distrações

## Principais funcionalidades

- **Tarefas diárias**: CRUD completo com prioridades (Alta/Média/Baixa) e status concluída/pendente
- **Plano do dia**: Campo editável com geração automática baseada em tarefas pendentes
- **Notas/Aprendizados**: Campo livre para anotações diárias
- **Auto-save**: Salva automaticamente a cada 15 segundos e ao trocar/fechar
- **Navegação por data**: Seletor fácil para visualizar/editar dias anteriores
- **Export Markdown**: Gera resumo estruturado em `.md` para compartilhamento
- **Pastas organizadas**: Acesse facilmente dados e exports via botões na interface

## Demonstração

[App DiarioDevTk](app.png)

## Quickstart

1. **Clone/baixe** o projeto
2. **Crie ambiente virtual**: `python -m venv .venv` e ative com `.venv\Scripts\Activate.ps1` (Windows) ou `source .venv/bin/activate` (Linux/macOS)
3. **Instale dependências**: `pip install -r requirements.txt`
4. **Rode em dev**: `python diario_dev.py`
5. **Gere executável**: `pyinstaller --noconfirm --onefile --windowed --name DiarioDevTk diario_dev.py`
6. **Distribua**: O arquivo `DiarioDevTk.exe` (ou equivalente) na pasta `dist/` roda em qualquer computador compatível

## Como funciona

- **Persistência por dia**: Cada data gera um arquivo JSON em `data/YYYY-MM-DD.json`
- **Pasta de dados**: Criada automaticamente em locais padrão
  - Windows: `%APPDATA%\DiarioDevTk\`
  - macOS: `~/Library/Application Support/DiarioDevTk/`
  - Linux: `$XDG_DATA_HOME/DiarioDevTk/` ou `~/.local/share/DiarioDevTk/`
- **Backup automático**: Arquivos JSON corrompidos são renomeados para `.bak` e um novo é criado
- **Export**: Arquivos Markdown salvos em `exports/YYYY-MM-DD.md`

## Requisitos para desenvolvimento

- Python 3.10+
- PyInstaller (via `requirements.txt`)

## Como contribuir

Sinta-se à vontade para abrir issues ou PRs no repositório.

