"""Create the trial SQLite database and load cell-count.csv.

Run directly from the repository root: ``python load_data.py``.
"""
import csv
import sqlite3
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DATABASE = ROOT / "clinical_trial.db"
CSV_FILE = ROOT / "cell-count.csv"
POPULATIONS = ("b_cell", "cd8_t_cell", "cd4_t_cell", "nk_cell", "monocyte")

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE projects (
    project_id TEXT PRIMARY KEY
);
CREATE TABLE subjects (
    subject_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(project_id),
    indication TEXT NOT NULL,
    age INTEGER NOT NULL,
    gender TEXT NOT NULL CHECK (gender IN ('M', 'F'))
);
CREATE TABLE treatments (
    treatment_id INTEGER PRIMARY KEY,
    treatment_name TEXT NOT NULL UNIQUE
);
CREATE TABLE samples (
    sample_id TEXT PRIMARY KEY,
    subject_id TEXT NOT NULL REFERENCES subjects(subject_id),
    treatment_id INTEGER NOT NULL REFERENCES treatments(treatment_id),
    -- Some source rows have no recorded response yet; retain them as NULL.
    response TEXT CHECK (response IN ('yes', 'no') OR response IS NULL),
    sample_type TEXT NOT NULL,
    time_from_treatment_start INTEGER NOT NULL
);
CREATE TABLE populations (
    population_id INTEGER PRIMARY KEY,
    population_name TEXT NOT NULL UNIQUE
);
CREATE TABLE cell_counts (
    sample_id TEXT NOT NULL REFERENCES samples(sample_id) ON DELETE CASCADE,
    population_id INTEGER NOT NULL REFERENCES populations(population_id),
    cell_count INTEGER NOT NULL CHECK (cell_count >= 0),
    PRIMARY KEY (sample_id, population_id)
);
CREATE INDEX idx_samples_treatment_type_time ON samples(treatment_id, sample_type, time_from_treatment_start);
CREATE INDEX idx_subjects_project_indication_gender ON subjects(project_id, indication, gender);

CREATE VIEW sample_population_summary AS
SELECT s.sample_id AS sample,
       SUM(cc.cell_count) OVER (PARTITION BY s.sample_id) AS total_count,
       p.population_name AS population,
       cc.cell_count AS count,
       ROUND(100.0 * cc.cell_count / SUM(cc.cell_count) OVER (PARTITION BY s.sample_id), 6) AS percentage,
       pr.project_id AS project, su.subject_id AS subject, su.indication,
       su.gender, t.treatment_name AS treatment, s.response, s.sample_type,
       s.time_from_treatment_start
FROM samples s
JOIN subjects su ON su.subject_id = s.subject_id
JOIN projects pr ON pr.project_id = su.project_id
JOIN treatments t ON t.treatment_id = s.treatment_id
JOIN cell_counts cc ON cc.sample_id = s.sample_id
JOIN populations p ON p.population_id = cc.population_id;
"""


def load_data() -> None:
    if not CSV_FILE.exists():
        raise FileNotFoundError(f"Expected input file: {CSV_FILE}")
    if DATABASE.exists():
        DATABASE.unlink()
    with sqlite3.connect(DATABASE) as conn, CSV_FILE.open(newline="", encoding="utf-8") as handle:
        conn.executescript(SCHEMA)
        conn.executemany("INSERT INTO populations(population_name) VALUES (?)", [(p,) for p in POPULATIONS])
        population_ids = dict(conn.execute("SELECT population_name, population_id FROM populations"))
        treatment_ids: dict[str, int] = {}
        reader = csv.DictReader(handle)
        for row in reader:
            project, subject = row["project"], row["subject"]
            conn.execute("INSERT OR IGNORE INTO projects VALUES (?)", (project,))
            conn.execute(
                "INSERT OR REPLACE INTO subjects VALUES (?, ?, ?, ?, ?)",
                (subject, project, row["condition"], int(row["age"]), row["sex"]),
            )
            treatment = row["treatment"]
            if treatment not in treatment_ids:
                conn.execute("INSERT OR IGNORE INTO treatments(treatment_name) VALUES (?)", (treatment,))
                treatment_ids[treatment] = conn.execute(
                    "SELECT treatment_id FROM treatments WHERE treatment_name = ?", (treatment,)
                ).fetchone()[0]
            sample = row["sample"]
            conn.execute(
                "INSERT INTO samples VALUES (?, ?, ?, ?, ?, ?)",
                (sample, subject, treatment_ids[treatment], row["response"] or None, row["sample_type"], int(row["time_from_treatment_start"])),
            )
            conn.executemany(
                "INSERT INTO cell_counts VALUES (?, ?, ?)",
                [(sample, population_ids[p], int(row[p])) for p in POPULATIONS],
            )
        conn.commit()
    print(f"Loaded {DATABASE.name}")


if __name__ == "__main__":
    load_data()
