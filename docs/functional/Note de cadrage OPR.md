

Note de cadrage OPR
Easy Projet - Opérations préalables à la réception
Version de travail - 22 novembre 2026

1 Objet du document
Cette note formalise le besoin fonctionnel de gestion des opérations préalables à la réception dans Easy Projet. Elle constitue une base de conception avant le développement de la fonctionnalité.
Une OPR organise la revue de fin de chantier, le recensement des anomalies, leur traitement et leur validation avant la réception officielle. Les données restent gérées dans l'application ; le document OPR est généré à partir de ces données.

2 Principes retenus
•	Une OPR est rattachée à un projet et peut contenir plusieurs réserves.
•	Un même projet peut comporter plusieurs OPR successives.
•	Une réserve validée est définitive. Toute nouvelle anomalie donne lieu à une nouvelle réserve.
•	Les réserves, les photos et les annotations sont les données de référence. Le document OPR est un résultat généré.
•	Les droits existants du projet s'appliquent sans exception aux données OPR.

3 Périmètre fonctionnel
3.1 OPR
L'OPR représente une campagne de revue. Elle porte le contexte commun à toutes les réserves recensées.
Information	Règle fonctionnelle
Projet	Projet concerné par la revue.
Date et lieu	Informations de préambule de l'OPR.
Participants	Participants internes du projet ; un fournisseur ou autre intervenant externe reste à confirmer.
Responsable	Responsable désigné pour piloter l'OPR.
Plan de référence	Plan, étage ou zone de référence. Il est renseigné une fois pour l'OPR et proposé par défaut pour chaque réserve.
Réserves	Liste des remarques relevées lors de la revue.

3.2 Réserve
La réserve est l'unité de suivi. Elle décrit une anomalie, son emplacement, les acteurs chargés du traitement et les éléments de preuve associés.
Information	Règle fonctionnelle
Titre	Texte libre, permettant d'identifier rapidement la réserve.
Rédacteur	Opérateur connecté ayant créé la réserve.
Date et heure	Date et heure de création, enregistrées automatiquement.
Statut	A traiter, en cours de traitement, à valider, validée, abandonnée ou reportée.
Responsable	Un responsable principal unique est désigné pour chaque réserve.
Sociétés en charge	Une ou plusieurs sociétés peuvent être associées à une même réserve.
Projet	Projet de l'OPR, non modifiable dans le cadre de cette OPR.
Description	Texte libre détaillant la remarque et le traitement attendu.
Commentaire	Texte libre permettant de documenter la réserve, notamment son suivi.
Localisation	Deux niveaux de localisation libre, par exemple bâtiment puis local.
Echéance	Date prévisionnelle de résolution, facultative à la création.
Plan	Référence héritée de l'OPR, modifiable si la réserve relève d'un autre plan.
Photos	Liste de photos associées à la réserve, avec conservation de l'original.

3.3 Statuts et cycle de vie
Statut	Signification
A traiter	Réserve créée, sans traitement engagé.
En cours de traitement	Les actions correctives sont engagées.
A valider	Le traitement est annoncé terminé et attend une vérification.
Validée	La conformité est confirmée. La réserve ne peut plus être rouverte.
Abandonnée	La réserve est arrêtée sans traitement.
Reportée	Le traitement est reporté à une opération ou échéance ultérieure.

Une nouvelle anomalie constatée après validation est saisie comme une nouvelle réserve. Elle peut éventuellement faire référence à la réserve antérieure dans son commentaire, sans modifier son historique.

4 Plans et localisation des réserves
Chaque OPR comprend un plan de référence. Les réserves peuvent être repérées graphiquement sur ce plan par leur identifiant, au niveau d'une zone, d'un étage ou d'un local. Les deux champs de localisation libre restent nécessaires pour préciser l'emplacement sans dépendre du plan.
Le document OPR généré doit présenter le ou les plans concernés avec les identifiants des réserves visibles. Le détail du mode de positionnement interactif devra être précisé avant développement : simple point repéré, zone dessinée ou repérage par local.

5 Photos et annotations
Une réserve peut comporter plusieurs photos. Les photos originales sont conservées dans la documentation du projet. Une annotation ne modifie jamais l'original : elle produit une version annotée ou une couche d'annotations associée.
•	Annotations attendues : texte, traits, flèches, formes et repères.
•	Les photos annotées doivent pouvoir figurer dans le document OPR.
•	Le même mécanisme devra pouvoir être réutilisé ultérieurement pour les mémos, les signalements et les photos de chantier.

6 Consultation et recherche
La liste des réserves doit proposer au minimum les critères de tri et de filtre suivants :
•	Projet.
•	Rédacteur ou émetteur.
•	Société réalisatrice ou société en charge du traitement.
•	Responsable principal.
•	Statut.
•	Date prévisionnelle de résolution (échéance).

7 Document OPR
Dans un premier temps, l'OPR doit être générée sous la forme d'un document modifiable dans OnlyOffice. Il comprendra notamment :
•	Le préambule : projet, date, lieu, participants et références de plans.
•	Les plans avec les identifiants des réserves par zone ou local.
•	Les réserves mises en forme, avec leur statut, leur responsable, leurs sociétés en charge, leur échéance et leurs photos.
La génération crée un instantané du contenu. Une régénération ultérieure produit une nouvelle version du document ; elle ne doit pas écraser les modifications manuelles déjà réalisées dans OnlyOffice.

8 Objets métier pressentis
Objet	Responsabilité
OPR	Contexte de la revue : projet, date, lieu, participants, plans et réserves.
Réserve OPR	Anomalie individuelle, état, description, localisation, responsable et échéance.
Affectation de traitement	Association d'une ou plusieurs sociétés à une réserve.
Photo de réserve	Lien vers une photo documentaire originale et vers son annotation éventuelle.
Repère de plan	Position de l'identifiant d'une réserve sur un plan.
Document OPR	Document OnlyOffice généré depuis une OPR et conservé dans la GED du projet.

9 Points restant à confirmer
•	Présence de fournisseurs ou autres participants externes dans les participants de l'OPR.
•	Mode de création d'une société externe et de son interlocuteur lorsqu'ils ne figurent pas parmi les intervenants du projet.
•	Niveau de précision du repérage sur plan : point, zone ou local identifié.
•	Droits exacts de création, modification, changement de statut et validation d'une réserve selon les rôles projet.
•	Règles de transition entre les statuts, notamment l'acteur autorisé à passer une réserve à validée.
•	Structure et modèle de présentation du document OnlyOffice généré.
•	Production ultérieure éventuelle d'un export PDF figé.

10 Proposition de réalisation par étapes
Etape	Contenu
1	Modèles métier, statuts, droits et listes de réserves.
2	Création et mise à jour des OPR et réserves, avec filtres et tris.
3	Gestion des sociétés, responsables, participants et intervenants externes.
4	Photos de réserve et annotations réutilisables.
5	Plans, repères graphiques et restitution des identifiants.
6	Génération du document OPR dans OnlyOffice.

