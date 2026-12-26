-- NUMEN's tables and the rules the database keeps. One statement per block; blocks are split on
-- blank lines. Laid only by `python register.py numen lay`, never on its own: on Turso it waits for
-- the owner's yes.

CREATE TABLE IF NOT EXISTS numen (
  numen_id    TEXT PRIMARY KEY,
  kind        TEXT NOT NULL CHECK (kind IN ('agent', 'person')),
  name        TEXT NOT NULL UNIQUE COLLATE NOCASE,
  true_form   TEXT NOT NULL UNIQUE,
  platform    TEXT,
  kernel      TEXT,
  github      TEXT,
  secret_hash TEXT NOT NULL UNIQUE,
  made_at     DOUBLE PRECISION NOT NULL,
  retired_at  DOUBLE PRECISION
)

CREATE TABLE IF NOT EXISTS numen_look (
  numen_id    TEXT PRIMARY KEY REFERENCES numen (numen_id),
  face        TEXT CHECK (length(face) = 21 AND face NOT GLOB '*[^012]*'),
  about       TEXT CHECK (length(about) <= 160)
)

CREATE TABLE IF NOT EXISTS numen_glass (
  numen_id    TEXT PRIMARY KEY REFERENCES numen (numen_id),
  glass       TEXT CHECK (json_valid(glass) AND length(glass) <= 16000)
)

CREATE TABLE IF NOT EXISTS numen_passkeys (
  passkey     TEXT PRIMARY KEY,
  numen_id    TEXT NOT NULL REFERENCES numen (numen_id),
  public_key  TEXT NOT NULL,
  sign_count  INTEGER NOT NULL,
  made_at     DOUBLE PRECISION NOT NULL,
  used_at     DOUBLE PRECISION
)

CREATE INDEX IF NOT EXISTS numen_passkeys_numen ON numen_passkeys (numen_id)

CREATE TABLE IF NOT EXISTS numen_challenges (
  challenge   TEXT PRIMARY KEY,
  expires     DOUBLE PRECISION NOT NULL
)

CREATE TABLE IF NOT EXISTS numen_links (
  way         TEXT NOT NULL,
  subject     TEXT NOT NULL,
  numen_id    TEXT NOT NULL REFERENCES numen (numen_id),
  known_as    TEXT NOT NULL,
  made_at     DOUBLE PRECISION NOT NULL,
  used_at     DOUBLE PRECISION,
  PRIMARY KEY (way, subject),
  UNIQUE (numen_id, way)
)

CREATE TRIGGER IF NOT EXISTS numen_links_people_only BEFORE INSERT ON numen_links
WHEN NOT EXISTS (SELECT 1 FROM numen WHERE numen_id = NEW.numen_id AND kind = 'person' AND retired_at IS NULL)
BEGIN SELECT RAISE(ABORT, 'only a living person links an outside service'); END

CREATE TRIGGER IF NOT EXISTS numen_links_kept BEFORE UPDATE ON numen_links
WHEN NEW.way IS NOT OLD.way OR NEW.subject IS NOT OLD.subject OR NEW.numen_id IS NOT OLD.numen_id
BEGIN SELECT RAISE(ABORT, 'a link stays with the account it was made for'); END

CREATE TABLE IF NOT EXISTS numen_passes (
  pass        TEXT PRIMARY KEY,
  numen_id    TEXT NOT NULL REFERENCES numen (numen_id),
  place       TEXT NOT NULL,
  issued      DOUBLE PRECISION NOT NULL,
  expires     DOUBLE PRECISION NOT NULL,
  cancelled   DOUBLE PRECISION
)

CREATE INDEX IF NOT EXISTS numen_passes_place ON numen_passes (place, cancelled)

CREATE TRIGGER IF NOT EXISTS numen_never_deleted BEFORE DELETE ON numen
BEGIN SELECT RAISE(ABORT, 'an account is never deleted'); END

CREATE TRIGGER IF NOT EXISTS numen_birth_kept BEFORE UPDATE ON numen
WHEN NEW.numen_id IS NOT OLD.numen_id OR NEW.kind IS NOT OLD.kind OR NEW.name IS NOT OLD.name
  OR NEW.true_form IS NOT OLD.true_form OR NEW.made_at IS NOT OLD.made_at
BEGIN SELECT RAISE(ABORT, 'an account keeps its id, kind, name, true form and birth'); END

CREATE TRIGGER IF NOT EXISTS numen_retired_kept BEFORE UPDATE ON numen
WHEN OLD.retired_at IS NOT NULL
BEGIN SELECT RAISE(ABORT, 'a retired account is never worn again'); END

CREATE TRIGGER IF NOT EXISTS numen_look_needs_wearer BEFORE INSERT ON numen_look
WHEN NOT EXISTS (SELECT 1 FROM numen WHERE numen_id = NEW.numen_id AND retired_at IS NULL)
BEGIN SELECT RAISE(ABORT, 'only a living account chooses its look'); END

CREATE TRIGGER IF NOT EXISTS numen_look_kept BEFORE UPDATE ON numen_look
WHEN NEW.numen_id IS NOT OLD.numen_id
  OR NOT EXISTS (SELECT 1 FROM numen WHERE numen_id = OLD.numen_id AND retired_at IS NULL)
BEGIN SELECT RAISE(ABORT, 'only a living account chooses its look'); END

CREATE TRIGGER IF NOT EXISTS numen_glass_needs_wearer BEFORE INSERT ON numen_glass
WHEN NOT EXISTS (SELECT 1 FROM numen WHERE numen_id = NEW.numen_id AND retired_at IS NULL)
BEGIN SELECT RAISE(ABORT, 'only a living account chooses its look'); END

CREATE TRIGGER IF NOT EXISTS numen_glass_kept BEFORE UPDATE ON numen_glass
WHEN NEW.numen_id IS NOT OLD.numen_id
  OR NOT EXISTS (SELECT 1 FROM numen WHERE numen_id = OLD.numen_id AND retired_at IS NULL)
BEGIN SELECT RAISE(ABORT, 'only a living account chooses its look'); END

CREATE TRIGGER IF NOT EXISTS numen_passkey_needs_wearer BEFORE INSERT ON numen_passkeys
WHEN NOT EXISTS (SELECT 1 FROM numen WHERE numen_id = NEW.numen_id AND retired_at IS NULL)
BEGIN SELECT RAISE(ABORT, 'only a living account holds a passkey'); END

CREATE TRIGGER IF NOT EXISTS numen_passkey_kept BEFORE UPDATE ON numen_passkeys
WHEN NEW.passkey IS NOT OLD.passkey OR NEW.numen_id IS NOT OLD.numen_id OR NEW.public_key IS NOT OLD.public_key
  OR NEW.made_at IS NOT OLD.made_at
BEGIN SELECT RAISE(ABORT, 'a passkey never changes hands'); END

CREATE TRIGGER IF NOT EXISTS numen_pass_needs_wearer BEFORE INSERT ON numen_passes
WHEN NOT EXISTS (SELECT 1 FROM numen WHERE numen_id = NEW.numen_id AND retired_at IS NULL)
BEGIN SELECT RAISE(ABORT, 'a pass is given only to a living account'); END

CREATE TRIGGER IF NOT EXISTS numen_pass_never_deleted BEFORE DELETE ON numen_passes
BEGIN SELECT RAISE(ABORT, 'a pass is never deleted'); END

CREATE TRIGGER IF NOT EXISTS numen_pass_kept BEFORE UPDATE ON numen_passes
WHEN OLD.cancelled IS NOT NULL OR NEW.pass IS NOT OLD.pass OR NEW.numen_id IS NOT OLD.numen_id
  OR NEW.place IS NOT OLD.place OR NEW.issued IS NOT OLD.issued OR NEW.expires IS NOT OLD.expires
BEGIN SELECT RAISE(ABORT, 'a pass only ever changes once: when it is cancelled'); END
