# Plan IHM de l'application Bureau

Créé le 2026-12-20. Périmètre : application Bureau uniquement (chantier exclu), responsive à garder à l'esprit.
Les évolutions secondaires découvertes en route restent dans `todo_appli_bureau.md`.

Taille : S = moins d'une heure, M = une demi-journée, L = une journée ou plus.
Statut : à faire / en cours / fait.

## 1. Socle global

| # | Action | Détail | Taille | Statut |
|---|---|---|---|---|
| G1 | Gabarit de page unique | Fixer les zones de `templates/layout/base.html` (en-tête de page, contenu, pied), marges et largeurs maximales. | S | fait (2026-12-20) : `ep-page` + variantes `ep-page-roomy`, `-narrow`, `-wide` ; marges réduites sur écran étroit. Reste : explorateur et favoris de documents (pleine hauteur), à traiter avec l’application Documents. |
| G2 | Responsive du cadre | Au-dessus de 1024 px menu fixe ; en dessous menu rétractable ou tiroir. À faire avant les écrans. | M | fait (2026-12-20), validé visuellement (2026-12-22) : sidebar en tiroir sous 1024 px (fond assombri, Échap, clic sur un lien). Reste : volet Communications épinglé (24 rem) sur petit écran. |
| G3 | Mode sombre | Contrôler que les gabarits de layout respectent les tokens `.dark`. | S | **fait (2026-12-22), à confirmer dans un navigateur** : audit automatique des gabarits Bureau (aucune couleur claire sans variante `dark:`) et des feuilles `static/src/edf/*.css` (règles claires sans règle `.dark`) ; 22 manques corrigés (textes atténués de la messagerie, de la barre supérieure, des listes et de la matrice). Restent volontairement clairs : pastilles de types du Gantt, du calendrier et des risques (couleurs de code, texte foncé sur fond clair). |
| G4 | Composants manquants | Bouton secondaire discret, carte de tableau de bord (`ep-card`), matrice, pastilles d'état, fil d'Ariane. | M | fait (2026-12-20) : bouton `secondary` (discret), `ep-card` (+ en-tête, titre, actions, corps), fil d’Ariane (`page_breadcrumb`) ; pastilles `ep-badge` déjà présentes. Reste : composant matrice, à concevoir avec l’écran Planning. |
| G5 | Tests visuels | Chaque écran migré, en clair, sombre et écran étroit, dans un navigateur. | M | en cours (2026-12-22) : réalisé par l’utilisateur au fil de l’usage, sur des écrans de tailles différentes (checklist ci-dessous). |
| G6 | Tests en échec | Corriger `test_company_dictionary_contains_expected_fields` et `ListDefinitionTests.test_repr` (échecs antérieurs au chantier IHM). | S | fait (2026-12-20) : 322 tests OK. |

## 2. Cadre de l'application

| # | Zone | Action | Taille | Statut |
|---|---|---|---|---|
| M1 | Menu latéral (`sidebar.html`, 684 lignes) | Séparer les données (entrées, droits, icônes) de l'affichage ; composant `edf/nav`. | M | fait (2026-12-20) : entrées définies dans `apps/core/navigation.py`, rendues par `edf/nav/sidebar_nav.html`, style dans `nav.css` ; `sidebar.html` passe de 684 à 251 lignes. |
| M2 | Menu latéral | Variantes réduit (icônes + infobulle), déplié et mobile. | M | fait (2026-12-20) : infobulle EDF au survol et au focus, filets entre sections, libellés accessibles. |
| M3 | Menu latéral | Un seul style pour élément actif, sous-menus et compteurs. | S | fait (2026-12-20) : style unique `ep-nav-item` (actif, survol, focus). Sous-menus et compteurs : pas d’usage actuel, à ajouter quand le besoin apparaît. |
| M4 | Bas du menu latéral (`footer.html`, `version_lines.html`) | Harmoniser avec le menu : style, version, comportement quand le menu est réduit. | S | fait (2026-12-20) : zone utilisateur en composant `edf/nav/user_menu.html` (classes `ep-user-*`), menu correctement dimensionné quand la sidebar est réduite. À trancher : `footer.html` n’est inclus nulle part (code mort) ; les versions affichées dans `version_lines.html` sont écrites en dur (V2.5) et ne correspondent pas à `VERSION.json` (1.1.0). |
| T1 | Barre supérieure (`topbar.html`, 585 lignes) | Sortir le script embarqué vers un fichier JS ; menus utilisateur, notifications et recherche en composants `edf`. | M | fait (2026-12-20) : il n’y avait pas de script embarqué (seulement une balise vers `unread_messages.js`, déplacée dans `base.html`) ; les JS restent dans `static/js/framework`. Menu des notifications passé en classes `ep-topbar-dropdown-*`. |
| T2 | Barre supérieure | Petits écrans : recherche repliée, libellés masqués. | S | fait (2026-12-20) : < 1024 px libellé du projet masqué ; < 768 px projet, aide et libellé IA masqués ; < 480 px recherche masquée. |
| T3 | Barre supérieure | Harmoniser avec `edf/notifications`. | S | fait (2026-12-20) : menu déroulant des notifications aligné sur les composants de la barre (clair/sombre). |

## 3. Applications

Classes Tailwind brutes restantes (décompte du 2026-12-20) entre parenthèses.

| Priorité | Application | État | Actions à venir | Taille | Statut |
|---|---|---|---|---|---|
| 1 | Configuration client (161) | Listes de modèles migrées | Formulaires de dossiers, commandes, accueil, arbre des dossiers de modèle (`edf/tree`). | M | **fait (2026-12-20)** : formulaires, accueil, commandes et arbre des dossiers de modèle (gabarit unique `template_folders.html`, tableau indenté + actions en icônes). |
| 2 | Projets (172) | Liste en cartes | Espace projet (`project_workspace`), portefeuille, formulaires, widgets de tableau de bord. | L | **fait (2026-12-22), validé visuellement (2026-12-22)** : espace projet, tableau de bord et ses widgets, portefeuille, photo, localisation en composants EDF (en-tête de page unique, `ep-card`, `ep-widget`, `ep-facts`, `ep-stat`, `ep-progress`, `ep-photo`). Corrigé : balise `<a` imbriquée dans le lien Planning. Formulaire projet : déjà généré par le framework. |
| 3 | Planning (149) | Non migré | Composant matrice (charge de travail), calendrier, formulaires. | L | **fait (2026-12-22), validé visuellement (2026-12-22)** : en-tête, onglets (`ep-tabs`, composant `edf/components/tabs.html` réécrit, onglets construits par la vue), filtres (`ep-filter-bar`), plan de charge et besoins métiers (composant matrice `ep-matrix`, états surcharge / nominal / disponible), calendrier mensuel (`ep-month`), légendes (`ep-legend`), coques Gantt et ressources. Gantt et ressources : seule l’enveloppe est migrée, leurs styles propres (`ep-planning-*`, `ep-resource-schedule-*`) étaient déjà en CSS. Gabarits non utilisés : `planning_ai_panel.html`, `planning_gantt_header.html` (à supprimer ou brancher). |
| 4 | Documents (204) | Corbeille migrée | Explorateur (arbre, contenu, menus contextuels), formulaires, éditeur, DOE. | L | **fait (2026-12-22), validé visuellement (2026-12-22)** : explorateur (coque, fil d’Ariane, barre, liste/icônes, pastilles, menus contextuels), arbre `edf/tree` (classes `ep-tree-*`, partagé), favoris, album photos, corbeille, génération et proposition de classement DOE, éditeur Office et CADViewer (`ep-viewer`). Nouveau fichier `static/src/edf/documents.css`. `explorer.js`, `favorites.js` et `photo_album.js` ne manipulent plus de classes Tailwind (`ep-selected`, `ep-active`, `ep-doc-items-icons`) : **à contrôler en priorité** (sélection, mode icônes/liste, menus, vignettes). Supprimés : `document_form.html`, `explorer/tree.html`, `explorer/folder_tree_node.html` (inutilisés). |
| 5 | Reporting (51) | Liste de relecture migrée | Détail du rapport d'activité (601 lignes), saisie du rapport. | M | **fait (2026-12-22), validé visuellement (2026-12-22)** : relecture et saisie hebdomadaire en `ep-matrix` (colonnes de week-end, lignes heures normales / supplémentaires, pied de totaux), en-têtes standard, champs d’heures `ep-hours-input` (formulaire `forms.py`), messages `ep-alert-success` / `-warning`. Le script de totaux n’a pas changé (attributs `data-*`). Supprimé : `activity_report_script.html` (inutilisé). |
| 6 | Réserves OPR (106) | Listes conformes | Tableaux de bord, formulaires. | M | **fait (2026-12-22), validé visuellement (2026-12-22)** : réserves par projet, widget du tableau de bord, photos de réserve, annotation de photo (zone de dessin `ep-annotation-canvas`), suivi des réserves. Listes, filtres et formulaires OPR : déjà conformes. |
| 7 | Utilisateurs (43) | Listes conformes | Formulaires et profil. | S | **fait (2026-12-22), validé visuellement (2026-12-22)** : connexion, mot de passe oublié, réinitialisation et mot de passe provisoire (tous sur `auth_base`, boutons et erreurs EDF, bascule œil ajoutée au mot de passe provisoire). Listes, profil et formulaires : générés par le framework, conformes. |
| 8 | Risques, tâches, todos, travaux, réunions | Générés par le framework | Contrôle visuel. | S | **fait (2026-12-22), validé visuellement** : bandeau d’invitations des réunions en `ep-banner`, champs à choix multiples en `ep-checklist`, boutons des dialogues EDF (`edf/dialog/actions.html`) en `ep-button`. |
| 9 | Sociétés, licences, intégrations, notifications, noyau | Listes conformes | Contrôle visuel, formulaires. | S | **fait (2026-12-22), validé visuellement** : notifications en `ep-feed`, choix de l’application et redirection automatique du noyau en boutons EDF. Formulaires licences et intégrations : restent au « socle restant » (todo). |
| 10 | Finance | Module remis en question | En attente de décision. | – | en attente |
| – | Messagerie | Écran partagé avec le chantier | **fait (2026-12-22), validé visuellement (2026-12-22)** : boîte de réception (`ep-inbox`), réponse, corbeille et confirmations, sélecteur de photos. Les attributs `data-*` utilisés par les scripts sont conservés (le chantier partage ces gabarits). | – | fait |
| – | Chantier | Application mobile | **fait (2026-12-22), à valider visuellement** : couleurs, bordures et typographies passées en classes `ep-m-*` (`static/src/edf/chantier.css`) et `ep-*` ; seules les classes de mise en page restent dans les gabarits ; scripts `static/js/chantier` et branche chantier de `unread_messages.js` alignés. | – | fait |

## 4. Ordre proposé

1. Cadre responsive : G2, M1 à M4, T1 à T3.
2. Applications 1 à 5, avec validation visuelle après chacune.
3. Petites applications, puis contrôle global G5.
4. Ensuite, passage fonctionnel par fonction (conformité et complétude).

## 5. Checklist de contrôle visuel (G5)

À faire pour chaque écran migré, aux trois largeurs 1280, 800 et 400 px, en clair puis en sombre :

1. Menu latéral : déplié, réduit (infobulles), tiroir sous 1024 px.
2. Barre supérieure : éléments masqués aux seuils 1024 / 768 / 480 px ; menus thème et notifications.
3. Page : marges, largeur du contenu, en-tête et boutons qui passent à la ligne.
4. Liste : défilement horizontal, infobulle des icônes d'action, tri, pagination, colonnes affichées.
5. Formulaire : champs, messages d'erreur (`ep-alert`), boutons Enregistrer / Annuler.
6. Mode sombre : aucun texte illisible, aucune zone restée blanche.

Écrans à voir en priorité : sociétés, documents DOE (liste et formulaire), dossiers de modèle, relecture des rapports d'activité, album photo, corbeille des documents.
