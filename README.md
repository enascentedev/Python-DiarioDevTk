# LoanStoreQueryApp

Aplicativo desktop (Windows-first) em Python 3.10+ para consultas seguras em SQL Server, com isolamento por loja (StoreId) garantido no banco.

## Pre-requisitos

- Python 3.10+
- ODBC Driver para SQL Server (ex.: "ODBC Driver 17 for SQL Server")
- SQL Server com permissao para criar database/login (para rodar `db_setup.sql`)

## Ambiente virtual (uv)

Windows:

```shell
uv venv .venv
.venv\Scripts\Activate.ps1
uv pip install -r requirements.txt
```

Linux/macOS:

```shell
uv venv .venv
source .venv/bin/activate
uv pip install -r requirements.txt
```

## Rodar em modo dev

```shell
python app.py
```

## Executar o setup do banco

1. Abra o SQL Server Management Studio (ou sqlcmd).
2. Execute o arquivo `db_setup.sql`.
3. Logins de exemplo criados:
   - `loan_store1_clerk` / `ChangeMe!123`
   - `loan_store1_manager` / `ChangeMe!123`
   - `loan_store2_clerk` / `ChangeMe!123`
   - `loan_store2_manager` / `ChangeMe!123`
   - `loan_store1_auditor` / `ChangeMe!123`
   - `loan_test_clerk` / `ChangeMe!123`

## Configurar o app

Crie um `config.json` ao lado do executavel ou em `%APPDATA%\LoanStoreQueryApp\config.json`.
Use o arquivo `config.example.json` como base.

Campos principais:

- `connection.server`, `connection.database`, `connection.driver`
- `connection.encrypt` e `connection.trust_server_certificate`
- `connection.use_integrated_security` (true para Trusted_Connection)
- `update_check.version_url_or_path` (UNC ou URL)
- `app.page_size` e `app.query_timeout_seconds`

## Como usar a aplicacao

1. Abra o app (`python app.py`).
2. Informe servidor e banco (ex.: `localhost,1433` e `LoanOps`).
3. Desmarque "Windows Integrated Security" se for usar usuario/senha SQL.
4. Use um dos logins acima (ex.: `loan_store1_clerk` / `ChangeMe!123`).
5. Selecione a consulta e preencha os parametros.
6. Clique em "Executar" para ver os resultados.
7. Use "Exportar CSV" ou "Copiar selecionado" conforme necessario.

## Build com PyInstaller

Comandos exatos:

```shell
uv pip install -r requirements.txt
pyinstaller --noconfirm --onefile --windowed --name LoanStoreQueryApp app.py
```

## Como funciona o isolamento por loja

O isolamento de dados nao depende do app. O script `db_setup.sql` configura:

- RLS (Row-Level Security) baseado em `LoginStoreMap` e `SUSER_SNAME()`.
- Usuarios de loja nao tem SELECT nas tabelas base.
- Acesso permitido somente via stored procedures especificas para cada role.
- O StoreId e o Role sao derivados do login do SQL Server, nao de parametros do app.

## Observacoes de uso

- A tela de login permite autenticar com usuario/senha do SQL Server.
- Para Windows Integrated Security, habilite `use_integrated_security`.
- A interface aplica paginacao simples (pagina e tamanho) para evitar travamentos.
