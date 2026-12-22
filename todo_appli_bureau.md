### #############################
###     Application bureau
###        Environnement
### #############################

### Transaction Accueil
*A définir*

### Transaction Sociétés

### Transaction Contacts
Transaction : Tester un utilisateur avec plusieurs environnements client

### Transaction Licences

### Transaction client
Arborescences / modèles DOE : les listes des modèles passent par EPList (fait) ; il reste à décider l'affichage de l'ARBRE des dossiers
  (client_configuration/*_folder_list.html, 375 et 505 lignes, ~720 classes Tailwind brutes dans l'app) : composant « arbre » EDF existe (templates/edf/tree)
Écrans commandes / formulaires de dossier : migrer vers edf/form + edf/page

### Transaction Localisation des projets

### Transaction Risques

### Transaction Intégrations externes
Liste : Distinguer une intégration externe globale (proposée par Axcio-Data) d'une intégration privée
Transaction : Ajouter un flag : Globale ou Privée

### Transaction Dashboard
A faire :
- dashboard Société ;
- dashboard multi-projets / CP ;
- choix des agrégats et navigation entre niveaux.

### #############################
###     Application bureau
###         Mes projets
### #############################

### Transaction Projets

### Transaction Favoris

### Transaction Lots de travaux

### Transaction Tâches

### Transaction Planning
Plan de charge / charge par métier (planning_workload, planning_job_workload) : matrices avec ~600 classes Tailwind brutes ;
  à intégrer dans EDF (composant « matrice » à créer), pas dans le tableau de liste
Global : Ajouter des commandes : Tout déplier, tout replier, déplier/replier lot
Gantt : RAS
Plan de charge : Aligner les colonnes Semaines 
Ressources : Pour chaque ressource indiquer son activité pour la semaine
Calendrier : Prévoir qu'une tâche peut durer seulement 1 jour
             Si une tâche sur plusieurs jours, afficher cette tâche pour chaque jour

### Transaction Réunions

### Transaction Mon rapport d'activité (RA)
Traiter le cas où l'utilisateur ne peut pas créer son propre RA. A saisir par le CP.
Offrir la possibilité de visualiser les RA déjà émis pour utilisateur (par exemple depuis le popup menu à gauche en bas d'écran)

### Transaction Validation des RA
Liste : FAIT (2026-12-20) - liste EDF standard (EPListViewMixin), tri, filtre État, pagination
Liste : le filtre Projet n'est piloté que par l'URL (?project=) ; ajouter un sélecteur de projet
Détail (activity_report_review_detail.html, 601 lignes) : encore en Tailwind brut, à migrer vers EDF
Transaction : Quand un RA est à traiter par le CP, il faudrait le notifier avec le compteur des notifications.


### #############################
###     Application bureau
###    Gestion documentaire
### #############################

### Documents
Implémenter Partager et Permissions
Il faudra ajouter l'administrateur système comme ayant droit de supprimer des fichiers (contenu illicite)

### Affichage des répertoires
Explorateur de documents (documents/explorer/content.html) : affichage spécifique, hors tableau de liste ; à reprendre avec les composants EDF (~890 classes Tailwind brutes dans apps/documents)
Corbeille des messages (communications/trash.html) : écran PARTAGÉ bureau / chantier (base_template + fragment) ; à traiter avec l'application chantier

### Import photos
??? Pour la suite, je garderais en tête deux évolutions seulement : preview_fit différencié entre photo utilisateur (cover) et logo société (contain), puis plus tard une vraie sélection de société active si le modèle multi-société évolue. Pour l’instant, ce n’est pas bloquant. ???

### DOE
Je la formaliserais ainsi :
1. Générer le DOE : sélection des documents marqués « Intégrer au DOE ».
2. L’application transmet à l’IA les métadonnées utiles : nom, type, lot, description, version, statut, auteur, éventuellement contenu textuel exploitable. La seule liste de noms de fichiers sera souvent insuffisante.
3. L’IA reçoit également le modèle d’arborescence DOE vierge.
4. L’IA retourne une proposition structurée :
   document → dossier cible, avec éventuels documents non classés et raisons.
5. Easy Projet génère un DOE brouillon : arborescence, copies des fichiers et index.
6. Le CP ou son adjoint ajuste le classement, ajoute ou exclut des documents, puis valide.
7. La validation fige une version du DOE et produit le ZIP ainsi que l’index PDF.

DOE à jour — recommandé
Le document source mis en corbeille n’est plus repris au prochain rafraîchissement. Sa copie DOE actuelle reste visible jusqu’à ce rafraîchissement.


### Signature électronique
Oui : par un webhook Documenso.
À chaque signature ou fin de signature, Documenso appelle une URL d’Easy Projet. L’application pourra alors :
- mettre à jour le statut des signataires et de la demande ;
- enregistrer la date de fin ;
- récupérer le PDF signé final ;
- créer une notification Easy Projet pour les utilisateurs concernés.
Ce n’est pas encore câblé dans le code : l’adaptateur sait déjà vérifier le secret webhook, mais il faut ajouter la vue de réception et le traitement des événements.
Comme Easy Projet est actuellement sur localhost, Documenso Cloud ne peut pas l’appeler directement. Pour les essais, il faudra exposer temporairement le serveur Django via un tunnel HTTPS Cloudflare ; en production, l’URL publique du serveur sera utilisée. Documenso prévoit explicitement les webhooks pour suivre ces événements. docs.documenso.com

A terme, l’utilisateur choisira n’importe quel document compatible, sans se soucier du PDF.


### #############################
###     Application bureau
###     Fonctions communes
### #############################
Listes : Impossible de sortir de la liste des colonnes si on ne fait pas appliquer
Si on sélectionne un article en page 2, après rafraichissement, on revient en page 1
Rester sur la page en cours

### Ergonomie
Fonction disponible → affichage normal et action active.
Fonction prévue mais non implémentée → grisée + italique + désactivée + infobulle « Fonction à venir ».

### Login
Donner la possibilité de visualiser le mot de passe lors de la saisie

### Formulaires
Revoir la hauteur des sections
Revoir le nombre de champs de saisie par ligne

### CSS
Bibliothèque UI = EDF (templates/edf + static/src/edf), pas de bibliothèque externe (décision 2026-12-20).
Reste à migrer vers EDF (classes Tailwind brutes, par app) : documents ~890, client_configuration ~720, planning ~610, projects ~500, reporting ~450 (hors chantier : application terrain traitée à part).
Simplification Tailwind (2026-12-20) : 236 suites d'utilitaires remplacées par ep-text-muted, ep-title*, ep-panel, ep-divider, ep-menu-item, ep-alert, ep-button (static/src/edf/common.css).
  Reste ~325 chaînes de classes distinctes, surtout uniques : à traiter écran par écran (champs de formulaire bruts, tableaux de bord, matrices).
Responsive : à vérifier sur chaque écran migré (listes EDF : défilement horizontal du tableau ; infobulle d'action ouverte vers la gauche).
Boutons : ajouter un style secondaire discret (contour fin) à buttons.css ; aujourd'hui seuls execute / cancel / danger existent.
Cartes : composant ep-card (non retenu pour les listes) à reconsidérer pour les tableaux de bord de l'application bureau.
Listes : FAIT (2026-12-22) - 14 vues migrées vers EPListViewMixin (réunions, OPR, réserves, projets, risques, tâches, lots, sociétés, intégrations, licences, utilisateurs, corbeille documents) ; point d'extension prepare_page_rows ; le mixin utilise désormais DjangoListViewModelBuilder (dates en heure locale). Restent hors mixin : rattachements client d'un utilisateur (liste simple), todos.
Listes : FAIT en grande partie (2026-12-22) - {% ep_row_action %} (paramètre next ajouté) dans 11 gabarits d'actions ; restent user_actions, document_trash_actions et todo_actions (plusieurs actions/formulaires/conditions).
Listes : vérifier le POST « Colonnes affichées » sur les listes de configuration client (non testé).

### Boites de dialogue


### #############################
###     Application bureau
###     Travaux d'ensemble
### #############################

### Tests : commandes de lancement (fait le 2026-12-21, corrigé le 2026-12-22)
`python manage.py test` (commande Django native, non renommable) ne lance sans argument que framework et common. Commandes du projet (apps/core/management/commands) : `python manage.py tests_global` (tout : 1228 tests), `python manage.py test_framework` (408), `python manage.py test_commun` (19). Elles acceptent les options de `test` (--failfast, --keepdb…) et des libellés en argument qui remplacent la sélection par défaut.
Défaut corrigé le 2026-12-22 : la découverte ignorait les dossiers sans `__init__.py` (apps/users, apps/integrations, apps/risks et plusieurs dossiers de framework : 272 tests jamais lancés). Règle : tout dossier contenant des tests, et tout dossier parent, doit avoir un `__init__.py` ; `apps/__init__.py` est nécessaire pour que les modules gardent leur nom `apps.<application>` (sinon « Model class users.models… doesn't declare an explicit app_label »). Le dossier framework/_archive reste volontairement hors découverte.

### Intégrations : paramètres et secrets saisis dans l'IHM (fait le 2026-12-21)
Chaque fournisseur déclare ses paramètres dans apps/integrations/parameters.py ; le formulaire affiche la section du fournisseur choisi ; les réglages non sensibles vont dans `configuration`, les secrets chiffrés (Fernet) dans `encrypted_secrets`, jamais réaffichés. Bouton « Tester la connexion » (ONLYOFFICE : /healthcheck ; CADViewer : joignabilité des deux services). Adaptateurs OnlyOffice, CADViewer et Documenso lisent ces paramètres.
À prévoir :
- poser EASY_PROJET_INTEGRATION_SECRETS_KEY sur chaque serveur (obligatoire hors développement) et la sauvegarder : sans elle les secrets sont illisibles et doivent être ressaisis ;
- une intégration de client ne retombe jamais sur les réglages serveur (settings.py) ; une globale oui, le temps de la reprise : retirer ce secours quand les globales sont saisies dans l'IHM ;
- OpenAI (IA, intégration client) n'utilise pas encore ces paramètres (settings.py) ;
- test de connexion absent pour Documenso (aucun point de test vérifié) ;
- adresses d'une intégration client refusées si elles pointent vers un réseau interne (contrôle à la saisie et au test ; pas de protection contre un changement de DNS ultérieur) ;
- le callback ONLYOFFICE reste non authentifié (voir audit des droits).

### Tests existants en échec (avant 2026-12-20)
Corrigés le 2026-12-20 (champ siret_display du dictionnaire société, identifier dans le repr de ListDefinition) : les 322 tests passent.

### Gestion des versions (à traiter quand l'application sera terminée)
Constat (2026-12-20) : le menu utilisateur affiche « Application V2.5 du 14/03/2026 » et « BD V1.8 du 05/04/2026 », écrits en dur dans templates/layout/version_lines.html (partagé avec l'application chantier). VERSION.json indique application 1.1.0 ; aucun code ne le lit.
Décision : 
- version applicative : utiliser VERSION.json comme source unique, modifiée à la main à chaque livraison ; date, branche et commit lus automatiquement depuis git ; affichage par un context processor à la place du texte en dur ;
- base de données : pas de suivi de version (le schéma n'est pas maîtrisé par l'équipe) ; retirer la ligne « BD » de l'affichage au moment de ce chantier.
Rien à faire avant la fin du développement.

### Fin recherche sécurité niveau 1
Sujet restant	Nature	Priorité / moment
OnlyOffice callback : endpoint volontairement sans validation JWT ; UUID de version + URL fournie au callback	Sécurité	À traiter en durcissement sécurité
Téléchargement OnlyOffice depuis une URL fournie par le callback : risque potentiel de SSRF si origine/schéma non contrôlés	Sécurité	Important, avant production
Locks d'édition : nettoyage des verrous expirés au démarrage	Maintenance	Plus tard
Locks d'édition : outil admin pour débloquer un verrou coincé	Exploitation	Plus tard
Documents : contrôle des fichiers orphelins / cohérence stockage-base	Maintenance	Plus tard
Documents : contrôles complémentaires de cohérence des versions	Maintenance	Plus tard
OnlyOffice JWT : remplacer le secret actuel par un secret ≥ 32 octets	Configuration sécurité	Avant production
Licences / intégrations : masquer dans l'IHM les actions création/modification pour les rôles en lecture seule	Ergonomie / Niveau 2	Avec les droits/IHM
Mot de passe : œil afficher/masquer	Ergonomie	TODO évolution
Email catch-all Axcio Data : délais irréguliers	Infrastructure externe	À surveiller, pas bloquant
ProjectCompany et visibilité des salariés des sociétés participantes	Autorisations métier	Niveau 2
CLIENT_ADMIN pouvant potentiellement attribuer SYSTEM_ADMIN	Sécurité des autorisations	À traiter au début du Niveau 2

### Homogénéiser les arborescences de déveoppement
dans apps certains ont des fichiers test dans la racine, d'autres les tests sont dans un répertoire dédieé.
A harmoniser

--------------------------------------------------------------------------
### Feuille de route
1 - Achever le cœur fonctionnel Easy Projet. 
Nous terminons les attributions métier des utilisateurs, les rôles, périmètres et autorisations Level 2, puis les éventuels points fonctionnels indispensables pour disposer d'une V1 réellement exploitable. Ensuite, tu constitues un jeu de données/test représentatif du fonctionnement réel d'une entreprise, nous faisons une campagne de tests fonctionnels et de non-régression, puis une passe d'ergonomie sur l'ensemble. Le résultat attendu est une première version opérationnelle et cohérente, indépendamment des enrichissements futurs.

2 - Consolider la documentation. 
Nous faisons l'inventaire de ce qui existe et de ce qui est devenu obsolète. À partir de cette matière et du logiciel réellement construit, nous reconstituons une chaîne documentaire cohérente : CdCF → conception générale → conception détaillée → framework → manuel utilisateur. Pour la conception générale, des figures PowerPoint sont effectivement adaptées : architecture fonctionnelle, silos ClientEnvironment, acteurs et périmètres, architecture applicative, flux documentaires, intégrations, etc. C'est également dans ce bloc que nous consoliderons toutes les règles métier décidées au fil du développement. Il faudra distinguer ce qui relève de la spécification de ce qui relève du manuel utilisateur.

3 - Reprendre les intégrations externes et l'IA. 
Une fois le noyau stabilisé et documenté, nous réévaluons les intégrations déjà expérimentées ou envisagées — GED, ONLYOFFICE, CADViewer, signature électronique, messagerie/Teams, workflows, etc. — avec une architecture d'orchestration homogène. Puis nous abordons l'IA sur une base métier stable : aide au découpage des tâches, ressources, rappels, comptes rendus, DOE, recherche documentaire, etc.

Un point me paraît particulièrement important dans ton séquencement : ne pas chercher maintenant à produire le manuel utilisateur définitif. Nous devons bien enregistrer les règles métier au fur et à mesure, mais la rédaction structurée du manuel gagnera à intervenir après la stabilisation fonctionnelle et la passe ergonomique. Sinon nous documenterions des écrans et des parcours qui vont encore évoluer.

### Messagerie interne , Notifications , ToDo
Élément              Rôle
Messagerie interne	Échanges humains, par projet, avec contenu, réponses et pièces jointes.
Notifications	      Alerte système personnelle, courte, avec un lien vers l’objet concerné.
Mes ToDO	            Travail que l’utilisateur doit effectuer ou suivre.
Les notifications devraient couvrir uniquement les événements qui demandent une attention :
- invitation, modification ou annulation de réunion ;
- tâche affectée ou retirée ;
- nouveau rapport d’activité à saisir ;
- rapport d’activité à valider ou à reprendre ;
- document à relire ou à valider ;
- risque, réserve ou action assignée ;
- nouveau message interne : la notification ouvre alors le message, mais ne le remplace pas ;
- échéance proche ou dépassée.


### Ecrans à reprendre pour normalisation framework
Le premier relevé donne 23 templates contenant une balise <form>, mais ce ne sont pas 23 écrans à reprendre.
Catégorie	                        Éléments	                                       Conclusion
Composants techniques ou fragments	Sidebar, actions utilisateurs, panneau messages, 
                                    filtre planning, dialogues dossiers, template 
                                    edf/form/view.html	                                À exclure du décompte des écrans
Déjà normalisés ou hybrides	      Formulaire réunion, import documentaire	           Pas une priorité ; à examiner au 
                                                                                        cas par cas
Écrans spécifiques métier	        Connexion, changement de mot de passe, messagerie, 
                                    Todo, reporting, photo projet, configuration client	Rendu spécifique souvent justifié
Écran clairement hors framework	    apps/documents/templates/documents/                 Candidat immédiat à la migration
                                    document_form.html	                                


Le résultat le plus significatif est le troisième :
apps/documents/templates/documents/document_form.html
apps/documents/templates/documents/document_import.html

- document_form.html est bien un formulaire à reprendre plus tard.
- document_import.html utilise déjà render_ep_field, mais possède aussi un rendu direct ponctuel. Il est donc hybride, pas forcément à réécrire entièrement.
À ce stade, je ne vois pas une dette massive : il y a surtout un écran documentaire manifestement non aligné, puis plusieurs écrans métier spécialisés dont la normalisation devra être décidée selon leur intérêt.
Je propose, quand le fonctionnel documentaire sera stabilisé, de faire un inventaire priorisé de ces écrans :
1. Création de document ;
2. Import documentaire ;
3. Formulaires de configuration client ;
4. Formulaires de reporting ;
5. Dialogues et formulaires spécialisés, seulement si leur ergonomie reste insuffisante.


### IA
Pour le planning et le plan de charge, l’IA pourrait analyser :
- tâches, dépendances, jalons et dates ;
- charges prévues par métier et par personne ;
- disponibilités, surcharges et compétences ;
- retards ou incohérences de planification.
Elle retournerait par exemple :
- les surcharges détectées ;
- des scénarios de décalage ou de réaffectation ;
- les métiers manquants sur une période ;
- l’incidence de chaque proposition sur les dates et charges ;
- les hypothèses utilisées.
Point important : le calcul fiable des contraintes restera dans l’application — et éventuellement un solveur d’optimisation plus tard. L’IA sert surtout à interpréter la situation, comparer des scénarios et formuler des recommandations compréhensibles.
Pour la documentation, elle pourrait :
- résumer un document ou un dossier ;
- classer automatiquement les documents ;
- extraire les éléments importants d’un CCTP, d’un compte rendu ou d’un devis ;
- répondre à une question en citant précisément les documents source ;
- détecter les pièces manquantes dans un DOE.
Architecture cible simple :
- un module apps/ai ;
- une demande IA historisée : données transmises, utilisateur, date, objectif ;
- une réponse structurée et validée avant affichage ;
- des recommandations avec statut : proposée, acceptée, refusée, appliquée ;
- aucune donnée métier modifiée sans action explicite de l’utilisateur ;
- journalisation des décisions et des sources documentaires utilisées.
Je conseille de commencer par le planning en mode analyse seule : détection des surcharges, incohérences et risques de délai, sans optimisation automatique. C’est le cas le plus concret pour valider l’utilité et l’ergonomie avant d’étendre à la GED.


L’IA n’a aucun accès direct à votre serveur, à votre base de données ou à vos documents.
Le fonctionnement actuel est le suivant :
1. Easy Projet lit les données autorisées côté serveur.
2. Il prépare un extrait : tâches, dates, charges, ressources, besoins métiers, question et historique.
3. Cet extrait est envoyé à l’API OpenAI avec la clé stockée sur votre serveur.
4. OpenAI renvoie une réponse textuelle.
5. Easy Projet l’affiche, sans écriture automatique dans vos données.
Pour l’assistant de la topbar, seules la question et les quelques messages précédents sont transmis. Pour le Planning, les données calculées du projet sélectionné sont également transmises.
L’API ne reçoit donc que les informations que nous choisissons explicitement de lui envoyer ; elle ne peut ni parcourir la base, ni consulter les fichiers GED, ni agir dans l’application.

Je recommande cet ordre :
1. Conversion ciblée des écrans non conformes au standard
   Stabilise les composants, l’ergonomie et évite de dupliquer des écarts.
2. Transaction client / documentation
   Nous venons de travailler sur ce module ; recherche, fichiers bloqués et arborescences de types le rendront réellement exploitable.
3. OPR : photos, plans et modifications
   Le socle documentaire sera alors prêt pour ces pièces terrain.
4. Application terrain
   Elle pourra s’appuyer directement sur les flux OPR stabilisés.
5. Dashboards
   À traiter après consolidation des données opérationnelles, pour produire des indicateurs utiles et fiables.
Je commencerais par la conversion ciblée, puis la documentation.

-------------------------
Je retiens donc les règles suivantes :
- aucune arborescence « par défaut » ;
- le choix d’une arborescence est obligatoire lors de la création d’un projet ;
- seuls les modèles actifs, ayant au moins un dossier actif, sont proposés ;
- le modèle doit appartenir à l’environnement client correspondant à la société du projet ;
- le modèle est copié une seule fois ; une modification ultérieure du projet ne le réapplique jamais ;
- l’option is_default, son bouton et les routes associées seront supprimés de la configuration client.
Le futur choix DOE suivra le même principe.


Cas	Génération initiale	IA, ultérieurement
Modèle DOE choisi	Création de la structure du modèle, puis dépôt de tous les documents taggés dans un répertoire d’entrée du DOE, par exemple À classer.	Proposition de déplacement des documents vers les répertoires du modèle. Validation opérateur avant application.
Aucun modèle disponible	Génération du DOE en reproduisant l’arborescence et les noms des documents taggés.	Analyse de la structure produite et proposition de corrections de classement. Validation opérateur avant application.


Le dépôt temporaire À classer évite tout classement arbitraire avant décision de l’IA ou de l’opérateur. Les documents générés restent des copies DOE : les originaux ne sont jamais déplacés ni modifiés.

La première étape consiste donc à créer les modèles DOE dans la configuration client et à adapter la demande de génération pour proposer le choix lorsqu’au moins un modèle actif existe. L’assistance IA viendra ensuite comme une proposition réversible, jamais comme un déplacement automatique.
Oui. La règle devient :
- modèles DOE disponibles : l’opérateur peut en choisir un ou sélectionner « Sans modèle » ;
- modèle choisi : création de sa structure, avec les documents taggés déposés dans À classer ;
- aucun modèle choisi, volontairement ou faute de modèle disponible : génération classique par reproduction de l’arborescence source des documents taggés.
L’IA pourra ensuite proposer un classement ou des corrections dans les deux cas.

Nous retiendrons donc :
- copies DOE supprimables après confirmation ;
- documents sources intouchables ;
- régénération possible à tout moment ;
- exclusion durable traitée par une commande spécifique sur la sélection DOE.
