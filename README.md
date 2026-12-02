# LevelUp — sua rotina em modo RPG

Cada missão (tarefa) concluída dá XP. A cada 100 XP você sobe de nível. Fácil +10, Média +25, Difícil +50.

**Stack:** Python 3 + Flask · SQLite (`levelup.db`, criado sozinho) · HTML/CSS/JS · `werkzeug.security` (hash de senha)

## Como executar
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Abra http://127.0.0.1:5000 e crie um herói em "Criar meu herói".

## Onde está cada item (para a Prova Oral)
| Pergunta | Onde |
|---|---|
| Validação do CPF | `cpf_valido()` em `app.py` (front: `cpfOk()` em `static/app.js`) |
| Proteção da senha | `generate_password_hash` / `check_password_hash` em `app.py` |
| Senha forte | `senha_forte()` em `app.py` |
| Campos obrigatórios (dupla validação) | `validar_usuario()`, `validar_tarefa()` e `static/app.js` |
| Duplicidade de CPF/e-mail | `validar_usuario()` + `UNIQUE` em `schema.sql` + `except IntegrityError` |
| Bloqueio sem login | decorator `@login_required` |
| Front envia ao back | formulários `method="post"` nas rotas do `app.py` |
| XP e nível | `concluir()` e `nivel_info()` |

## Testes de estresse sugeridos
Login inválido · senha fraca (`abc123`) · campos em branco · CPF `111.111.111-11` · cadastro duplicado · acessar `/dashboard` sem login.
