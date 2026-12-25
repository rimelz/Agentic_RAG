-- Schéma relationnel : un type regroupe des affaires, une affaire regroupe des condamnations.

CREATE TABLE types_arnaque (
    id          INTEGER PRIMARY KEY,
    nom         TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL
);

CREATE TABLE affaires (
    id                   INTEGER PRIMARY KEY,
    type_id              INTEGER NOT NULL REFERENCES types_arnaque(id),
    nom                  TEXT NOT NULL UNIQUE,
    annee_effondrement   INTEGER NOT NULL,
    montant_millions_usd REAL NOT NULL CHECK (montant_millions_usd > 0),  -- ampleur estimée
    victimes             INTEGER,                                         -- NULL si aucune estimation fiable
    source_url           TEXT NOT NULL
);

CREATE TABLE condamnations (
    id         INTEGER PRIMARY KEY,
    affaire_id INTEGER NOT NULL REFERENCES affaires(id),
    personne   TEXT NOT NULL,
    role       TEXT NOT NULL,
    annee      INTEGER NOT NULL,
    peine_mois INTEGER NOT NULL CHECK (peine_mois > 0),         -- peine de prison prononcée, en mois
    source_url TEXT NOT NULL
);

CREATE INDEX idx_affaires_type ON affaires(type_id);
CREATE INDEX idx_condamnations_affaire ON condamnations(affaire_id);
