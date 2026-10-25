
### #############################
###     Application terrain
###         Généralités
### #############################

### Généralités
Le bon choix est une application web responsive unique, avec un mode « terrain » plutôt qu’une application mobile distincte.
Même URL, mêmes comptes, mêmes droits et mêmes services métier ; seule l’interface s’adapte au téléphone et au rôle. Cela évite de dupliquer les règles de gestion et garantit que les données sont immédiatement partagées avec le bureau.
Le mode terrain pourrait proposer un menu très réduit :
- Mes tâches : à faire, en cours, terminées ;
- Mes projets : accès au projet courant et à ses informations essentielles ;
- Documents et plans : consultation rapide ;
- Photos : prise de photo, classement dans un album, annotation ultérieurement ;
- Réunions / consignes : convocations, comptes rendus, actions ;
- Signalements : risque, réserve ou remarque avec photo ;
- Notifications.

L’écran d’accueil ne doit pas être une reproduction du tableau de bord bureau : il doit répondre à « que dois-je faire maintenant ? » et « que puis-je consulter ou signaler sur ce chantier ? ».
Techniquement, il faudra privilégier :
- gros boutons et zones tactiles ;
- peu de colonnes, plutôt des cartes ;
- actions en un ou deux gestes ;
- appareil photo et partage de fichiers du navigateur ;
- chargements légers ;
- droits déjà existants, appliqués sans exception.
Une PWA installable pourra être ajoutée plus tard, sans changer l’application : raccourci sur l’écran d’accueil, cache des écrans essentiels et, éventuellement, synchronisation différée pour les zones sans réseau.

Priorités ergonomiques :
- une action principale par écran ;
- vocabulaire chantier, sans termes techniques ;
- boutons visibles, libellés explicites et icônes en complément ;
- accès direct aux tâches, photos, documents et signalements ;
- pas de tableaux larges ni de formulaires longs ;
- conservation automatique des brouillons quand elle sera nécessaire.
L’objectif : un utilisateur doit pouvoir consulter une consigne, prendre une photo ou signaler un problème sans formation.

Easy Projet
├── domaines communs : projets, tâches, documents, risques, ToDo…
├── services communs : droits, règles métier, notifications…
├── interface Bureau : apps existantes
└── interface Terrain : nouvelle app Django « terrain »

Messagerie interne
Règle proposée :
- un message interne est obligatoirement rattaché à un projet ;
- l’expéditeur doit être un participant actif de ce projet ;
- les destinataires proposés et acceptés sont uniquement les participants actifs du même projet ;
- depuis Chantier, le message lié à une tâche est adressé au chef de projet titulaire actif ;
- aucune sélection d’utilisateur extérieur au projet ne sera possible, même s’il appartient à la même société.
Nous conservons donc deux usages :
Interface	Règle d’envoi
Bureau	Messagerie actuelle, avec ses destinataires et ses conversations multi-projets.
Chantier	Message lié à une tâche et à un seul projet ; destinataire imposé : chef de projet titulaire actif.