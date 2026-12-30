# Utilisation des activations et de leur main courante

Cette notice décrit ce qui est disponible. La fiche de la structure gestionnaire est décrite dans [STRUCTURE.md](STRUCTURE.md). Le carnet de log du poste reste distinct : il enregistre les faits techniques du logiciel. La main courante appartient à une activation. Le bouton **Main courante** ouvre celle de l’opération courante.

## Créer une activation

1. Ouvrir **Activations** depuis le poste.
2. Saisir le nom.
3. Choisir le type : DPS, activation ou exercice.
4. Ajouter une description si besoin.
5. Valider **Créer et ouvrir la main courante**.

MeshOP attribue une référence, ouvre la main courante, et place l’opération au poste. Le premier fait est **Main courante ouverte**.

Le dispositif déjà présent avant cette fonction reste dans la liste. Il n’est pas supprimé.

## Tenir la main courante

Le bouton **Main courante** ouvre la chronologie de l’opération courante. Dans la fenêtre **Activations**, ouvrir une opération affiche la liste des faits de cette opération seulement.

Pour ajouter un fait :

1. Choisir la catégorie et la priorité.
2. Saisir le titre et la description.
3. Valider **Ajouter à la main courante**.

La priorité est écrite en toutes lettres : Normal, Urgent, Critique. Un fait critique est aussi souligné.

**Export CSV** et **Export PDF** téléchargent la chronologie de l’opération ouverte. Les deux fichiers portent l’en-tête de la structure en vigueur au moment de l’export.

Une correction n’efface pas l’entrée d’origine. **Corriger** demande un motif et une description corrigée, puis ajoute une nouvelle ligne. L’originale reste visible, marquée comme corrigée. La nouvelle ligne indique le numéro qu’elle corrige.

La saisie rappelle : des faits, pas de jugement ni de diagnostic.

Les messages Mesh entrants et sortants, ainsi que les signalements entrants, sortants et désactivés, sont ajoutés automatiquement à la main courante de l’opération ouverte au poste. Un même message ou signalement n’y est pas inscrit deux fois. Au démarrage, les messages déjà enregistrés qui n’y figuraient pas encore sont repris.

## Ouvrir une autre activation

**Ouvrir au poste** change le dispositif courant. Le nom affiché dans la bannière suit cette opération.

Les statuts suivent cet ordre : préparation, active, suspendue, terminée, puis clôturée. Une opération clôturée ou annulée reste consultable. Elle n’accepte plus de nouveau fait, et elle ne peut plus être ouverte au poste.

## Ce qui n’est pas dans cette étape

Les demandes, les missions, les moyens, les stocks et les dossiers d’assistance ne sont pas encore tenus depuis cette fenêtre. Les rôles nommés, la fiche événement complète, le SITACT et la fiche de relève restent à faire.
