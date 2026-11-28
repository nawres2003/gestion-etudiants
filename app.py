import os
from flask import Flask, render_template, request, redirect, url_for, flash
from dotenv import load_dotenv
import database as db

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret")

FILIERES = ["IoT", "IA", "GL"]
NIVEAUX = ["1ère année", "2ème année", "3ème année"]

db.init_db()


def lire_formulaire():
    champs = ("numero", "nom", "prenom", "email", "filiere", "niveau")
    return {c: request.form.get(c, "").strip() for c in champs}


@app.route("/")
def index():
    par_filiere = db.repartition("filiere")
    par_niveau = db.repartition("niveau")
    top = max(par_filiere, key=lambda x: x[1])[0] if par_filiere else "-"
    return render_template("index.html", total=db.total(),
                           par_filiere=par_filiere, par_niveau=par_niveau,
                           top=top, recents=db.recents(5))


@app.route("/etudiants")
def liste():
    q = request.args.get("q", "").strip()
    return render_template("etudiants.html", etudiants=db.lister(q), q=q)


@app.route("/etudiants/ajouter", methods=["GET", "POST"])
def ajouter():
    if request.method == "POST":
        data = lire_formulaire()
        if not all(data.values()):
            flash("Tous les champs sont obligatoires.", "danger")
        elif db.numero_existe(data["numero"]):
            flash("Ce numéro étudiant existe déjà.", "danger")
        else:
            db.ajouter(data)
            flash("Étudiant ajouté avec succès.", "success")
            return redirect(url_for("liste"))
    return render_template("ajouter.html", filieres=FILIERES, niveaux=NIVEAUX, v=request.form)


@app.route("/etudiants/modifier/<int:id>", methods=["GET", "POST"])
def modifier(id):
    e = db.obtenir(id)
    if e is None:
        flash("Étudiant introuvable.", "danger")
        return redirect(url_for("liste"))
    if request.method == "POST":
        data = lire_formulaire()
        if not all(data.values()):
            flash("Tous les champs sont obligatoires.", "danger")
        elif db.numero_existe(data["numero"], exclure_id=id):
            flash("Ce numéro étudiant existe déjà.", "danger")
        else:
            db.modifier(id, data)
            flash("Étudiant modifié avec succès.", "success")
            return redirect(url_for("liste"))
    return render_template("modifier.html", e=e, filieres=FILIERES, niveaux=NIVEAUX)


@app.route("/etudiants/supprimer/<int:id>", methods=["POST"])
def supprimer(id):
    if db.obtenir(id):
        db.supprimer(id)
        flash("Étudiant supprimé.", "warning")
    return redirect(url_for("liste"))


@app.route("/statistiques")
def statistiques():
    return render_template("statistiques.html", total=db.total(),
                           par_filiere=db.repartition("filiere"),
                           par_niveau=db.repartition("niveau"))


if __name__ == "__main__":
    app.run(debug=True)