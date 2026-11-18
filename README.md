# esnupi_back

API do **Esnupi**, um assistente para cuidados com animais de estimação. Ela centraliza o cadastro de pets e o histórico de saúde e rotina de cada um: vacinas, medicamentos, consultas veterinárias, banho e tosa, dieta e peso.

O frontend (React + Vite + Tailwind) fica em um repositório separado e consome esta API.

## Stack

| Camada | Tecnologia |
|---|---|
| Linguagem | Python 3.11+ |
| Framework | Flask (padrão *application factory*) |
| ORM | Flask-SQLAlchemy / SQLAlchemy 2.0 |
| Migrations | Flask-Migrate (Alembic) |
| Banco de dados | PostgreSQL 16 (via Docker) |
| Driver | psycopg 3 |
| CORS | Flask-CORS |
| Config | python-dotenv |

## Pré-requisitos

- Python 3.11 ou superior
- Docker Desktop (para o PostgreSQL)
- Git

## Setup rápido

Os comandos abaixo são para **PowerShell** (Windows). No Linux/macOS, a única diferença é a ativação do venv: `source .venv/bin/activate`.

```powershell
# 1. Clonar e entrar na pasta
git clone https://github.com/aninhaa08/esnupi_back.git
cd esnupi_back

# 2. Criar e ativar o ambiente virtual
python -m venv .venv
.venv\Scripts\Activate.ps1

# 3. Instalar as dependências (inclui pytest e ruff)
pip install -r requirements-dev.txt

# 4. Criar o .env a partir do exemplo e preencher os valores
Copy-Item .env.example .env

# 5. Subir o banco (com o Docker Desktop aberto)
docker compose up -d

# 6. Aplicar as migrations
flask db upgrade

# 7. Popular os catálogos (espécies, raças, vacinas e medicamentos)
flask seed

# 8. Rodar a API
flask run
```

Teste em `http://localhost:5000/api/health`. A resposta esperada é `{"status": "ok"}`, o que confirma que a API está conectada ao banco.

> Se o PowerShell bloquear a ativação do venv, rode uma vez:
> `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`

## Variáveis de ambiente

Todas ficam no `.env` (que **nunca** é versionado). O `.env.example` documenta as chaves, sem valores reais.

| Variável | Descrição |
|---|---|
| `FLASK_APP` | Ponto de entrada da aplicação. Use `wsgi.py`. |
| `FLASK_DEBUG` | `1` ativa o modo debug e o reload automático. Nunca use em produção. |
| `SECRET_KEY` | Chave secreta do Flask. Gere com `python -c "import secrets; print(secrets.token_hex(32))"`. |
| `DATABASE_URL` | URL de conexão, no formato `postgresql+psycopg://USUARIO:SENHA@HOST:PORTA/BANCO`. |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Credenciais lidas pelo `docker-compose.yml` ao criar o banco. Devem coincidir com a `DATABASE_URL`. |

Se a senha tiver caracteres especiais (`@`, `#`, `/`, `:`), codifique-os na `DATABASE_URL` (`@` vira `%40`, por exemplo).

## Estrutura do projeto

```
esnupi_back/
├── app/
│   ├── __init__.py        # create_app(): cria e configura a aplicação
│   ├── config.py          # Lê as configurações do ambiente
│   ├── extensions.py      # Instâncias de db, migrate e jwt (evita import circular)
│   ├── auth.py            # current_user, login_required, get_owned_pet_or_404
│   ├── errors.py          # Handlers globais: erros sempre no formato {"error": "..."}
│   ├── validation.py      # validate_json(Schema) para o corpo das requisições
│   ├── seed.py            # Comando `flask seed` (catálogos)
│   ├── models/
│   │   └── __init__.py    # Todos os modelos SQLAlchemy
│   ├── schemas/           # Schemas Pydantic de entrada
│   ├── utils/http.py      # Helpers de query string (int_arg, date_arg)
│   └── routes/            # Um blueprint por domínio
├── migrations/            # Gerada pelo Flask-Migrate (deve ser versionada)
├── tests/                 # pytest (precisa de um PostgreSQL de teste)
├── .github/workflows/     # CI: lint, migrations e testes a cada PR
├── .env                   # Local, não versionado
├── .env.example
├── Dockerfile             # Imagem de produção com gunicorn
├── docker-compose.yml     # PostgreSQL de desenvolvimento
├── requirements.txt       # Dependências da aplicação
├── requirements-dev.txt   # + pytest e ruff
└── wsgi.py                # Entrada para o flask run e servidores WSGI
```

## Endpoints

Todas as rotas têm o prefixo `/api`. Rotas marcadas com 🔒 exigem o header `Authorization: Bearer <token>`. Erros sempre vêm como `{"error": "mensagem"}`.

| Recurso | Rotas |
|---|---|
| Health | `GET /health` |
| Auth | `POST /auth/register`, `POST /auth/login`, 🔒 `GET /auth/me` |
| Catálogos (públicos) | `GET /species`, `GET /species/<id>/breeds`, `GET /breeds?species_id=`, `GET /vaccines?species_id=` (inclui as vacinas gerais), `GET /medications` |
| 🔒 Prestadores | `GET/POST /service-providers` (`?service_type=` filtra), `GET/PUT/PATCH/DELETE /service-providers/<id>` |
| 🔒 Pets | `GET/POST /pets`, `GET/PUT/PATCH/DELETE /pets/<id>` |
| 🔒 Vacinas aplicadas | `/pets/<id>/vaccines[/<record_id>]` |
| 🔒 Medicamentos | `/pets/<id>/medications[/<record_id>]` |
| 🔒 Consultas | `/pets/<id>/vet-visits[/<record_id>]` |
| 🔒 Banho e tosa | `/pets/<id>/grooming[/<record_id>]` |
| 🔒 Dieta | `/pets/<id>/diets[/<diet_id>]` |
| 🔒 Peso | `/pets/<id>/weights[/<weight_id>]`, `GET /pets/<id>/weights/chart` (ambos aceitam `?from=AAAA-MM-DD&to=AAAA-MM-DD`) |
| 🔒 Próximos compromissos | `GET /appointments/upcoming?days=30&include_overdue=false` |

Os registros do pet seguem o mesmo padrão: `GET` lista e `POST` cria na rota da coleção; `GET`, `PUT`/`PATCH` (parcial) e `DELETE` na rota do item. Só o dono do pet acessa os registros (os demais recebem `404`).

Detalhes do contrato:

- **Peso:** `weight_kg` sai sempre como string com duas casas (`"12.50"`); o front converte com `Number()`. Na entrada aceita número ou string. `GET /weights` e `/weights/chart` vêm em ordem cronológica; o `chart` devolve `{pet_id, unit, points: [{date, weight_kg}], summary}`.
- **Datas e horas:** datas em `AAAA-MM-DD`; data e hora em ISO 8601. Em banho e tosa, horários sem fuso são tratados como UTC e a resposta sempre traz `+00:00`.
- **Prestadores:** são compartilhados entre usuários. Um prestador já usado em algum registro não pode ser excluído (`409`).
- **Dieta:** `is_current` é `true` quando a dieta não tem `end_date`.

## Arquitetura

### Application factory

A aplicação é criada em `create_app()` (`app/__init__.py`). As extensões (`db`, `migrate`) ficam em `app/extensions.py` e são inicializadas dentro da factory. Para usar o banco em qualquer módulo:

```python
from app.extensions import db
```

Não instancie `SQLAlchemy()` em outros lugares.

### Blueprints e rotas

- Cada domínio da API vive em um módulo próprio dentro de `app/routes/` (por exemplo `pets.py`, `vaccines.py`).
- Todos os blueprints são registrados em `create_app()` com o prefixo `/api`.
- O CORS está liberado apenas para o frontend de desenvolvimento (`http://localhost:5173`). Ao publicar, ajuste a origem permitida.

Para adicionar um novo blueprint:

```python
# app/routes/pets.py
from flask import Blueprint, jsonify
from ..extensions import db
from ..models import Pet

bp = Blueprint("pets", __name__)

@bp.get("/pets")
def list_pets():
    ...
```

```python
# app/__init__.py, dentro de create_app()
from .routes.pets import bp as pets_bp
app.register_blueprint(pets_bp, url_prefix="/api")
```

## Modelo de dados

Resumo das entidades (o MER completo está na documentação do projeto):

| Tabela | Descrição |
|---|---|
| `users` | Tutores. E-mail único, senha armazenada como hash. |
| `pets` | Pertence a um usuário e a uma raça. |
| `species` / `breeds` | Catálogo de espécies e raças (uma espécie tem várias raças). |
| `vaccines` | Catálogo de vacinas. A espécie é opcional (vacina geral). |
| `medications` | Catálogo de medicamentos. |
| `service_providers` | Veterinários, pet shops e similares. |
| `vaccine_records` | Vacinas aplicadas ao pet, com a data da próxima dose. |
| `medication_records` | Medicamentos administrados, com a data da próxima dose. |
| `vet_visits` | Consultas veterinárias (motivo e diagnóstico). |
| `grooming_records` | Banho, tosa e serviços de estética. |
| `diets` | Dietas, com data de início e fim opcional. |
| `weight_history` | Histórico de pesagens (`weight_kg` em `Numeric(6, 2)`). |

Decisões que valem para todo o código:

- **Cascata:** apagar um `User` apaga seus pets, e apagar um `Pet` apaga todo o histórico dele (`cascade="all, delete-orphan"`).
- **`gender`:** `'M'` ou `'F'`, garantido por `CHECK` no banco.
- **Campos opcionais:** campos *Optional* do MER são `Optional[...]` e aceitam `NULL`. `provider_id` é opcional em consultas, banho/tosa e vacinas.
- **Datas de lembrete:** `next_dose_date` e `next_appointment_date` são a base dos lembretes, que são o coração do produto. Qualquer feature de "próximos compromissos" deve partir desses campos.
- **Horários:** `created_at` é gravado em UTC (timezone-aware). Converta para o fuso do usuário apenas na apresentação.
- **Índices:** todo `pet_id` é indexado, pois quase toda consulta filtra por pet.

## Banco de dados e migrations

### Docker

```powershell
docker compose up -d      # sobe o PostgreSQL
docker compose down       # para o container (mantém os dados)
docker compose down -v    # para e APAGA o volume (perde todos os dados)
docker ps                 # confere se o container está rodando
```

> O Postgres só lê `POSTGRES_USER`, `POSTGRES_PASSWORD` e `POSTGRES_DB` **na primeira criação do volume**. Se você alterar essas credenciais depois, rode `docker compose down -v` e suba de novo, ou a conexão falhará com "password authentication failed".

### Fluxo de migrations

Sempre que alterar um modelo em `app/models/`:

```powershell
flask db migrate -m "descrição curta da mudança"
flask db upgrade
```

Regras:

1. **Revise o arquivo gerado** em `migrations/versions/` antes de aplicar. O autogenerate não detecta tudo (renomeações de colunas, por exemplo, viram *drop + add*).
2. **Versione a pasta `migrations/`** junto com a mudança no modelo, no mesmo commit.
3. **Nunca edite uma migration já aplicada** por outras pessoas. Crie uma nova.
4. Novos modelos precisam estar importados em `app/models/__init__.py`, senão o Alembic não os enxerga.
5. Para desfazer a última migration: `flask db downgrade`.

## Convenções de código

- Segredos e credenciais **somente** no `.env`. Nada de valores fixos no código.
- Senhas: sempre com hash (`werkzeug.security.generate_password_hash` / `check_password_hash`). Nunca grave senha em texto puro.
- Rotas ficam em `app/routes/`, uma por domínio. Evite regra de negócio dentro da função da rota quando ela crescer; extraia para uma camada de serviços.
- Respostas da API em JSON, com códigos HTTP coerentes (`201` criação, `404` não encontrado, `422` validação).
- Ao adicionar uma dependência, atualize o `requirements.txt`.

## Comandos úteis

```powershell
flask run                            # sobe a API em http://localhost:5000
flask seed                           # popula os catálogos (pode rodar de novo, não duplica)
flask shell                          # shell interativo com o contexto da app
flask db current                     # mostra a revisão atual do banco
flask db history                     # lista o histórico de migrations
flask db check                       # falha se algum model mudou sem migration
pip install -r requirements-dev.txt  # instala as dependências (app + dev)
pytest -q                            # roda os testes
ruff check .                         # lint
```

Ao adicionar uma dependência, inclua a linha com a versão fixa no `requirements.txt` (aplicação) ou no `requirements-dev.txt` (ferramentas de desenvolvimento). Evite `pip freeze` direto no arquivo: ele mistura as duas listas.

## Testes, lint e CI

Os testes precisam de um PostgreSQL **separado** do banco de desenvolvimento, porque apagam os dados a cada teste. Crie um banco extra (por exemplo `esnupi_db_test`) no mesmo container e aponte a `TEST_DATABASE_URL` do `.env` para ele:

```powershell
docker compose exec db psql -U <POSTGRES_USER> -d <POSTGRES_DB> -c "CREATE DATABASE esnupi_db_test"
pytest -q
```

O workflow `.github/workflows/ci.yml` roda a cada pull request (e em push na `main` e na `dev`): `ruff check`, `flask db upgrade` + `flask db check`, `flask seed` e `pytest`.

## Imagem Docker (produção)

```powershell
docker build -t esnupi-api .
docker run --rm --env-file .env esnupi-api flask db upgrade
docker run --rm --env-file .env esnupi-api flask seed
docker run --rm --env-file .env -p 8000:8000 esnupi-api
```

A imagem roda com `gunicorn` na porta 8000, como usuário sem privilégios, e não inclui testes nem ferramentas de desenvolvimento. Dentro de um container, `localhost` na `DATABASE_URL` aponta para o próprio container: use o host real do banco.

## Problemas comuns

| Sintoma | Causa e solução |
|---|---|
| `docker: command not found` / `não reconhecido` | Docker Desktop não instalado, ou terminal aberto antes da instalação. Instale, reabra o VS Code e use o **PowerShell** (o Git Bash do VS Code pode estar com o PATH incompleto). |
| `docker compose up` falha | O Docker Desktop precisa estar aberto e totalmente iniciado. |
| `password authentication failed` | Credenciais do `.env` diferentes das usadas na criação do volume. Veja a seção de Docker acima. |
| Porta 5432 ocupada | Há outro PostgreSQL local. Mude o compose para `"5433:5432"` e a `DATABASE_URL` para a porta 5433. |
| Erro ao ativar o venv no PowerShell | Política de execução bloqueando scripts. Veja o comando no Setup rápido. |
| `pip install -r requirements.txt` falha com erro de encoding | O arquivo foi gerado em UTF-16 (PowerShell 5). Gere de novo com `Out-File -Encoding utf8`. |
| Migration vazia ou sem tabelas | O modelo não foi importado. Confira `from . import models` em `create_app()`. |
| `gunicorn` não funciona no Windows | Gunicorn só roda em Linux/macOS. Em desenvolvimento use `flask run`; para um servidor local de produção no Windows, use `waitress-serve --port=5000 wsgi:app`. |

## Status do projeto

- [x] Estrutura base (factory, config, extensões)
- [x] Modelos e migrations do MER
- [x] Health check
- [x] Autenticação (registro e login com JWT)
- [x] CRUD de pets
- [x] CRUD dos registros (vacinas, medicamentos, consultas, banho/tosa, dieta, peso)
- [x] Endpoint de próximos compromissos (lembretes)
- [x] Catálogos públicos e seed de espécies, raças, vacinas e medicamentos
- [x] CRUD de prestadores de serviço
- [x] Testes automatizados (pytest) e CI (GitHub Actions)
- [x] Dockerfile com gunicorn
- [ ] Deploy

## Contribuindo

1. Crie uma branch a partir da principal: `git checkout -b feat/nome-da-feature`.
2. Antes de abrir o pull request, confirme que `flask run` sobe sem erros, que `/api/health` responde e que `pytest -q` e `ruff check .` passam.


## Regras de nomenclatura de commits
Nomeie seu novo commit seguindo os padrões abaixo. Seu commit deve conter 2 partes:

1. Tipo de mudança/funcionalidade:

 * **build**: mudanças na estrutura/arquitetura do projeto (criação e exclusão de pastas e/ou exclusão de arquivos);
 * **docs**: apenas mudanças na documentação;
 * **feat**: nova funcionalidade (mais utilizado);
 * **fix**: correção de bugs;
 * **test**: adicionar ou corrigir testes;
 * **perf**: mudança de código para melhorar sua performance;
 * **refactor**: mudança de código que não adiciona uma funcionalidade e também não corrige um bug;
 * **style**: mudanças no código que não afetam seu significado (espaço em branco, formatação, ponto e vírgula, etc).

2. O que o código faz:
    Descreva de forma resumida e com palavras-chaves a funcionalidade do seu código.

**Exemplo de commit:** feat: user registration functionality