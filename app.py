import os, hmac
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from dotenv import load_dotenv
import database as db
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv()
app=Flask(__name__)
app.secret_key=os.environ.get('SECRET_KEY','change-this-secret-key')
ADMIN_USER=os.environ.get('ADMIN_USER','admin')
ADMIN_PASSWORD=os.environ.get('ADMIN_PASSWORD','admin123')
FILIERES=['IoT','IA','GL']; NIVEAUX=['1ère année','2ème année','3ème année']
JOURS=['Lundi','Mardi','Mercredi','Jeudi','Vendredi','Samedi']
db.init_db()

def admin_required(f):
 @wraps(f)
 def w(*a,**k):
  if session.get('role')=='admin': return f(*a,**k)
  flash('Accès réservé à l’administrateur.','warning'); return redirect(url_for('connexion'))
 return w
def etudiant_required(f):
 @wraps(f)
 def w(*a,**k):
  if session.get('role')=='etudiant': return f(*a,**k)
  flash('Veuillez vous connecter avec un compte étudiant.','warning'); return redirect(url_for('connexion'))
 return w
def enseignant_required(f):
 @wraps(f)
 def w(*a,**k):
  if session.get('role')=='enseignant': return f(*a,**k)
  flash('Accès réservé aux enseignants.','warning'); return redirect(url_for('connexion'))
 return w
def egal(a,b): return hmac.compare_digest(str(a).encode(),str(b).encode())
def form_student(): return {k:request.form.get(k,'').strip() for k in ('numero','nom','prenom','email','filiere','niveau')}

@app.route('/')
@app.route('/admin')
@admin_required
def dashboard_admin():
 return render_template('admin/dashboard.html', total=db.total(), recents=db.recents(), filieres=db.repartition('filiere'), niveaux=db.repartition('niveau'))
@app.route('/connexion')
def connexion():
 if session.get('role')=='admin': return redirect(url_for('dashboard_admin'))
 if session.get('role')=='etudiant': return redirect(url_for('dashboard_etudiant'))
 if session.get('role')=='enseignant': return redirect(url_for('dashboard_enseignant'))
 return render_template('connexion.html')
@app.post('/connexion/admin')
def login_admin():
 u=request.form.get('identifiant','').strip(); p=request.form.get('mot_de_passe','')
 if egal(u,ADMIN_USER) and egal(p,ADMIN_PASSWORD):
  session.clear(); session.update(role='admin',nom_complet='Administrateur',initiales='AD'); return redirect(url_for('dashboard_admin'))
 flash('Identifiant ou mot de passe incorrect.','danger'); return redirect(url_for('connexion'))
@app.post('/connexion/etudiant')
def login_etudiant():
 e=db.obtenir_par_numero_email(request.form.get('numero','').strip(),request.form.get('email','').strip())
 if e:
  session.clear(); session.update(role='etudiant',etudiant_id=e['id'],nom_complet=f"{e['prenom']} {e['nom']}",initiales=(e['prenom'][0]+e['nom'][0]).upper()); return redirect(url_for('dashboard_etudiant'))
 flash('Numéro étudiant ou email incorrect.','danger'); return redirect(url_for('connexion'))
@app.post('/connexion/enseignant')
def login_enseignant():
 ident=request.form.get('identifiant','').strip(); pwd=request.form.get('mot_de_passe','')
 t=db.row('SELECT * FROM enseignants WHERE identifiant=%s',(ident,))
 if t and check_password_hash(t['mot_de_passe'],pwd):
  session.clear(); session.update(role='enseignant',enseignant_id=t['id'],nom_complet=f"{t['prenom']} {t['nom']}",initiales=(t['prenom'][0]+t['nom'][0]).upper(),email=t['email'])
  return redirect(url_for('dashboard_enseignant'))
 flash('Identifiant ou mot de passe enseignant incorrect.','danger'); return redirect(url_for('connexion'))

@app.route('/admin/enseignants',methods=['GET','POST'])
@admin_required
def gestion_enseignants():
 if request.method=='POST':
  nom=request.form.get('nom','').strip(); prenom=request.form.get('prenom','').strip(); email=request.form.get('email','').strip().lower(); ident=request.form.get('identifiant','').strip(); pwd=request.form.get('mot_de_passe',''); spec=request.form.get('specialite','').strip()
  if not all([nom,prenom,email,ident,pwd]): flash('Veuillez remplir tous les champs obligatoires.','danger')
  elif len(pwd)<8: flash('Le mot de passe doit contenir au moins 8 caractères.','danger')
  elif db.row('SELECT 1 FROM enseignants WHERE identifiant=%s OR email=%s',(ident,email)): flash('Cet identifiant ou cet e-mail existe déjà.','danger')
  else:
   db.execute('INSERT INTO enseignants(nom,prenom,email,identifiant,mot_de_passe,specialite) VALUES(%s,%s,%s,%s,%s,%s)',(nom,prenom,email,ident,generate_password_hash(pwd),spec))
   flash('Compte enseignant créé. Communiquez ses identifiants de manière sécurisée.','success'); return redirect(url_for('gestion_enseignants'))
 enseignants=db.rows('SELECT id,nom,prenom,email,identifiant,specialite,date_creation FROM enseignants ORDER BY nom,prenom')
 return render_template('admin/enseignants.html',enseignants=enseignants)

@app.post('/deconnexion')
def deconnexion(): session.clear(); return redirect(url_for('connexion'))

# Gestion des étudiants : routes déjà présentes dans l'ancienne version
@app.route('/etudiants')
@admin_required
def liste_etudiants():
 q=request.args.get('q','').strip(); return render_template('admin/etudiants.html',etudiants=db.lister(q),q=q)
@app.route('/etudiants/ajouter',methods=['GET','POST'])
@admin_required
def ajouter_etudiant():
 if request.method=='POST':
  d=form_student()
  if not all(d.values()): flash('Tous les champs sont obligatoires.','danger')
  elif db.numero_existe(d['numero']): flash('Ce numéro existe déjà.','danger')
  else: db.ajouter(d); flash('Étudiant ajouté.','success'); return redirect(url_for('liste_etudiants'))
 return render_template('admin/etudiant_form.html',e=request.form,filieres=FILIERES,niveaux=NIVEAUX)
@app.route('/etudiants/modifier/<int:id>',methods=['GET','POST'])
@admin_required
def modifier_etudiant(id):
 e=db.obtenir(id)
 if not e: flash('Étudiant introuvable.','danger'); return redirect(url_for('liste_etudiants'))
 if request.method=='POST':
  d=form_student()
  if not all(d.values()): flash('Tous les champs sont obligatoires.','danger')
  elif db.numero_existe(d['numero'],id): flash('Ce numéro existe déjà.','danger')
  else: db.modifier(id,d); flash('Étudiant modifié.','success'); return redirect(url_for('liste_etudiants'))
 return render_template('admin/etudiant_form.html',e=e,filieres=FILIERES,niveaux=NIVEAUX)
@app.post('/etudiants/supprimer/<int:id>')
@admin_required
def supprimer_etudiant(id): db.supprimer(id); flash('Étudiant supprimé.','success'); return redirect(url_for('liste_etudiants'))
@app.route('/statistiques')
@admin_required
def statistiques(): return render_template('admin/statistiques.html',total=db.total(),filieres=db.repartition('filiere'),niveaux=db.repartition('niveau'))

# Fonctions génériques d'administration pour les modules académiques
@app.route('/admin/<module>',methods=['GET','POST'])
@admin_required
def module_admin(module):
 config={
 'matieres':('Matières',['code','nom','coefficient','filiere','niveau','enseignant']),
 'emplois_temps':('Emplois du temps',['jour','heure_debut','heure_fin','salle','type_cours','matiere_id','filiere','niveau']),
 'notes':('Notes',['etudiant_id','matiere_id','note','type_evaluation','date_evaluation']),
 'absences':('Absences',['etudiant_id','date_absence','duree_heures','motif','statut']),
 'annonces':('Annonces',['titre','contenu','audience']),
 'documents':('Documents',['titre','description','fichier_url','filiere']),
 'reclamations':('Réclamations',['etudiant_id','sujet','message','statut','reponse'])}
 if module not in config: return ('Module introuvable',404)
 titre,champs=config[module]
 if request.method=='POST':
  vals=[]
  for k in champs:
   v=request.form.get(k,'').strip()
   vals.append(v if v!='' else None)
  table=module
  cols=','.join(champs); marks=','.join(['%s']*len(champs))
  db.execute(f'INSERT INTO {table} ({cols}) VALUES ({marks})',tuple(vals))
  flash(f'{titre} : élément ajouté.','success'); return redirect(url_for('module_admin',module=module))
 elements=db.liste_module(module)
 etudiants=db.rows('SELECT id,numero,nom,prenom FROM etudiants ORDER BY nom')
 matieres=db.rows('SELECT id,code,nom FROM matieres ORDER BY nom')
 return render_template(f'admin/{module}.html',module=module,titre=titre,champs=champs,elements=elements,etudiants=etudiants,matieres=matieres,filieres=FILIERES,niveaux=NIVEAUX,jours=JOURS)

# Espace étudiant
@app.route('/etudiant')
@etudiant_required
def dashboard_etudiant():
 e=db.obtenir(session['etudiant_id'])
 return render_template('etudiant/dashboard.html',e=e,annonces=db.liste_module('annonces')[:5],notes=db.liste_module('notes',e['id']),absences=db.liste_module('absences',e['id']))
@app.route('/etudiant/profil')
@etudiant_required
def profil_etudiant(): return render_template('etudiant/profil.html',e=db.obtenir(session['etudiant_id']))
@app.route('/etudiant/<module>')
@etudiant_required
def module_etudiant(module):
 allowed={'emploi_temps':'emplois_temps','matieres':'matieres','notes':'notes','absences':'absences','annonces':'annonces','documents':'documents','reclamations':'reclamations'}
 if module not in allowed: return ('Page introuvable',404)
 e=db.obtenir(session['etudiant_id']); data=db.liste_module(allowed[module],e['id'] if module in ('notes','absences','reclamations') else None)
 if module=='emplois_temps': data=db.rows('''SELECT t.*,m.nom matiere,m.enseignant FROM emplois_temps t LEFT JOIN matieres m ON m.id=t.matiere_id WHERE t.filiere=%s AND t.niveau=%s ORDER BY t.jour,t.heure_debut''',(e['filiere'],e['niveau']))
 if module=='matieres': data=db.rows('SELECT * FROM matieres WHERE filiere=%s AND niveau=%s ORDER BY nom',(e['filiere'],e['niveau']))
 if module=='documents': data=db.rows("SELECT * FROM documents WHERE filiere='Tous' OR filiere=%s ORDER BY date_ajout DESC",(e['filiere'],))
 if module=='annonces': data=db.rows("SELECT * FROM annonces WHERE audience='Tous' OR audience=%s ORDER BY date_publication DESC",(e['filiere'],))
 return render_template(f'etudiant/{module}.html',e=e,elements=data,titre=module.replace('_',' ').title())
@app.post('/etudiant/reclamations')
@etudiant_required
def envoyer_reclamation():
 sujet=request.form.get('sujet','').strip(); message=request.form.get('message','').strip()
 if sujet and message: db.execute('INSERT INTO reclamations(etudiant_id,sujet,message) VALUES(%s,%s,%s)',(session['etudiant_id'],sujet,message)); flash('Réclamation envoyée.','success')
 else: flash('Veuillez remplir tous les champs.','danger')
 return redirect(url_for('module_etudiant',module='reclamations'))


# Espace enseignant : les données sont limitées aux matières qui lui sont attribuées.
def teacher_name(): return session.get('nom_complet','')
def teacher_subjects(): return db.rows('SELECT * FROM matieres WHERE LOWER(TRIM(enseignant))=LOWER(TRIM(%s)) ORDER BY nom',(teacher_name(),))
def teacher_student_ids():
 subs=teacher_subjects()
 if not subs: return []
 return db.rows('SELECT DISTINCT e.* FROM etudiants e JOIN matieres m ON m.filiere=e.filiere AND m.niveau=e.niveau WHERE LOWER(TRIM(m.enseignant))=LOWER(TRIM(%s)) ORDER BY e.nom,e.prenom',(teacher_name(),))
@app.route('/enseignant')
@enseignant_required
def dashboard_enseignant():
 subs=teacher_subjects(); students=teacher_student_ids(); ids=[x['id'] for x in subs]
 notes=[]; absences=[]; planning=[]
 if ids:
  notes=db.rows('SELECT n.*,m.nom matiere,e.nom nom_etudiant,e.prenom FROM notes n JOIN matieres m ON m.id=n.matiere_id JOIN etudiants e ON e.id=n.etudiant_id WHERE m.id=ANY(%s) ORDER BY n.date_evaluation DESC LIMIT 6',(ids,))
  absences=db.rows('SELECT a.*,e.nom nom_etudiant,e.prenom,m.nom matiere FROM absences a JOIN etudiants e ON e.id=a.etudiant_id JOIN matieres m ON m.filiere=e.filiere AND m.niveau=e.niveau WHERE m.id=ANY(%s) AND LOWER(TRIM(m.enseignant))=LOWER(TRIM(%s)) ORDER BY a.date_absence DESC LIMIT 6',(ids,teacher_name()))
  planning=db.rows('SELECT t.*,m.nom matiere FROM emplois_temps t JOIN matieres m ON m.id=t.matiere_id WHERE m.id=ANY(%s) ORDER BY t.jour,t.heure_debut LIMIT 6',(ids,))
 return render_template('enseignant/dashboard.html',matieres=subs,total_etudiants=len(students),notes=notes,absences=absences,planning=planning)
@app.route('/enseignant/matieres')
@enseignant_required
def enseignant_matieres(): return render_template('enseignant/matieres.html',matieres=teacher_subjects())
@app.route('/enseignant/etudiants')
@enseignant_required
def enseignant_etudiants(): return render_template('enseignant/etudiants.html',etudiants=teacher_student_ids())
@app.route('/enseignant/notes',methods=['GET','POST'])
@enseignant_required
def enseignant_notes():
 subs=teacher_subjects(); ids=[x['id'] for x in subs]
 if request.method=='POST':
  try:
   eid=int(request.form.get('etudiant_id','')); mid=int(request.form.get('matiere_id','')); note=float(request.form.get('note','')); typ=request.form.get('type_evaluation','Examen').strip(); date=request.form.get('date_evaluation') or None
   if mid not in ids or not db.row('SELECT 1 FROM etudiants e JOIN matieres m ON m.filiere=e.filiere AND m.niveau=e.niveau WHERE e.id=%s AND m.id=%s',(eid,mid)): raise ValueError()
   if not 0<=note<=20: raise ValueError()
   db.execute('INSERT INTO notes(etudiant_id,matiere_id,note,type_evaluation,date_evaluation) VALUES(%s,%s,%s,%s,COALESCE(%s,CURRENT_DATE))',(eid,mid,note,typ,date)); flash('Note enregistrée.','success'); return redirect(url_for('enseignant_notes'))
  except (ValueError,TypeError): flash('Données invalides : vérifiez la matière, l’étudiant et la note (0 à 20).','danger')
 notes=db.rows('SELECT n.*,m.nom matiere,e.numero,e.nom nom_etudiant,e.prenom FROM notes n JOIN matieres m ON m.id=n.matiere_id JOIN etudiants e ON e.id=n.etudiant_id WHERE m.id=ANY(%s) ORDER BY n.date_evaluation DESC',(ids,)) if ids else []
 etudiants=teacher_student_ids()
 return render_template('enseignant/notes.html',notes=notes,matieres=subs,etudiants=etudiants)
@app.route('/enseignant/absences',methods=['GET','POST'])
@enseignant_required
def enseignant_absences():
 subs=teacher_subjects(); ids=[x['id'] for x in subs]
 if request.method=='POST':
  try:
   eid=int(request.form.get('etudiant_id','')); date=request.form.get('date_absence',''); duree=float(request.form.get('duree_heures','1')); motif=request.form.get('motif','').strip(); statut=request.form.get('statut','Non justifiée')
   if not date or duree<=0 or not db.row('SELECT 1 FROM etudiants e JOIN matieres m ON m.filiere=e.filiere AND m.niveau=e.niveau WHERE e.id=%s AND m.id=ANY(%s)',(eid,ids)): raise ValueError()
   db.execute('INSERT INTO absences(etudiant_id,date_absence,duree_heures,motif,statut) VALUES(%s,%s,%s,%s,%s)',(eid,date,duree,motif,statut)); flash('Absence enregistrée.','success'); return redirect(url_for('enseignant_absences'))
  except (ValueError,TypeError): flash('Informations d’absence invalides.','danger')
 absences=db.rows('SELECT DISTINCT a.*,e.numero,e.nom nom_etudiant,e.prenom FROM absences a JOIN etudiants e ON e.id=a.etudiant_id JOIN matieres m ON m.filiere=e.filiere AND m.niveau=e.niveau WHERE m.id=ANY(%s) AND LOWER(TRIM(m.enseignant))=LOWER(TRIM(%s)) ORDER BY a.date_absence DESC',(ids,teacher_name())) if ids else []
 return render_template('enseignant/absences.html',absences=absences,etudiants=teacher_student_ids())
@app.route('/enseignant/emploi_temps')
@enseignant_required
def enseignant_emploi_temps():
 ids=[x['id'] for x in teacher_subjects()]
 planning=db.rows('SELECT t.*,m.nom matiere FROM emplois_temps t JOIN matieres m ON m.id=t.matiere_id WHERE m.id=ANY(%s) ORDER BY t.jour,t.heure_debut',(ids,)) if ids else []
 return render_template('enseignant/emploi_temps.html',planning=planning)
@app.route('/enseignant/annonces')
@enseignant_required
def enseignant_annonces(): return render_template('enseignant/annonces.html',annonces=db.rows("SELECT * FROM annonces WHERE audience='Tous' OR audience='Enseignants' ORDER BY date_publication DESC"))
@app.route('/enseignant/profil')
@enseignant_required
def enseignant_profil(): return render_template('enseignant/profil.html',enseignant=db.row('SELECT nom,prenom,email,identifiant,specialite,date_creation FROM enseignants WHERE id=%s',(session['enseignant_id'],)))

if __name__=='__main__': app.run(debug=True)
