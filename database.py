import os
import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    """Ouvre une connexion PostgreSQL (les lignes sont retournées comme des dictionnaires)."""
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def init_db():
    """Crée la table si elle n'existe pas et ajoute 4 étudiants fictifs si elle est vide."""
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS etudiants (
                id SERIAL PRIMARY KEY,
                numero VARCHAR(20) UNIQUE NOT NULL,
                nom VARCHAR(100) NOT NULL,
                prenom VARCHAR(100) NOT NULL,
                email VARCHAR(150) NOT NULL,
                filiere VARCHAR(100) NOT NULL,
                niveau VARCHAR(50) NOT NULL,
                date_creation TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        nb = conn.execute("SELECT COUNT(*) AS n FROM etudiants").fetchone()["n"]
        if nb == 0:
            conn.execute("""
                INSERT INTO etudiants (numero, nom, prenom, email, filiere, niveau) VALUES
                ('ETU001', 'Jamaoui', 'Ali', 'ali@test.com', 'IoT', '2ème année'),
                ('ETU002', 'Ben Ali', 'Sara', 'sara@test.com', 'IA', '3ème année'),
                ('ETU003', 'Trabelsi', 'Omar', 'omar@test.com', 'GL', '1ère année'),
                ('ETU004', 'Mansouri', 'Lina', 'lina@test.com', 'IoT', '3ème année')
            """)


def lister(q=""):
    with get_connection() as conn:
        if q:
            like = f"%{q}%"
            return conn.execute(
                """SELECT * FROM etudiants
                   WHERE nom ILIKE %s OR prenom ILIKE %s OR numero ILIKE %s
                   ORDER BY id""",
                (like, like, like),
            ).fetchall()
        return conn.execute("SELECT * FROM etudiants ORDER BY id").fetchall()


def obtenir(id):
    with get_connection() as conn:
        return conn.execute("SELECT * FROM etudiants WHERE id = %s", (id,)).fetchone()


def numero_existe(numero, exclure_id=None):
    with get_connection() as conn:
        if exclure_id is None:
            r = conn.execute("SELECT 1 FROM etudiants WHERE numero = %s", (numero,)).fetchone()
        else:
            r = conn.execute(
                "SELECT 1 FROM etudiants WHERE numero = %s AND id <> %s", (numero, exclure_id)
            ).fetchone()
        return r is not None


def ajouter(d):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO etudiants (numero, nom, prenom, email, filiere, niveau)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (d["numero"], d["nom"], d["prenom"], d["email"], d["filiere"], d["niveau"]),
        )


def modifier(id, d):
    with get_connection() as conn:
        conn.execute(
            """UPDATE etudiants
               SET numero=%s, nom=%s, prenom=%s, email=%s, filiere=%s, niveau=%s
               WHERE id=%s""",
            (d["numero"], d["nom"], d["prenom"], d["email"], d["filiere"], d["niveau"], id),
        )


def supprimer(id):
    with get_connection() as conn:
        conn.execute("DELETE FROM etudiants WHERE id = %s", (id,))


def recents(n=5):
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM etudiants ORDER BY id DESC LIMIT %s", (n,)
        ).fetchall()


def total():
    with get_connection() as conn:
        return conn.execute("SELECT COUNT(*) AS n FROM etudiants").fetchone()["n"]


def repartition(colonne):
    """Retourne [(valeur, effectif), ...] pour 'filiere' ou 'niveau'."""
    if colonne not in ("filiere", "niveau"):
        raise ValueError("Colonne invalide")
    with get_connection() as conn:
        lignes = conn.execute(
            f"SELECT {colonne} AS valeur, COUNT(*) AS nb FROM etudiants "
            f"GROUP BY {colonne} ORDER BY {colonne}"
        ).fetchall()
    return [(l["valeur"], l["nb"]) for l in lignes]