import os
import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv

load_dotenv()

def get_connection():
    return psycopg.connect(os.environ['DATABASE_URL'], row_factory=dict_row)

def init_db():
    with get_connection() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS etudiants (
            id SERIAL PRIMARY KEY, numero VARCHAR(20) UNIQUE NOT NULL,
            nom VARCHAR(100) NOT NULL, prenom VARCHAR(100) NOT NULL,
            email VARCHAR(150) NOT NULL, filiere VARCHAR(100) NOT NULL,
            niveau VARCHAR(50) NOT NULL, date_creation TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        c.execute('''CREATE TABLE IF NOT EXISTS matieres (
            id SERIAL PRIMARY KEY, code VARCHAR(20) UNIQUE NOT NULL,
            nom VARCHAR(120) NOT NULL, coefficient NUMERIC(4,2) NOT NULL DEFAULT 1,
            filiere VARCHAR(100) NOT NULL, niveau VARCHAR(50) NOT NULL,
            enseignant VARCHAR(120) DEFAULT '')''')
        c.execute('''CREATE TABLE IF NOT EXISTS emplois_temps (
            id SERIAL PRIMARY KEY, jour VARCHAR(20) NOT NULL,
            heure_debut TIME NOT NULL, heure_fin TIME NOT NULL,
            salle VARCHAR(50) NOT NULL, type_cours VARCHAR(30) DEFAULT 'Cours',
            matiere_id INTEGER REFERENCES matieres(id) ON DELETE SET NULL,
            filiere VARCHAR(100) NOT NULL, niveau VARCHAR(50) NOT NULL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS notes (
            id SERIAL PRIMARY KEY, etudiant_id INTEGER NOT NULL REFERENCES etudiants(id) ON DELETE CASCADE,
            matiere_id INTEGER REFERENCES matieres(id) ON DELETE SET NULL,
            note NUMERIC(5,2) NOT NULL CHECK(note >= 0 AND note <= 20),
            type_evaluation VARCHAR(50) DEFAULT 'Examen', date_evaluation DATE DEFAULT CURRENT_DATE)''')
        c.execute('''CREATE TABLE IF NOT EXISTS absences (
            id SERIAL PRIMARY KEY, etudiant_id INTEGER NOT NULL REFERENCES etudiants(id) ON DELETE CASCADE,
            date_absence DATE NOT NULL, duree_heures NUMERIC(4,2) DEFAULT 1,
            motif TEXT DEFAULT '', statut VARCHAR(30) DEFAULT 'Non justifiée')''')
        c.execute('''CREATE TABLE IF NOT EXISTS annonces (
            id SERIAL PRIMARY KEY, titre VARCHAR(180) NOT NULL, contenu TEXT NOT NULL,
            audience VARCHAR(100) DEFAULT 'Tous', date_publication TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        c.execute('''CREATE TABLE IF NOT EXISTS documents (
            id SERIAL PRIMARY KEY, titre VARCHAR(180) NOT NULL, description TEXT DEFAULT '',
            fichier_url TEXT NOT NULL, filiere VARCHAR(100) DEFAULT 'Tous',
            date_ajout TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        c.execute('''CREATE TABLE IF NOT EXISTS enseignants (
            id SERIAL PRIMARY KEY, nom VARCHAR(100) NOT NULL, prenom VARCHAR(100) NOT NULL,
            email VARCHAR(150) UNIQUE NOT NULL, identifiant VARCHAR(80) UNIQUE NOT NULL,
            mot_de_passe VARCHAR(255) NOT NULL, specialite VARCHAR(150) DEFAULT '',
            date_creation TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        c.execute('''CREATE TABLE IF NOT EXISTS reclamations (
            id SERIAL PRIMARY KEY, etudiant_id INTEGER NOT NULL REFERENCES etudiants(id) ON DELETE CASCADE,
            sujet VARCHAR(180) NOT NULL, message TEXT NOT NULL,
            statut VARCHAR(30) DEFAULT 'En attente', reponse TEXT DEFAULT '',
            date_creation TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        n = c.execute('SELECT COUNT(*) AS n FROM etudiants').fetchone()['n']
        if n == 0:
            c.execute('''INSERT INTO etudiants(numero,nom,prenom,email,filiere,niveau) VALUES
            ('ETU001','Jamaoui','Ali','ali@test.com','IoT','2ème année'),
            ('ETU002','Ben Ali','Sara','sara@test.com','IA','3ème année'),
            ('ETU003','Trabelsi','Omar','omar@test.com','GL','1ère année'),
            ('ETU004','Mansouri','Lina','lina@test.com','IoT','3ème année')''')

def rows(sql, params=()):
    with get_connection() as c: return c.execute(sql, params).fetchall()
def row(sql, params=()):
    with get_connection() as c: return c.execute(sql, params).fetchone()
def execute(sql, params=()):
    with get_connection() as c: c.execute(sql, params)

def lister(q=''):
    if q:
        x=f'%{q}%'; return rows('SELECT * FROM etudiants WHERE nom ILIKE %s OR prenom ILIKE %s OR numero ILIKE %s ORDER BY id',(x,x,x))
    return rows('SELECT * FROM etudiants ORDER BY id')
def obtenir(i): return row('SELECT * FROM etudiants WHERE id=%s',(i,))
def obtenir_par_numero_email(numero,email): return row('SELECT * FROM etudiants WHERE numero=%s AND LOWER(email)=LOWER(%s)',(numero,email))
def numero_existe(numero, exclure_id=None):
    if exclure_id is None: return row('SELECT 1 FROM etudiants WHERE numero=%s',(numero,)) is not None
    return row('SELECT 1 FROM etudiants WHERE numero=%s AND id<>%s',(numero,exclure_id)) is not None
def ajouter(d): execute('INSERT INTO etudiants(numero,nom,prenom,email,filiere,niveau) VALUES(%s,%s,%s,%s,%s,%s)',tuple(d[k] for k in ('numero','nom','prenom','email','filiere','niveau')))
def modifier(i,d): execute('UPDATE etudiants SET numero=%s,nom=%s,prenom=%s,email=%s,filiere=%s,niveau=%s WHERE id=%s',tuple(d[k] for k in ('numero','nom','prenom','email','filiere','niveau'))+(i,))
def supprimer(i): execute('DELETE FROM etudiants WHERE id=%s',(i,))
def total(): return row('SELECT COUNT(*) n FROM etudiants')['n']
def recents(n=5): return rows('SELECT * FROM etudiants ORDER BY id DESC LIMIT %s',(n,))
def repartition(col):
    if col not in ('filiere','niveau'): raise ValueError('Colonne invalide')
    return [(x['valeur'],x['nb']) for x in rows(f'SELECT {col} valeur,COUNT(*) nb FROM etudiants GROUP BY {col} ORDER BY {col}')]

def liste_module(table, etudiant=None):
    allowed={'matieres':'SELECT * FROM matieres ORDER BY nom', 'emplois_temps':'''SELECT e.*,m.nom matiere FROM emplois_temps e LEFT JOIN matieres m ON m.id=e.matiere_id ORDER BY CASE jour WHEN 'Lundi' THEN 1 WHEN 'Mardi' THEN 2 WHEN 'Mercredi' THEN 3 WHEN 'Jeudi' THEN 4 WHEN 'Vendredi' THEN 5 WHEN 'Samedi' THEN 6 ELSE 7 END,heure_debut''',
    'notes':'''SELECT n.*,m.nom matiere,et.numero,et.nom,et.prenom FROM notes n JOIN etudiants et ON et.id=n.etudiant_id LEFT JOIN matieres m ON m.id=n.matiere_id ORDER BY date_evaluation DESC''',
    'absences':'''SELECT a.*,et.numero,et.nom,et.prenom FROM absences a JOIN etudiants et ON et.id=a.etudiant_id ORDER BY date_absence DESC''',
    'annonces':'SELECT * FROM annonces ORDER BY date_publication DESC', 'documents':'SELECT * FROM documents ORDER BY date_ajout DESC',
    'reclamations':'''SELECT r.*,e.numero,e.nom,e.prenom FROM reclamations r JOIN etudiants e ON e.id=r.etudiant_id ORDER BY r.date_creation DESC'''}
    if table not in allowed: raise ValueError('Table invalide')
    sql=allowed[table]
    if etudiant is not None:
        if table in ('notes','absences','reclamations'): sql += ' ' if 'ORDER BY' in sql else ''; sql=sql.replace('ORDER BY', 'WHERE '+('n' if table=='notes' else 'a' if table=='absences' else 'r')+'.etudiant_id=%s ORDER BY',1); return rows(sql,(etudiant,))
    return rows(sql)
