CREATE TABLE IF NOT EXISTS usuarios (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  nome       TEXT NOT NULL,
  email      TEXT NOT NULL UNIQUE,
  cpf        TEXT NOT NULL UNIQUE,
  telefone   TEXT NOT NULL,
  senha_hash TEXT NOT NULL,
  xp_total   INTEGER NOT NULL DEFAULT 0,
  criado_em  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tarefas (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  usuario_id   INTEGER NOT NULL,
  titulo       TEXT NOT NULL,
  descricao    TEXT,
  dificuldade  TEXT NOT NULL CHECK (dificuldade IN ('facil','media','dificil')),
  xp           INTEGER NOT NULL,
  concluida    INTEGER NOT NULL DEFAULT 0,
  criada_em    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  concluida_em TEXT,
  FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE
);
