import csv
from collections import Counter, defaultdict
from itertools import permutations
from pathlib import Path

FICHIER = Path(__file__).with_name("defi1_tickets_marche.csv")
SEUIL_SUPPORT = 0.05
seuil_confiance = 0.20  # 20 % par défaut, modifiable dans le menu


def charger_tickets():
    """Lit le CSV attendu : une ligne par article acheté, avec ticket et article."""
    if not FICHIER.exists():
        print(f"\nFichier introuvable : {FICHIER.name}")
        print("Place le fichier CSV dans le même dossier que ce programme.")
        return None

    # Détecte automatiquement les séparateurs les plus courants.
    with FICHIER.open("r", encoding="utf-8-sig", newline="") as fichier:
        extrait = fichier.read(2048)
        fichier.seek(0)
        try:
            dialecte = csv.Sniffer().sniff(extrait, delimiters=";,|\t")
        except csv.Error:
            dialecte = csv.excel
        lecteur = csv.DictReader(fichier, dialect=dialecte)

        if not lecteur.fieldnames:
            print("Le fichier CSV est vide ou ne possède pas d'en-têtes.")
            return None

        # Tolère les majuscules et les espaces dans les noms de colonnes.
        colonnes = {nom.strip().lower(): nom for nom in lecteur.fieldnames}
        if "ticket" not in colonnes or "article" not in colonnes:
            print("Colonnes attendues : ticket et article.")
            print("Colonnes trouvées :", ", ".join(lecteur.fieldnames))
            return None

        tickets = defaultdict(set)
        for ligne in lecteur:
            numero = (ligne.get(colonnes["ticket"]) or "").strip()
            article = (ligne.get(colonnes["article"]) or "").strip()
            if numero and article:
                tickets[numero].add(article)

    if not tickets:
        print("Aucun achat exploitable dans le fichier.")
        return None
    return dict(tickets)


def calculer_statistiques(tickets):
    nombre_tickets = len(tickets)
    ventes = Counter()
    presence = Counter()

    for articles in tickets.values():
        for article in articles:
            ventes[article] += 1
            presence[article] += 1

    # Chaque règle est orientée : A -> B et B -> A sont calculées séparément.
    regles = []
    articles = sorted(ventes)
    for a, b in permutations(articles, 2):
        nombre_ensemble = sum(
            1 for panier in tickets.values() if a in panier and b in panier
        )
        support = nombre_ensemble / nombre_tickets
        confiance = nombre_ensemble / presence[a]
        lift = confiance / (presence[b] / nombre_tickets)

        # Exigence de l'US 1B : écarter les paires présentes dans moins de 5 %.
        if support >= SEUIL_SUPPORT:
            regles.append({
                "a": a,
                "b": b,
                "ensemble": nombre_ensemble,
                "support": support,
                "confiance": confiance,
                "lift": lift,
            })

    return nombre_tickets, ventes, regles


def afficher_ventes(nombre_tickets, ventes):
    print("\n--- US 1A : VENTES ---")
    print(f"Nombre de tickets : {nombre_tickets}")
    print("Les 5 articles les plus vendus :")
    for rang, (article, quantite) in enumerate(ventes.most_common(5), start=1):
        print(f"{rang}. {article} : présent dans {quantite} tickets")


def afficher_paires(regles):
    print("\n--- US 1B : PAIRES D'ARTICLES ---")
    if not regles:
        print("Aucune paire ne dépasse le seuil de support de 5 %.")
        return
    regles_triees = sorted(regles, key=lambda r: (r["support"], r["confiance"]), reverse=True)
    for r in regles_triees:
        print(
            f"{r['a']} => {r['b']} | "
            f"support : {r['support']:.1%} ({r['ensemble']} tickets) | "
            f"confiance : {r['confiance']:.1%}"
        )


def souffler_suggestions(regles, seuil):
    print("\n--- US 1C : SUGGESTIONS AU VENDEUR ---")
    article = input("Quel article le client vient-il d'acheter ? ").strip()
    suggestions = [
        r for r in regles
        if r["a"].casefold() == article.casefold()
        and r["confiance"] >= seuil
    ]
    suggestions.sort(key=lambda r: r["confiance"], reverse=True)

    if not suggestions:
        print("Aucune suggestion assez fiable pour cet article.")
        return

    print("Voici les 2 suggestions, de la plus sûre à la moins sûre :")
    for r in suggestions[:2]:
        print(f"- {r['b']} (confiance : {r['confiance']:.1%})")


def regler_exigence(regles, seuil):
    print("\n--- US 1D : RÉGLER L'EXIGENCE ---")
    print(f"Seuil actuel : {seuil:.1%}")
    print(f"Nombre de règles restantes : {sum(r['confiance'] >= seuil for r in regles)}")
    saisie = input("Nouveau seuil de confiance (entre 0 et 100, Entrée pour garder) : ").strip()
    if not saisie:
        return seuil
    try:
        valeur = float(saisie)
        if not 0 <= valeur <= 100:
            raise ValueError
        nouveau_seuil = valeur / 100
        print(f"Nouveau seuil enregistré : {nouveau_seuil:.1%}")
        print(f"Nombre de règles restantes : {sum(r['confiance'] >= nouveau_seuil for r in regles)}")
        return nouveau_seuil
    except ValueError:
        print("Valeur incorrecte. Le seuil doit être compris entre 0 et 100.")
        return seuil


def verifier_associations(regles):
    print("\n--- US 1E : VRAIE ASSOCIATION ? ---")
    if not regles:
        print("Aucune règle à analyser.")
        return

    regles_triees = sorted(regles, key=lambda r: r["lift"])
    a_ecarter = [r for r in regles_triees if r["lift"] <= 1]

    print("Une association est intéressante si son lift est supérieur à 1.")
    print("Lift = confiance / proportion de tickets contenant l'article B.")
    if not a_ecarter:
        print("Aucune règle avec un lift inférieur ou égal à 1.")
    else:
        print("\nExemples de règles à écarter :")
        for r in a_ecarter[:5]:
            print(
                f"- {r['a']} => {r['b']} : lift = {r['lift']:.2f}. "
                "L'association n'est pas plus fréquente que le hasard."
            )

    meilleure = max(regles, key=lambda r: r["lift"])
    print(
        f"\nExemple d'association intéressante : {meilleure['a']} => {meilleure['b']} "
        f"(lift = {meilleure['lift']:.2f})."
    )


def main():
    global seuil_confiance
    tickets = charger_tickets()
    if tickets is None:
        return

    nombre_tickets, ventes, regles = calculer_statistiques(tickets)
    print("Bienvenue dans l'application du marché de Noël !")
    print(f"{nombre_tickets} tickets chargés avec succès.")

    while True:
        print("\n========== MENU ==========")
        print("1 - Voir les ventes (US 1A)")
        print("2 - Trouver les paires (US 1B)")
        print("3 - Souffler 2 suggestions au vendeur (US 1C)")
        print("4 - Régler le seuil de confiance (US 1D)")
        print("5 - Vérifier les vraies associations (US 1E)")
        print("0 - Quitter")
        choix = input("Votre choix : ").strip()

        if choix == "1":
            afficher_ventes(nombre_tickets, ventes)
        elif choix == "2":
            afficher_paires(regles)
        elif choix == "3":
            souffler_suggestions(regles, seuil_confiance)
        elif choix == "4":
            seuil_confiance = regler_exigence(regles, seuil_confiance)
        elif choix == "5":
            verifier_associations(regles)
        elif choix == "0":
            print("À bientôt !")
            break
        else:
            print("Choix invalide. Réessaie.")


if __name__ == "__main__":
    main()
