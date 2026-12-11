# Workshop interne de l'équipe IA

Transcription brute, collée par Bruno le 19/10/2026 (fin de matinée, après l'atelier Invoice Analyzer). Locuteurs non nommés par l'outil.

```
00:00:00 Speaker 1
Compte rendu plus simple. Oui, tu as testé l'outil que je t'ai montré, Baptiste ? Moi, j'ai testé, ça marchait pas. Mais j'ai fait ça sur une session d'une heure, donc je sais pas si c'est... Ah, si, moi je l'ai fait, ça marche. Une analyse, il donne pas un transcript, c'est ça le problème. Oui, il fait une analyse. Bon, j'ai enregistré comme ça, on aura le trans. C'est bon, tu en OK ? C'est ça. Mais alors, du coup, moi je voudrais faire... Oui, je voudrais pour moi, il y a plusieurs sujets qu'il va falloir qu'on traite.

00:00:29 Speaker 1
Déjà, le petit un, c'est aujourd'hui,

00:00:31 Speaker 1
Appelons ça de l'intégration, c'est peut-être de l'intégration techniquement, mais fonctionnellement, on a un sujet qui est en.

00:00:38 Speaker 1
Aujourd'hui, comme dans toute équipe qui traite du dev ou ce genre de choses, la prod est la priorité. Le premier sujet qu'on va devoir traiter, c'est effectivement comment s'assurer que cette prod est pérenne. Marche. Tu vois qu'on évite le problème de ce matin où le truc tombe.

00:00:55 Speaker 1
Les problèmes de SSO, de DEV et compagnie, ça va être un des un des premiers sujets qu'il va falloir traiter. Parce qu'à partir du moment où c'est de la prod, peu importe si c'est de l'intégration, techniquement, ça c'est ceux qui les utilisent de l'autre côté de du mur, ils s'en foutent royalement.

00:01:10 Speaker 1
Mais faut que la base ne soit pas perdue, que les données restent, que ça soit accessible à tout le monde, en chez eux ou pas chez eux. Donc il va falloir qu'on regarde comment. Et je sais qu'il y a on peut pas forcément aller tout de suite en prod ou ce genre de choses, mais il va falloir trouver un intermédiaire, avoir du monitoring,

00:01:29 Speaker 1
Avoir de l'alerting, tout ça comme n'importe quel process de prod. C'est pour ça,

00:01:34 Speaker 2
C'est ce que j'allais venir aujourd'hui.

00:01:37 Speaker 2
On a trois environnements. On a l'environnement qu'on va appeler proto, qui est un environnement sur lequel on itère.

00:01:49 Speaker 2
En fonction du workshop, après on a un 2e environnement qui est ce qu'on va appeler la production sous 2 formes. Comme pour une production, on a besoin d'un dev qui valide le développement et qui permet au développement. Et après, on a un environnement d'intégration qui va nous permettre aujourd'hui de faire de la prod.

00:02:12 Speaker 2
À terme, cet environnement il y aura un environnement de staging qui sera présenté aux users pour valider que l'application répond à la demande des users et un environnement de prod qui sera celui bien sûr où il y a toute la prod.

00:02:26 Speaker 2
Maintenant, pour avoir du staging et de la prod, il faut avoir une PCL qui est validée. Là, je suis en cours de validation de cette formalité. J'espère l'avoir d'ici fin du mois pour pouvoir démarrer le mois de novembre avec une PCL validée qui nous permettra d'avoir officiellement le droit de faire de la production.

00:03:02 Speaker 2
Et donc à ce moment-là, soit on arrive à avoir des APS rapidement,

00:03:07 Speaker 2
D'autres équipes, style GM ou style Pablo, qui peuvent nous assurer de l'APS derrière. Soit en attendant, pour être sûr que nous ayons des environnements de production, ça sera nous qui assurerons la partie APS dans un premier temps.

00:03:26 Speaker 1
Aujourd'hui, on n'a pas de alors juste pour revenir là, effectivement, la gestion nous a vraiment c'est une chose, là il y a vraiment une gestion opérationnelle de la prod. Aujourd'hui, c'est de la prod, on a, c'est l'intégration, c'est de la prod. Aujourd'hui, tu fais tomber ça, Damien, il te tombe dessus, il t'éclate, il avait vu ce matin que le truc était pas disponible. Donc va falloir qu'on gère de la prod, peu importe, effectivement on est. Mais donc ça veut dire que pour avoir de l'a PS qu'on a un budget machin qu'on aura pas pour l'instant et surtout pas avec un outil et compagnie, ça veut dire que c'est nous qui allons assurer l'a PS. Donc ça veut dire qu'il faut que nous, vu qu'on est pas APS,

00:03:57 Speaker 1
Qu'on est pas d'astreinte et compagnie, qu'on est des outils suffisants pour que la chose ne devienne pas trop pénible. Oui mais ça c'est la théorie, c'est à dire que ça la théorie on est tous d'accord, c'est une théorie classique. Sauf que aujourd'hui avant d'arriver dans cette théorie-là, on est déjà. Donc on est loin de la théorie.

00:04:16 Speaker 2
L'idée c'était de refixer aussi bien ce qu'on a que les buts à atteindre. Donc maintenant aujourd'hui on est sur l'environnement de développement, dev et intégration, on est en semi-manuel.

00:04:30 Speaker 2
Suite à l'écueil de vendredi soir,

00:04:34 Speaker 2
Je me suis mis ce matin en charge de réviser complètement le processus d'exposition et de l'automatiser complètement.

00:04:44 Speaker 2
Et suite à l'écueil de ce matin qui était donc que toute la plateforme n'avait pas été remontée parce que ce weekend il y a eu des maintenances Linux et que derrière je n'avais pas de système pour automatiquement remonter les images,

00:05:01 Speaker 2
Bah ça sera de fait pris en compte par ce nouveau script qui va tourner que je vais mettre un scheduler qui va tourner tout. Toutes les quarts d'heure qui permettra de dire est-ce que je suis, est-ce que ça tourne?? Oui non, si ça tourne pas, je remonte, si ça tourne, est-ce que c'est à jour?? Oui non, et si c'est pas à jour, je fais tomber l'instance qui n'est pas à jour, je récupère la nouvelle image et je redémarre et je m'assure dans les dans tous les cas que ça fonctionne.

00:05:28 Speaker 1
Est-ce que ça serait pas bien d'avoir un portail par environnement qui remonte ces statuts là, qui se plug et qui permette à des gens qui soient admin, c'est à dire nous ?

00:05:38 Speaker 1
De pouvoir le faire, c'est à dire que

00:05:41 Speaker 1
Aujourd'hui, pouvoir le redémarrer, le relancer, c'est si t'es pas là, si t'es parti et que t'es en trajet et compagnie, à un moment donné, si les mecs veulent remplir et qu'on nous dit il y a personne qui peut relancer parce que Marc est parti.

00:05:54 Speaker 2
L'idée, c'est ça, c'est exactement ça : vendredi soir,

00:05:57 Speaker 2
J'ai transféré les billes à Baptiste pour qu'il puisse le faire parce qu'il a des outils pour le faire. Et manque de pot, une coquille s'est glissée et pour arrêter cette coquille possible. Eh bien, ça va être automatisé.

00:06:08 Speaker 1
Oui, c'est ça, mais tu vois, on peut prévoir un petit portail. Je peux développer un petit portail. Non, pas besoin.

00:06:13 Speaker 2
Le script à 2 balles saura très bien le faire et ça suffit largement. Pourquoi je te dis ça ? C'est parce que dans le principe,

00:06:23 Speaker 2
À moyen terme, parce que je peux pas dire à court terme, c'est pas la chose que je ferais tout de suite. Le but, c'est de passer sur une instance cube parce que l'instance aujourd'hui, l'instance qu'on a en développement, qui est l'instance Docker, n'est pas adressable sur les environnements de staging et de prod.

00:06:38 Speaker 2
Par contre, sur Kube qui va être utilisé après par les APS, on peut avoir un cube de dev.

00:06:47 Speaker 2
J'ai fait une commande de cube dev et il faut que j'implémente le cube dev. Et une fois qu'on aura le cube dev, on aura plus ces notions de besoin de d'arrêter de reprendre ensuite parce que ce sera automatiquement géré par Kube.

00:06:58 Speaker 2
Donc en attendant, je fais un script à base, il y a pas besoin d'aller plus loin pour.

00:07:04 Speaker 1
En tout cas, faut qu'il y ait un process clair, faut que ça tourne, faut que tu vois ici les problèmes de connexion se règlent, tout ça va falloir qu'on le gère parce que c'est de la vraie prod. C'est vraiment un sujet.

00:07:16 Speaker 1
Donc après, il y a deux sujets. Enfin, du coup, après, il y a deux choses qui sont sur un peu le même niveau de priorité. Il y a la roadmap fin novembre où on doit sortir deux use cases. C'est deux use cases, SK monitoring plus.

00:07:34 Speaker 1
TPRM MVP qu'il va falloir développer.

00:07:38 Speaker 1
Je vais découper ça en trois et vous me dites si vous êtes d'accord. HeadCard Monitoring, c'est une version où on analyse, on charge un fichier Excel et c'est de la visualisation et de la répartition et du workflow, c'est-à-dire très UI oriented, assez peu d'intelligence hors métier qu'il faut mettre. Et cette intelligence a été vue dans les protos, donc ça va être très facilement implémentable par Claude.

00:08:01 Speaker 1
La partie.

00:08:03 Speaker 1
CPRM, on va dire pareil, référencer le contrat, ce qu'on a vu dans le dernier workshop, pareil, assez peu de subtilités et compagnie.

00:08:13 Speaker 1
3e élément qui là est beaucoup plus complexe, c'est le fameux contexte d'analyse de comment on intègre toutes les données Dora, comment on relie un contrat, comment on extrait les choses, tout ce truc-là qui est finalement de l'amélioration extrêmement enfin.

00:08:31 Speaker 1
Extrêmement complexe, j'en sais rien, mais déjà il y a un certain nombre de fonctionnalités attendues depuis le connecteur LLM qui sera utilisé.

00:08:39 Speaker 1
Et donc là du coup, ce qui me fait lire donc ce qui me ce qui ce qui dit qu'il y a un autre sujet qui est effectivement tout ce qui est la gestion des connecteurs qui va devenir une priorité. C'est-à-dire qu'aujourd'hui bah pour tourner, on a un connecteur SSO. Bon, celui-là, on l'a. il tourne, il fonctionne. On a un début de connecteur LLM.

00:08:57 Speaker 1
Donc il t'a dit Baptiste que c'est bon?

00:09:00 Speaker 1
Donc on a un début, donc pareil pour Kenza. Donc il a réussi à plugger le LLM sur le Gofco, donc ça fait du refraising simple.

00:09:07 Speaker 2
Mais pour être clair, c'est pas moi qui l'ai trouvé,

00:09:10 Speaker 1
C'est Baptiste. OK, bravo Baptiste.

00:09:12 Speaker 2
Moi je l'ai implémenté, j'ai implémenté ce qu'il m'a dit.

00:09:15 Speaker 1
Non mais très bien. Mais du coup voilà, on va avoir besoin aussi de mettre des connecteurs. Typiquement là effectivement, alors sur du Excel, ça va pas être très grave si c'est pas un connecteur. Mais du coup faut qu'on regarde aussi quels sont les connecteurs qui vont être importants d'implémenter.

00:09:29 Speaker 1
Pour que derrière, finalement,

00:09:31 Speaker 1
Moi le travail va être facile parce que du coup tout ce qui est génération d'u. i et de back-end métier, finalement avec du cloud, ça se fait très bien. Baptiste nous a montré que la semaine dernière que même avec du LLM interne, on est capable de faire ça aussi. Donc va falloir qu'on travaille dessus un petit peu en background pour améliorer tout ça. Mais en tout cas, voilà, va falloir avoir vraiment un travail là de librairie pour le traiter. Typiquement, on a parlé Opale. Aujourd'hui, on a un truc qui va être qui va être très lié à SSO, c'est bah dès qu'on veut paramétrer des accès et compagnie,

00:10:04 Speaker 1
Bah faut qu'on puisse les charger assez facilement. Donc, et Opale aujourd'hui, ça sera, ça sera un fichier Excel avant de se connecter à Opale, donc comment on charge le fichier Excel et compagnie. Donc va falloir qu'on se, qu'on se, qu'on regarde un petit peu comment ce split de travail sur les librairies,

00:10:18 Speaker 1
Mais aujourd'hui, du coup, quelque part, on va dire dans la. Séparation un peu naturelle qui s'est faite maintenant, on a le premier sujet qui est de la prod, qui est plutôt pris chez enfin tout ce qui est pas de la prod, mais tout ce qui est gestion des environnements, déploiement, processing et compagnie. Cicd donc qui est plutôt chez toi, Marc, la partie connecteur qui est pour moi plutôt chez toi,

00:10:39 Speaker 1
Baptiste, il réagit pas. Donc si tu si tu dis pas rien, si tu dis rien, moi je prends ça pour un oui, fais gaffe.

00:10:46 Speaker 2
Alors elle est plus ou moins chez Baptiste.

00:10:48 Speaker 2
Elle est plus ou moins sur les plus ou moins sur les connecteurs, dans le sens où les prochains connecteurs qui vont être nécessaires sont des connecteurs que j'ai plutôt développé déjà. Donc il faut que je les ramène et c'est parce que du coup,

00:10:59 Speaker 1
C'est quoi les connecteurs? Parce que là du coup, c'est pareil, va falloir se les lister et qu'on se les priorise par use case métier.

00:11:06 Speaker 3
Donc voilà, avant de s'organiser, et cetera.

00:11:09 Speaker 3
Noter tous les backlogs qu'on a sur les mois. J'ai mis 3 sujets des use cases.

00:11:13 Speaker 1
C'est ça, les librairies et le transverse,

00:11:15 Speaker 3
Et après on se met des priorités et ensuite on verra comment se réalise.

00:11:18 Speaker 1
C'est pour ça que moi je l'ai pivoté parce que le fait que la prod passe devant tout donc faut vraiment qu'on se le rentre en tête.

00:11:29 Speaker 2
Et c'est ma priorité de ce matin.

00:11:31 Speaker 1
Non mais exactement oui mais en fait c'est la priorité même de tout le monde, c'est à dire que du coup. Toi tu peux être dessus à fond, mais du coup, si la prod elle tombe et que ça marche, ça invalide nos use case et compagnie, ça veut dire que le truc est pas sécure, ça veut dire que les mecs vont dire bah peut-être ça va couper les use case parce qu'on voit qu'on est même pas capable de tenir un use case qui est simple. Donc c'est pour ça que du coup je précise bien la prod et la faire de tout. Si ça ne marche pas, faut que tout le monde y mette sa petite main pour faire en sorte que ça fonctionne.

00:11:54 Speaker 1
Et après, effectivement, tu as les use case et la partie librairie qui va falloir.

00:12:03 Speaker 2
Encore plus prioritaire, c'est Invoice Analyzer. Pourquoi ? Parce que Invoice Analyzer, il devrait être livré et qu'on l'a toujours dans les trucs et donc nous, il faut qu'on le finisse absolument.

00:12:12 Speaker 1
Oui, mais c'est pareil, c'est la librairie finalement, de ce que je comprends, Baptiste, toi c'est bon, tu l'as déjà faite,

00:12:20 Speaker 2
Elle est pas au format librairie,

00:12:21 Speaker 1
Elle est pas au format librairie mais le moteur est là. On a vu ce matin qu'avec le workshop, faut juste re-pivoter un petit peu l'UI et compagnie, je vais le prendre. Mais ça, globalement, ça veut dire que dans la semaine, c'est un sujet qui peut être prêt.

00:12:34 Speaker 2
C'est pour ça. Je veux juste remettre Invoice dans la liste des courses parce que nous, on espère depuis quelques temps pouvoir dire ça y est, c'est fini et ça ne l'est toujours pas.

00:12:45 Speaker 1
Chaque fois, on a eu des choses et il faut être honnête,

00:12:48 Speaker 2
Les workshops n'ayant pas été bien faits au départ, c'est ma part que je prends.

00:12:55 Speaker 2
Ont fait que aujourd'hui, on a encore eu un workshop il y a une semaine qui disait on va encore faire des petites modifications. Là maintenant, je dirais globalement sur cette partie là, on est bon. Sauf que ce matin, on se rend compte que finalement, avec une nouvelle ouverture, on va encore rechanger des petites choses. Donc c'est pas grave,

00:13:11 Speaker 2
C'est juste qu'on va essayer d'arrêter Invoice, de dire que Invoice on le finit en 2027.

00:13:18 Speaker 1
Invoice, le proto et les trucs, le proto, je vous le prends dans la journée, je vous le prends dans la journée, ça va pas être un gros sujet parce que le moteur, en fait, c'est là où on va être le plus dépendant et du coup c'est là où ça va devenir critique. C'est vraiment la partie librairie, c'est à dire que là du coup c'est le moteur qui c'est ça.

00:13:35 Speaker 2
Donc pour moi, le P Un en terme de use case, on ap Un qui est invoice, P 2 qui est hache monitoring et P 3p 3 qui est TPRM agent parce que il est un peu plus compliqué,

00:13:46 Speaker 2
Je te laisse modifier Baptiste. Après, en termes de connecteurs, on Asso et LLM, ça c'est vrai, et je dirais maintenant, entre guillemets,

00:13:54 Speaker 2
À 2 3 virgule près, ils sont finis,

00:13:57 Speaker 1
Ils sont-ils sont opérationnels,

00:13:59 Speaker 1
Voilà, ils sont pas finis, mais ils sont-ils fonctionnent,

00:14:01 Speaker 2
Ils ont une version et on va le faire évoluer.

00:14:05 Speaker 2
Donc ensuite, on a Opale qui va nous être nécessaire, on a Sendmail qui va nous être. Indispensable. Alors on va pas l'appeler SML, on va l'appeler EMA parce que c'est la même chose, c'est la version CIP, c'est juste oui.

00:14:22 Speaker 1
Alors en mettant des noms compréhensibles par tout le monde, SML c'est mieux. Mail, tu vois, juste mail,

00:14:28 Speaker 1
Mail manager, c'est mail manager en fait, c'est après la techno qu'on implémente en compagnie entre parenthèses,

00:14:35 Speaker 2
C'est la gestion des users. Non mais comme ça, on parle produit et entre parenthèses, on se met tous d'accord.

00:14:42 Speaker 2
Ensuite, nous, en termes de connecteurs, on va en avoir un qui va être indispensable, c'est CyberArc parce que tout le stockage des credential va être indispensable.

00:14:52 Speaker 2
Et donc ça, moi je l'ai, il faut juste que je le ramène, je suis en train de le ramener.

00:14:57 Speaker 1
Est-ce que du coup je le mettrai? Ça c'est de la librairie ou c'est de l'environnement CICD,

00:15:01 Speaker 2
Ça non, c'est de la librairie en fait.

00:15:03 Speaker 1
Pourquoi c'est de la librairie? Parce que non, mais ça se présente sous la forme d'une librairie, j'ai pas de problème, ça c'est technique encore une fois.

00:15:10 Speaker 1
C'est du coup CyberArc, c'est de la gestion d'environnement, c'est comment on accède, comment on sécurise les environnements, les fichiers d'environnement, les c'est les credentials, c'est les mais du coup c'est bien le les credentials, le service de credentials, la fonction de credentials, elle est portée par le SSO, ça c'est la librairie fonctionnelle.

00:15:28 Speaker 1
Tu peux Tu peux même remplacer le SSO par credentials et le credentials c'est fait par SSO,

00:15:36 Speaker 1
Le CyberArc c'est.

00:15:38 Speaker 1
C'est ça, c'est ça à quoi? C'est quoi la fonctionnalité de SIBAR?

00:15:41 Speaker 2
Le stockage des credential applicatif et système.

00:15:43 Speaker 1
OK, donc on est bien d'accord,

00:15:46 Speaker 2
C'est de la gestion d'environnement,

00:15:47 Speaker 1
Je sais, c'est pour ça que ça va pas dans user, ça va pas dans le credentials management qui est du SSO et qui utilise des variables d'environnement et compagnie. Là, t'as besoin d'avoir une sécurité des environnements qui font chacun leur propre set qui est accessible, machin, qui est via SIBAR parce que tu pourras pas les adresser sur staging et prod et machin. C'est de la gestion d'environnement finalement, c'est de la robustification et la mise aux normes de tes environnements et de ton pipeline de dev jusqu'en prod.

00:16:14 Speaker 1
C'est pas une librairie fonctionnelle,

00:16:17 Speaker 1
T'en as besoin ? Oui, tout comme besoin. T'as Sinon, on va dans la librairie, on va mettre aussi tout ce qui est script de déploiement et compagnie. C'est pas ça,

00:16:25 Speaker 2
C'est autre chose.

00:16:26 Speaker 1
Et pour moi, Cyberar, ça va aussi, ça va avec, c'est dans la Factory,

00:16:31 Speaker 2
C'est pas dans la librairie.

00:16:35 Speaker 1
Appelons ça comme vous voulez. Si pour vous Factory c'est l'environnement, et librairie c'est les fonctions de support fonction.

00:16:42 Speaker 2
La librairie, c'est du dev. La Factory, c'est des fonctionnalités.

00:16:48 Speaker 1
Une librairie, là j'ai si on renomme les librairies, c'est ce qui va permettre de faire des opérations métiers, se connecter, interroger un métier,

00:16:58 Speaker 2
C'est ça le truc, c'est pas une fonction, c'est ce que je t'ai dit.

00:17:03 Speaker 1
C'est que je veux séparer les 2.

00:17:05 Speaker 1
CyberArc c'est de la gestion aujourd'hui.

00:17:08 Speaker 1
CyberArc, c'est de ta gestion d'environnement aujourd'hui. Tu n'as pas de prod, tu n'as pas de staging. Quel est le besoin de CyberArc ?

00:17:14 Speaker 2
T'es sûr qu'on a de la prod et du staging sur CyberArc ?

00:17:18 Speaker 1
Non mais aujourd'hui, sur ce qu'on fait, nous, on a du produit et du staging, donc on a pas de CyberArc, donc c'est très lié à l'environnement.

00:17:28 Speaker 1
C'est pour ça que je veux séparer les fonctions métiers. Les connecteurs métiers, les connecteurs stockage qui auront des sous-connecteurs fichier S3, SharePoint, machin, na de ce qui est de la gestion d'environnement.

00:17:42 Speaker 3
Et tu vois,

00:17:43 Speaker 1
Si on prend ce truc-là, c'est des trucs où typiquement tais-toi,

00:17:47 Speaker 1
Processus de dev, gestion des machines, monitoring, machin, na. Tout ça, c'est des choses techniques, c'est le support qu'on a besoin de mettre en place pour tous les projets.

00:17:57 Speaker 1
Là où la librairie, c'est de la fonctionnalité pour adresser les use cases.

00:18:03 Speaker 2
C'est juste une mais c'est pour ça que la librairie il y a 2 types de librairies,

00:18:06 Speaker 1
C'est ça que tu veux dire exactement, c'est après faut voir comment tu l'appelles, mais faut je préfère qu'on sépare parce que les priorités sont pas forcément les mêmes. Tu vois, un CyberArc, oui, il nous le faut, mais tant qu'on a pas de staging et de prod, tu vois, j'ai envie de te dire la priorité du CyberArc elle est assez bien,

00:18:20 Speaker 2
C'est que moi tout ce qui est développé,

00:18:22 Speaker 2
Par exemple la partie messagerie,

00:18:24 Speaker 2
Elle est développée avec CyberArc.

00:18:27 Speaker 2
C'est à dire que elle est intégrée complètement, elle intègre complètement Cyber Arc. Si j'ai pas de Cyber Arc derrière,

00:18:34 Speaker 2
J'ai pas de messagerie, parce que moi, quand j'ai un ce qui n'est pas le cas aujourd'hui, elle il va, tu n'as pas besoin de mettre les credentials,

00:18:42 Speaker 2
C'est à dire que les credentials viennent de base avec la fonctionnalité,

00:18:46 Speaker 2
C'est à dire que du LLM par exemple.

00:18:49 Speaker 2
Moi, je dirais en tant que telle, la fonction LLM n'a pas besoin d'avoir les credentials, elle va automatiquement. Aller chercher ces en fonction de son environnement, enfin credential et paramétrage et tout ce qui va derrière, c'est de dire bah voilà, je suis sur je lance une fonction LLM. Donc ce qu'on dit c'est que du coup pour la fonction,

00:19:05 Speaker 1
Si on veut faire une fonction d'envoi de mail de notification par mail dans nos applicatifs, il y aura un prérequis technique qui sera d'adresser les la gestion des c'est ça? Voilà.

00:19:15 Speaker 1
Bah c'est du coup c'est tu vois, on sépare les 2 choses au même titre que LLM,

00:19:19 Speaker 2
On va le on va le refaire dans ce sens-là, on va le reprendre dans ce sens-là.

00:19:23 Speaker 1
Pareil, ça sera une évolution. Aujourd'hui, on a une V un, demain il y aura une V 2,

00:19:27 Speaker 2
Il y aura une V 3.

00:19:29 Speaker 1
C'est pour ça que c'est pas non mais si c'est obligatoire, je sais pas.

00:19:32 Speaker 1
Du coup, si on peut pas envoyer un mail sans avoir CyberArc, je suis quand même assez sur le cul, mais c'est pas qu'on peut pas envoyer,

00:19:38 Speaker 2
C'est que moi j'écris des fonctions.

00:19:41 Speaker 1
Donc c'est ton implémentation qui fait que on en a besoin, tu vois, c'est un peu différent quand tu racontes l'histoire. Donc ça veut dire que peut-être que si on a pas envie de se faire chier avec CyberArc, peut-être qu'il faut juste réécrire le cellmail pour pas utiliser CyberArc. C'est une solution aussi qui est possible en fonction de imagine on a besoin de faire du cellmail demain et bah du coup faut mieux réécrire la fonction sans CyberArc et se dire on le on le remettra sur avec CyberArc après c'est mais du coup faut bien faut bien splitter ça, c'est à dire que là du coup va falloir définir toutes les librairies fonctionnelles, va falloir définir bah.

00:20:09 Speaker 1
Tout ce backlog aussi d'environnement technique qu'il va falloir mettre et qu'on va adresser en fonction des use cases.

00:20:15 Speaker 1
Et c'est là où donc de quoi? Très bien.

00:20:19 Speaker 3
Ouais, vous voyez d'autres librairies là à côté?

00:20:22 Speaker 1
Bah pour moi, va falloir bah alors c'est le composant de la librairie de stockage de alors de stockage en lecture et écriture qu'il va falloir gérer.

00:20:30 Speaker 2
Alors après ça, attends, ça c'est est-ce qu'on parle de stockage S 3 justement?

00:20:34 Speaker 1
Je parle de stockage stockage, un stockage ça peut être du fichier.

00:20:39 Speaker 1
Sur du folder NAS et compagnie, ça peut être du s 3, ça peut être du SharePoint et ça va être des quelque part des sous connecteurs,

00:20:45 Speaker 1
C'est à dire que du coup après on va pouvoir la fonction de je stocke, j'ai pas besoin de dire je vais pas faire des librairies, je stocke sur s 3 machin, c'est je stocke point. Si demain ça change, on aura d'autres éléments de stockage,

00:20:59 Speaker 1
Peu importe. Mais du coup, la fonctionnalité c'est bien du stockage,

00:21:01 Speaker 2
Lecture, écriture maintenant.

00:21:03 Speaker 2
Donc dans ce cas-là, c'est pas SharePoint, c'est s 3.

00:21:07 Speaker 2
Si tu. Tu veux pas faire de différence?

00:21:08 Speaker 1
Le stockage pour nous, c'est du S 3S 3 ou non parce que lecture écriture. Non mais pour moi, il y a pas que du stockage. Pour moi, il y a un module de lecture écriture de données sur du réseau,

00:21:21 Speaker 1
Je sais pas comment, je sais pas, je sais pas comment le c'est ça. Est-ce que du coup on mutualise le stockage et même en dessous de ça? Enfin, là c'est plutôt une question d'architecture, est-ce qu'on. Un niveau stockage, après derrière ça peut être ou du fichier. Et si c'est du fichier, Bah ça peut être du s 3, du NAS, du SharePoint, c'est du stockage DB. Est-ce que c'est du SQL Lite, du Postgre, du Oracle, du truc?

00:21:44 Speaker 2
Faut. C'est pour ça que pour moi le stockage c'est un peu trop, un peu trop.

00:21:48 Speaker 2
Moi je pensais stockage S 3 SharePoint qui sont des besoins différents,

00:21:52 Speaker 1
Mais va falloir se poser un peu la question de comment on design ça.

00:22:03 Speaker 3
Que je ne maîtrise vraiment pas du tout. Donc enfin, je mets un petit warning là-dessus.

00:22:07 Speaker 1
Oui mais après c'est pareil, là tu vois, ça sera peut-être Marc qui le fera ou du coup tu prendras plus de temps,

00:22:12 Speaker 1
Mais là c'est plus pareil. Aujourd'hui, c'est plus toi qui fait les librairies, mais demain tu pourras aussi travailler sur l'environnement ou sur les use cases. Tu vois, ça c'est pas forcément la répartition, elle est pas elle est, elle sera pas forcément comme ça, mais et pareil, on a on a oui oui je sais-je sais. Et on aura le cas aussi de bah du potentiel remplacement des fouets qui va falloir qu'on définit. C'est sur qu'est-ce qu'est-ce qu'on a besoin de récupérer comme skills là-dessus.

00:22:37 Speaker 2
Donc là Donc là, juste storage,

00:22:40 Speaker 2
Je préfère avoir plusieurs lignes Storage S 3,

00:22:43 Speaker 2
SharePoint et DB.

00:22:47 Speaker 2
Je suis chiant, mais pour moi c'est vraiment des sujets bien distincts.

00:23:02 Speaker 1
Mais ça, à la limite, j'ai je tu vois je l'écrire là, on peut-on peut faire une liste à la Prévert, mais du coup va falloir regarder par use case. Typiquement, là ça sert à rien qu'on se qu'on se prévoit de qu'on fasse trop de connecteurs en avance, parce que ça se trouve finalement, on va peut-être avoir besoin de retravailler LLM plutôt que de faire un nouveau connecteur. C'est vraiment le use case qui va indiquer quelle est la priorité des connecteurs.

00:23:23 Speaker 3
Voilà, donc c'est pour ça que là où le la vision de là où peut-être qu'on pourra aller et le but c'est qu'on soit des priorités.

00:23:33 Speaker 1
Oui oui c'est ça, mais je ce que je veux dire, c'est que du coup tu vois des connecteurs, en fait, on va les on va les découvrir assez vite. Tu vois, je suis pas sûr qu'on ait les capacités aujourd'hui physiques de se dire: Ah bah tiens, j'ai 15 connecteurs et du coup je peux bosser sur un connecteur qui est pas une utilisation dans un dans un des use cases. Tu vois, là on va les adresser vraiment de manière très directe.

00:23:53 Speaker 1
Tu vois le mail, il y en a aucun qui utilise le mail, donc ça va pas être une priorité de dingue.

00:23:59 Speaker 1
Non, aujourd'hui tu vois, on est passé par Teams. Teams ça suffit. On fait de la notif Teams, il y a pas besoin de code.

00:24:09 Speaker 1
C'est une URL à appeler juste.

00:24:11 Speaker 2
À ce moment-là, tu peux nous la donner. Ça veut dire que il faut que tu me la donnes celle-là.

00:24:15 Speaker 1
C'est pas une URL, c'est t'appelles directement l'URL de Teams, c'est comme Send Two,

00:24:20 Speaker 1
Enfin, Mail Two. C'est le même principe,

00:24:23 Speaker 1
D'accord. Tu fais, je sais pas quoi, une Teams et tu lui passes l'adresse, le titre, les messages et ça te génère une, ça t'ouvre Teams avec la notification.

00:24:31 Speaker 4
Après on peut.

00:24:33 Speaker 1
Après, on peut effectivement faire une petite librairie si on veut packager des trucs là pour que tu appelles via une fonction propre et compagnie. Mais tu vois, il y a pas de pour avoir le titre, pour avoir les destinataires, le tracer, le loguer si on veut savoir ce truc-là. Mais c'est pour ça que du coup le use case on va falloir découper à chaque fois chaque UC en disant est-ce qu'on a la librairie?? OK, du coup typiquement.

00:24:54 Speaker 2
Storage G 3 pour moi, on en a besoin parce qu'on en avait dans le moteur d'Invoice. Maintenant, si toi tu veux qu'on le sorte.

00:25:03 Speaker 1
Ah c'est non, mais c'est ce qu'il faut. Typiquement, on a besoin de, on va avoir besoin d'aller lire sur du SharePoint pour Invoice,

00:25:09 Speaker 1
Pour la MS List.

00:25:11 Speaker 2
Donc ça veut dire que c'est ça SharePoint pour moi est bon DB, c'est à savoir si on en a besoin ou pas.

00:25:16 Speaker 1
Tu vas en avoir besoin si tu veux plugger à Opale. Aujourd'hui, la seule solution qu'on a c'est du Opale,

00:25:22 Speaker 2
C'est une API.

00:25:24 Speaker 1
Je vous ai pas compris parce qu'on en parle en même temps.

00:25:28 Speaker 3
Et puis il y a Hey,

00:25:30 Speaker 1
Il y a Kenza qui tousse tout ça sur son ordi,

00:25:32 Speaker 2
C'est compliqué.

00:25:36 Speaker 2
L'idée, c'est que Opale ce n'est pas une base de données, c'est une API.

00:25:40 Speaker 1
Ah, il y a une API ? Je sais pas, moi. On m'a toujours dit qu'il y avait pas d'API.

00:25:45 Speaker 2
Ah parfait, par contre je n'ai pas encore les accès sur l'a. Ah oui, donc on va passer par un fichier parce que moi c'est ce qu'on c'est.

00:25:57 Speaker 1
Non mais moi aussi j'avais entendu que Copal avait des API, sauf que personne n'y a jamais accès et c'est pour ça que tout le monde fait ça avec des fichiers ou des bases de données. Donc c'est là où faudra pas se tromper de combat,

00:26:07 Speaker 1
C'est à dire que si aujourd'hui peut-être qu'il y a des API, si on court après vu qu'on est dépendant d'autres équipes. Et en attendant, on a découche leurs actions. Il y a un connecteur qui sera implémenté avec le user management pluggé sur le fichier ou sur la base de données Opale. Et le jour où l'API, on la reçoit vraiment, du coup, on repriorise et ça sera transparent de manière.

00:26:26 Speaker 2
C'est pour ça que j'ai amené le sujet après de DB. Est-ce que toi tu préfères finalement gérer de la DB comme PostgreSQL plutôt que du SQL Lite ou du fichier.

00:26:36 Speaker 1
Ah non, mais maintenant il va falloir gérer qu'on se pose du et qu'on utilise une vraie base de données machin. Donc la DB lecture écriture aujourd'hui, pareil, tant qu'on est sur des petits volumes de données et compagnie,

00:26:47 Speaker 2
C'est plus pour la persistance.

00:26:49 Speaker 1
Oui, que je parle de... Ah non, mais oui, ça va falloir le rentrer.

00:26:53 Speaker 2
Voilà donc la DB pour moi, ça c'est important de la mettre rapidement.

00:26:57 Speaker 1
C'est que ça oui, je pense qu'il faut qu'on switch assez rapidement, pour qu'on n'ait pas à gérer un fichier data machin, qu'on ait une vraie DB. Elle, je suis pas sûr qu'on puisse aller en prod avec une DB et qu'on puisse appeler depuis un serveur de dev,

00:27:10 Speaker 2
On va être niqué quand même.

00:27:12 Speaker 1
Oui, mais qui sera pas backupé, machin, OK parfait.

00:27:20 Speaker 1
Non, c'est pour ça que je pensais que tu peux exporter. Oui, moi ce que je parlais effectivement, c'est d'avoir la persistance. C'est pareil si la base de dev, personne ne la sauvegarde. Si on a des problèmes, faut que ça soit nous qui la sauvegardions.

00:27:35 Speaker 2
Après, ça sera un autre.

00:27:37 Speaker 1
Ça sera la gestion des environnements, ça sera la gestion technique et compagnie.

00:27:40 Speaker 2
Mais faut falloir qu'on prenne pour chaque qu'on découpe chacun des use cases.

00:27:44 Speaker 1
On part du use case une fois qu'on a géré la preuve, on découpe, on regarde quels sont les connecteurs qui sont décidés, quel niveau de connexion on a besoin de décider. Je pense que c'est aussi important parce que oui, c'est bien qu'on se dise on fait des super connecteurs, super méga chiader et compagnie, mais faut rester quand même.

00:28:03 Speaker 1
Adaptée aux besoins. Il faut vraiment le faire en itératif, il faut pas le faire trop vite, mais il faut vraiment être en itératif et se dire là on répond à la fonction, après on l'améliore machin, on peut faire plein de petites versions et compagnie.

00:28:16 Speaker 2
Où est-ce qu'on a la liste parce que là on a un fichier PowerPoint, est-ce que dans l'IA hub ou ailleurs on peut se gérer,

00:28:23 Speaker 1
On peut se faire un mini Jira, on peut se mettre ça dans un coin du IA hub et compagnie, ça rejoint un peu les sujets transverses.

00:28:29 Speaker 1
Je sais pas si vous voulez rajouter des librairies, mais pour l'instant je pense que ça sert à rien d'essayer de faire une liste à la préfère.

00:28:35 Speaker 1
C'est ça. Et après sur la partie transverse, ce que je vois surtout, donc c'est effectivement donc il y a la partie prod mais qui est encore à part et après la partie transverse c'est tout ce qui est méthodologie, c'est à dire qu'effectivement aujourd'hui on a les IA hub, est-ce que c'est ça qu'on prend, comment on l'améliore, la vision PO, la vision spec, la vision, les transcripts? Pareil, y a un sujet de continuer ce que fait Baptiste, c'est à dire de comment on peut intégrer avec les outils BNP tout ce qu'on est en train de faire avec des outils en dehors. Parce qu'à un moment donné, faudra switcher tout ce qui est méthodologie, tout ce qu'on se discute là,

00:29:06 Speaker 1
Comment on le fait, quelles sont les approches et quels sont les choix de techno éventuellement tout ça. Va falloir aussi qu'on se les discute pour savoir comment on les fait et petit à petit. C'est là où il va falloir aussi se bloquer des créneaux. Tu vois, c'est des sujets qui méritent. Vu la phase, au moins une demi-journée par semaine où on ne fait que ça et on discute de voilà ce qu'il faudrait améliorer, voilà ce qu'on met en place tout de suite.

00:29:27 Speaker 2
Voici un créneau qui est réservé tous les lundis matin de 10h00 à 11h00 sur le sujet. On peut se servir de ce créneau si ça te va.

00:29:36 Speaker 1
Ah bah en tout cas, oui, déjà ça fait 1 h, tu vois, moi j'étais sur une demi-journée donc on est un peu plus qu'une heure.

00:29:43 Speaker 3
Mais oui.

00:29:46 Speaker 1
Non mais je pense qu'il y a un des sujets de réunion pour synchroniser et il y a du sujet de travail individuel, c'est à dire que du coup faut que chacun prenne aussi du recul en se disant justement peut-être en préambule de la réunion, OK, moi enfin comme les petits, tous les petits retours que d'amélioration, comment on peut mieux découper, comment IA? Bah tiens, moi je verrais bien ça. Moi finalement, j'ai aussi besoin d'avoir un petit workflow, j'ai besoin de visualiser ceci, cela, qu'est-ce qu'on se met aussi comme process, comme méthodo, qu'est-ce qu'on écrit? Tu vois, y a la charte est-ce qu'on reprend la charte? Est-ce qu'on reprend pas la charte? Comment on va onboarder?

00:30:17 Speaker 1
Si y a d'autres équipes qui vont commencer une fois qu'on va avoir des connecteurs, comment on peut onboarder des équipes ? Parce que ça va être aussi intéressant de dire OK, on fournit des trucs, nous on est capable de le faire, mais surtout comment on permet aux autres de le faire et de manière cadrée et compagnie. Donc faut qu'on commence à packager ça. Tous ces petits sujets-là, va falloir qu'on se les rajoute pour les suivre et les faire avancer en parallèle, parce que livrer c'est bien, mais si on est capable de livrer, de standardiser.

00:30:41 Speaker 1
Et d'aborder les autres équipes, c'est encore mieux. Ça veut dire que ça te démultiplie les capacités.

00:30:45 Speaker 2
Moi, ce que je croyais aussi aborder,

00:30:46 Speaker 3
C'était qu'on discute sur quand on a la, on a nos use case qui ont été validés. Il faut qu'on arrive à se mettre des phases pour maintenir une timeline et dire OK, là on passe de ça à ça, et cetera. Et je voulais, moi, j'ai préparé un petit truc comme ça.

00:31:00 Speaker 3
Franchement, il y aura forcément des trucs à modifier et dites-moi ce que vous en pensez. Mais pour qu'on arrive à séparer la partie où on développe, la partie où on prend les. Les retours de nos user, la partie du coup qu'on implémente ces retours là pour être sûr qu'en novembre on se retrouve pas une semaine avant à encore encore des PP.

00:31:19 Speaker 1
Oui, alors là du coup c'est une version. C'est marrant, Baptiste c'est le plus jeune, il m'a fait un truc de vieux, normalement c'est moi qui aurait dû faire un truc comme ça et toi qui aurait dû me dire mais c'est chiant ce truc.

00:31:28 Speaker 1
En fait, ça va être beaucoup plus itératif que ça parce que du coup ça va ça on va, on va pas être sur des sur des phases aussi aussi grandes.

00:31:35 Speaker 1
Et c'est surtout et c'est surtout que quand on veut des retours, on va devoir, tu vois, typiquement être card monitoring.

00:31:41 Speaker 1
Je vais livrer une version opérationnelle cette semaine.

00:31:43 Speaker 2
Alors je pense qu'il faut en livrer.

00:31:45 Speaker 2
Je pense que pour les use cases, on a besoin de plus d'itérations que une par semaine.

00:31:50 Speaker 1
De Sur quel sujet tu m'as dit sur tous les use cases, les 3 use cases qu'on a,

00:31:52 Speaker 2
On a besoin de plus d'une itération par semaine.

00:31:55 Speaker 1
Alors attention, oui alors oui, il faut aller vite, le problème d'aller trop vite. et alors? Du coup, tu vois, on a un très bon exemple qui est Damien. C'est qu'en fait tu ne laisses pas assez sécher le truc, donc du coup tout ce qui te vient à la tête est posé et est fait. Donc du coup, en fait, tu te tu prends pas suffisamment le recul. Il y a des gens qui arrivent à le faire, mais on voit que dans la réalité assez peu.

00:32:17 Speaker 1
Donc c'est pour ça que les itérations, oui, il faut que ça soit rapide, mais pas trop, parce que faut que les gens ils se posent machin, qu'ils l'écrivent pareil, là on les prend à la volée, va falloir qu'ils l'écrivent parce que comme ça quand ils vont l'écrire, ils vont se dire Ah OK, attends non, ça peut-être pas machin.

00:32:31 Speaker 1
Et donc va falloir choisir, enfin trouver le bon rythme entre vitesse et pas tomber dans la précipitation.

00:32:36 Speaker 2
Et toi, tu penses que une que 2 réunions par semaine c'est trop?

00:32:41 Speaker 1
Bah à voir aujourd'hui déjà le peut-être pour vous parce que j'avais pour vous expliquer quand je disais 222 workshop,

00:32:46 Speaker 3
C'était 2 workshops sur le cadrage fonctionnel de ce qu'on veut faire, ce qu'on veut que l'application se passe ensuite. Après, on a on va donc y a Bruno, voilà qui va via Claude va se créer l'application et là on va prendre des retours, là on aura pas besoin de prendre des retours 2 fois. Par semaine, j'ai parlé de phases de la partie, ce que on veut que l'application fasse. Une fois qu'on a créé, on va avoir des retours de je veux plutôt un bouton ici, je veux en fait modifier un petit peu ce cette partie-là et là il y aura pas forcément besoin pour moi de faire 2 allers-retours par semaine.

00:33:13 Speaker 1
Oui c'est ça sur la partie workshop, moi c'est pour ça que j'ai pas parlé des workshops parce que là du coup sur les sujets ils sont déjà faits les workshops mais après oui effectivement les workshops on peut les on peut les accélérer pour que du coup en fait là c'est intéressant parce que du coup les gens se posent les questions et effectivement faut qu'il y ait de la spontanéité sur les workshops.

00:33:30 Speaker 2
Mais il faut considère que les workshops sur HT monitoring sur TPRM sont finis.

00:33:34 Speaker 1
Oui, aujourd'hui, c'est fini pour toi. Moi, je pense que c'est fini aujourd'hui.

00:33:39 Speaker 2
Donc à ce moment-là, Baptiste, voilà, c'est ce que j'allais dire en disant voilà,

00:33:44 Speaker 3
Je pense qu'on va nous pour être peut-être aussi se mettre dire que on reviendra en arrière sur ce qu'on a dit, dire là paf, on valide cette partie-là. Effectivement, il y aura des modifications qui seront faisables, mais le corps de du case est figé,

00:33:59 Speaker 1
Non?? Pourquoi?? Parce qu'aujourd'hui, ouais, mais aujourd'hui, le maintenant le dev il va se, il va se passer en 3 phases. On a un workshop où on va définir, cadrer, machin, on va prototyper sur des données fictives et qui vont projeter un certain nombre de fonctionnalités. Fine pareil, on en revient toujours à la capacité, à la capacité un peu limitée des gens. C'est juste que du coup, sur des données fictives, on va se projeter sur des choses qui sont pas forcément complètement adaptées à ce qu'on fait et à ce qu'on a. Donc la 2e étape, finalement, c'est d'avoir cette implémentation sur des vraies données,

00:34:31 Speaker 1
Donc être capable et ce que ce que j'avais mis. Par exemple, si on prend TPRM proto et TPRM la première implémentation, bah on voit que finalement on a on a un écran qui était super chiadé sur le proto, mais au final, quand on regarde ce qu'on a de dispo et ce qu'on peut faire, bah finalement c'est pas tant que ça. Et après, du coup, ça permet aux gens de rediriger. C'est à dire que maintenant, une fois qu'on a regardé OK, quelles sont les sources qu'on a disponibles, qu'est-ce qu'on peut faire? Et bah du coup ça. C'est à ce moment-là où on va se dire: Bah tiens, ça je peux le faire, ça c'est la priorité, ça je vais plutôt focusser là-dessus. Donc c'est plutôt cette 2e gate qui est une fois qu'on a une première implémentation,

00:35:05 Speaker 1
Pareil. C'est pour ça que je vais faire headcount monitoring cette semaine, c'est à dire que quand je vais donner à Julie et Damien une version où il y aura leurs équipes avec leur gestion, et ils vont-ils vont commencer à en gros à s'en servir comme un proto de.

00:35:18 Speaker 1
Tiens, je bouge Marc de telle équipe à telle équipe. Tiens, j'ai Kenza qui change de Graduate à la compagnie où là ils vont se poser d'autres questions parce que ils seront dans des cas réels et c'est là où une semaine après on va figer et là du coup après on va fignoler parce que là on aura récupéré quelque part les vrais derniers use case.

00:35:33 Speaker 2
Du Oui, tu l'avais dit,

00:35:37 Speaker 1
Vas-y, vas-y, on continue avec Baptiste, on se garde le prénom.

00:35:44 Speaker 1
Vas-y Baptiste, je t'écoute.

00:35:48 Speaker 3
Si c'est pas définitif, on puisse switcher de phase en disant là voilà, on a fait la partie prototypage, on passe maintenant à un retour. Effectivement, avec le retour, on va bien modifier les choses et il faut que, en fait, sinon on va se retrouver à être un peu dans un phase et une semaine avant se dire OK, maintenant faut qu'on arrête,

00:36:04 Speaker 1
Faut qu'on oui oui faut non mais ça je suis d'accord, ça je suis, il va falloir qu'on formalise.

00:36:11 Speaker 1
Mais.

00:36:17 Speaker 3
On a dit OK, bah en fait ça l'air d'être bon, on a eu le retour et c'est au moment des livraisons quand on montrait qu'on avait des choses,

00:36:24 Speaker 1
On disait Ah il faut revenir là, et cetera.

00:36:26 Speaker 3
Mais c'est pour ça, c'est ce qu'on a manqué c'est d'avoir des moments en disant OK,

00:36:30 Speaker 1
Maintenant on a fait ça, on aura vos retours mais on est oui mais alors ça tu vois, c'est une c'est une fausse, c'est une fausse. Voilà Kenza me connaît, du coup c'est la fausse solution parce qu'en vrai tu peux figer, regarde ce qui se passe là, tu as fait une Voice analyzer, imagine tu aurais figé proprement machin en disant Bah c'est tout ça, c'est ce qu'on a validé. Tu arrives, tu l'implémentes, ça correspond pas. Du coup, ton excuse c'est de dire que du coup ça on a développé exactement ce que vous avez demandé, donc c'est votre faute.

00:36:58 Speaker 1
Oui mais voilà, c'est une question de d'approche,

00:37:03 Speaker 1
C'est qu'en fait oui tu as fait le job, mais dans en fait on va pas te reprocher de pas avoir fait le job, tu as implémenté ce qui a été demandé, mais au final, si ça ne sert pas, bah quelque part, quoi qu'il arrive, même si tu as fait ce qu'on avait demandé, ils vont se dire bah de toute façon c'était pas ça qu'on voulait, donc ça servira à rien. Donc à la fin si ils s'en servent pas. Et ben, j'ai envie de te dire, tu as pas fait le job même si tu as développé ce qui était écrit au truc. C'est pour ça que je il faut qu'on le fasse en 3 phases et qu'on ait cette espèce de partie où on s'autorise. Alors je sais que du coup c'est sécurisant de se dire Bah j'ai listé toutes mes toutes mes user story machin et on a bien développé ce qui a été demandé.

00:37:35 Speaker 1
Mais au final, ce qui fait valeur, c'est est-ce que du coup quand je livre et que je le mets en prod, les gens s'en servent pour ce que ça doit être fait, pour faire ce qui doit être fait. Et c'est là où faut qu'on trouve le juste milieu.

00:37:58 Speaker 1
Oui, mais tu mais tu l'as.

00:38:00 Speaker 1
Mais si c'est tu vois, si c'est si c'est si à la fin tu vois ton cas d'une motion analyzer, si à la fin ils te disent bah c'est pas ça qu'on voulait et que toi tu leur réponds bah peut-être, mais c'est ce que vous avez validé il y a 3 semaines, un mois et compagnie. Alors moi je te fume, Damien il te fume, Jean-Fred te fume, machin, quoi qu'il arrive, tu le feras fumer. Parce qu'en fait finalement, ce que ce qu'on ce qu'on a besoin, c'est de d'avoir 111 résultat qui soit. Efficace donc peu importe, tu vois, si on t'a dit "Ah oui, mais j'ai oublié de préciser que la voiture il fallait 4 roues, tu livrais une voiture où tout est écrit pour elle est posée par terre,

00:38:33 Speaker 1
C'est cool, mais ta voiture elle roule pas quoi, même si t'as toutes les justificatifs et la signature de tout le monde qui dit bah c'est fait et la phrase la plus courante que tu vas avoir c'est et ça du coup Damien en est un très bon exemple, Kenzap a une bonne maîtrise de ça, il dit mais ça c'était évident, mais ça c'était évident, mais ça c'était évident et en fait il va dire bah oui mais j'ai pas besoin de l'écrire, c'était évident.

00:38:54 Speaker 1
Mais c'est pas évident parce que nous on n'est pas censé être au courant. C'est là où tu vois, c'est après c'est une question d'approche. Je sais que effectivement,

00:39:02 Speaker 1
Naturellement, les gens aiment bien ça permet de se couvrir un petit peu.

00:39:06 Speaker 1
Moi, ce que je préfère, c'est effectivement se donner un peu de souplesse, surtout maintenant qu'on est capable d'aller un peu plus vite. Et c'est pour ça que je veux qu'on découvre en 3 phases, parce que cette phase où les gens se projettent avec des vraies données, avec quelque chose qui est cliquable, exploitable. Finalement, ça permet encore de changer d'avis.

00:39:21 Speaker 4
Baptiste, c'est pas comme avant, c'est pas comme si on y mettait beaucoup de temps ou quoi que ce soit avant de leur donner la next.

00:39:28 Speaker 4
Enfin, le la, je pense,

00:39:31 Speaker 3
Ça dépend si tu fais de l'UI, oui, mais si tu fais du vrai backend, des vraies analyses, c'est pas oui,

00:39:36 Speaker 4
Mais la validation, on la fera que sur de l'u.

00:39:39 Speaker 1
I, non, faut que le backend il marche, mais le backend c'est pareil, tu vois, y a faut que quand même que si ton invoice analyser, ton backend invoice, il est pas bon.

00:39:48 Speaker 1
Même si l'UI et machin et tout ce que tu veux, bah à la fin, ce qui va, ce qu'il va te proposer, ça sera pas bon. Et donc du coup, c'est l'ensemble qui est rejeté. C'est pas que et les gens de toute façon mélangent. Et pour les gens qui utilisent, tu vois UI ou back-end, pour eux c'est le même problème.

00:40:00 Speaker 4
C'est ouais, Baptiste, avec Damien, je pense que c'est impossible d'avoir quelque chose acté définitivement et signé et que tu et tu pourras jamais lui dire bon bah tu as validé ça, c'est de ta faute.

00:40:11 Speaker 1
Enfin. Mais il faut qu'on trouve un moyen. En tout cas, faut qu'on trouve un moyen. Et aujourd'hui, vu que c'est plus rapide, tu vois, c'est peut-être ces 3 phases qu'il faut un petit peu plus distinguer et voir comment on peut faire ça. Mais faut quand même qu'on utilise de la même manière qu'on a utilisé l'agilité par rapport au cycle en V. Alors, vous avez pas connu, mais du coup, avant on faisait des specs de tout le truc et on signait les specs et on lançait 2 ans de dev. Et à la fin, bah qu'est ce qui se passait au bout de 2 ans? Bah forcément le tout avait changé donc du coup ça marchait pas. Mais pourtant c'est marrant, on avait quand même des specs qui étaient complètement signées.

00:40:42 Speaker 1
Moi j'ai eu des specs qui ont fait 5000 pages avec tous les trucs écrits en détail. Et bah quand tu livres, si c'est pas bon, c'est pas bon. La agilité, on peut se dire bah voilà quel est le niveau, tu vois pendant combien de temps on va être itératif. C'est pour ça que il faut très vite si je sors Edcard monitoring cette semaine, ça veut dire que par exemple on a 3 semaines. Où tous les 3 jours, on peut prendre des allers-retours, des changements dernière, enfin pas dernière minute, mais des changements de fonctionnalités ou que ça soit sur le moteur ou sur l'u. i en disant bah là on peut le faire et par contre, il faut qu'on dise bah cet instant-là,

00:41:19 Speaker 1
Ouais oui c'est ça, mais finalement c'est à cette à la fin de cette phase-là que tu signes, c'est à dire que du coup, une fois qu'ils vont s'en servir, et c'est là où le. C'est pas déjà, c'est pas des fixes et compagnie, c'est que t'es encore dans la définition des fonctionnalités.

00:41:31 Speaker 1
Et après, du coup, faut que tu te gardes un petit temps pour que t'aies le temps d'implémenter, que le truc soit bien implémenté et compagnie. Mais en fait, quelque part, ta première phase de dev va être plus courte. Ta 2e phase qui est de se dire comment j'utilise en situation réelle, voilà, elle va prendre exactement voilà là par exemple ou 3 semaines.

00:41:49 Speaker 1
Et après, du coup, finalement, tu vas te garder une semaine qui va être pour ajuster ton truc une fois que tes fonctionnalités sont définies.

00:41:57 Speaker 1
Et finalement, c'est au bout des 2+3 ou des 2+2 que tu signes quelque part. Et en fait, finalement, tu signes quand même assez près du moment où tu vas livrer.

00:42:24 Speaker 3
Des trucs comme ça.

00:42:25 Speaker 1
Ouais, je pense que enfin il faut qu'on arrive à se à nous à anticiper ces choses là et à savoir où on en est parce que sinon on va du voir exactement et il faut que il faut que t'aies le l'approbation en fait des mecs aussi parce que c'est à dire que quand ils font les retours, tu vois, c'est ce que je disais par exemple là sur Go Flow, Damien il te toutes les 5 min, dès qu'il regardait, il me pisse un truc, faut que les gens aussi ils se disent bah attends, ils ont-ils ont un créneau tous les 2 3 jours, je teste, je regarde avec mes équipes, je vous fais des retours, tu vois, faut pas que ça soit non plus l'anarchie. Sur la 2e phase, parce que sinon ça va être bordélique, faut que ils se posent et qu'ils disent OK,

00:42:56 Speaker 1
Là c'est comme ça que je veux utiliser et qu'à chaque fois on valide un use case par un use case.

00:43:01 Speaker 1
Et c'est ce terme de formalisme et ce terme, ce cette notion de validation qu'il va falloir affiner pour voir qu'est-ce qui est, qu'est-ce qui nous sécure nous pour qu'on puisse faire les devs. Mais qu'est-ce qui laisse quand même un petit peu de mou pour être vraiment le plus près possible de des use cases utilisateurs pour qu'on puisse le développer correctement. quoi.

00:43:22 Speaker 3
Et du coup, tu vois, je pense qu'il te faut le enfin vu que j'ai essayé de différencier les feedbacks des du cadrage. Il faut qu'à la fin du cadrage, on puisse dire OK, est-ce que là vous êtes OK pour vous?? On est assez cadré pour pouvoir partir dans l'implémentation des sources réelles.

00:43:35 Speaker 1
Tu vois, c'est ça, c'est un c'est une pré-validation exactement,

00:43:37 Speaker 3
Faut qu'on trouve un une,

00:43:48 Speaker 1
Mais c'est là où faut que ça soit un truc léger, tu vois, là que sur R 4 monitoring.

00:43:52 Speaker 1
On a un un Go qui est ouais, allons-y, mais du coup ils savent que du coup ça va se revoir. Donc on faut qu'on voit un peu le wording parce que du coup s'ils disent bah non, je valide, bah non je valide pas machin na et qu'on trouve qu'on ajuste un petit peu sur les cas réels.

00:44:07 Speaker 1
Là, je j'ai pas de bonne solution, je sais pas comment ça va se passer, ça va. Je pense qu'on va encore beaucoup dépendre des gens là-dessus. Tu vois, typiquement, tu prends une Julie sur N 4 Monitoring. Elle a pas intégré la notion de vitesse qu'on a mis. Donc tu lui fais un workshop une semaine après,

00:44:25 Speaker 1
Elle te dit j'ai pas regardé.

00:44:26 Speaker 4
Le problème c'est que tu vois,

00:44:28 Speaker 1
Si on est sur des trucs courts, faut aussi que les on ait comité les gens pour qu'ils sachent que finalement s'ils laissent traîner le sujet une ou 2 semaines, avant ça posait pas de problème. Aujourd'hui, quelque part, si t'es pas dans le rythme pour avancer vite, quelque part on passe au use case suivant parce qu'on sera plus efficace en étant focus sur un use case.

00:44:52 Speaker 1
Pareil, il faudra voir combien de use cases on travaille en parallèle.

00:44:56 Speaker 3
Si concrètement on essaie de se créer la manière dont on va fonctionner et qu'on ait un truc sur le papier sur comment on va s'organiser, est-ce que vous serez pas content que l'on commence un use case ? Pour moi, il faut qu'on ait un meeting avec identification des connecteurs,

00:45:15 Speaker 3
Qui va être galère, pas compliqué.

00:45:20 Speaker 1
Oui, ça c'est bien, ça c'est très bien ça, parce que typiquement, et effectivement, là moi je vais développer l'aide cloud monitoring, mais je sais que du coup, alors tu vois, intuitivement, je me suis dit j'ai juste un fichier Excel à charger. Est-ce que j'ai d'autres trucs? Peut-être pas, mais ça veut dire que si je veux pas me retrouver en galère à la fin de la semaine parce qu'il me manque un connecteur dans une librairie et que je t'ai pas demandé,

00:45:36 Speaker 1
Ça marche pas.

00:45:38 Speaker 1
Donc oui, il faut peut-être faut c'est ça qu'il va falloir définir, c'est que comment on se s'organise entre nous pour la partie.

00:45:46 Speaker 1
Connecteurs, est-ce qu'il y a d'autres choses?

00:45:52 Speaker 1
Est-ce que la partie aussi source de données, définition des sources de données quelque part, la partie spec, un peu technique aussi, qu'on n'a pas intégré, qu'on fait un peu l'arrache.

00:46:02 Speaker 3
Avant de faire des prototypes, on arrive à enfin, parfois on annonce pas des choses qui seront peut-être pas faisables pour l'instant, ce qui a pas eu le cas, mais je me dis peut-être qu'un jour on va faire un prototype,

00:46:10 Speaker 1
On va les faire arriver et en fait tout est faisable,

00:46:13 Speaker 3
Baptiste.

00:46:15 Speaker 3
Ouais non, enfin si c'est la partie IA en tout cas, enfin le reste je suis d'accord.

00:46:21 Speaker 1
Alors non mais alors oui voilà, typiquement aujourd'hui, à part la partie IA qui est encore aujourd'hui très dépendante de ce qu'on a comme infra, de ce qu'on est capable de faire et que tu vois, est-ce qu'on est capable de dire aujourd'hui jusqu'où on peut aller?? Je sais même pas si moi c'est sûr que non. Toi je sais pas si t'as t'arrives à voir cette notion déjà ou pas.

00:46:38 Speaker 1
Mais oui, par contre, il y a certains sujets qu'il faudra limiter sur l'analyse.

00:46:42 Speaker 1
Mais en même temps, va falloir qu'on les limite et en même temps qu'on aille chercher toujours plus de capacité sur ce truc-là.

00:46:50 Speaker 1
Donc tu vois, c'est là où il faudra dire c'est pas possible, je vais voir comment je peux faire pour le faire.

00:47:15 Speaker 1
Alors qu'est-ce que, qu'est-ce que tu, qui tu mets et qu'est-ce que tu mets dans ces workshops??

00:47:24 Speaker 3
On réfléchit pas encore, enfin, on intègre pas encore les données réelles, et cetera, et c'est bah que ils sont.

00:47:29 Speaker 1
Ah oui, donc là t'es en phase de en phase de cadre, alors vraiment en tout en tout début. Donc, ça c'est pour les nouveaux use cases,

00:47:35 Speaker 4
Pour les nouveaux use cases.

00:47:36 Speaker 3
Ouais, OK, vu qu'on a déjà, alors on peut regarder,

00:47:43 Speaker 1
Mais ouais, sachant qu'on a déjà 15, moi j'ai 15 use cases en parallèle déjà de qui ont déjà été lancés.

00:47:50 Speaker 4
Toi t'as des transcripts et des.

00:47:53 Speaker 4
Voilà. Bah en fait, je pense c'est hyper intéressant. La dernière fois, je me suis rendu compte que Baptiste plein de ces questions, on y avait répondu dans les workshops. Du coup, il suffit juste de relire les transcripts pour qu'il que aujourd'hui,

00:48:04 Speaker 3
On a que des qui sont priorisés. Et là, je pense qu'il y a eu plein de calage à l'époque pour voir un petit peu pour comprendre ce qu'on pouvait faire et tout. Aujourd'hui, nous, on est vraiment focus sur les qui ont été priorisés.

00:48:17 Speaker 1
Mais c'est pour ça que pour moi là finalement, cette phase de workshop, quelque part on l'a vu, va falloir qu'on se prenne un peu de temps pour la revoir et commencer à l'améliorer un petit peu parce que j'ai commencé aussi à faire dans les dans les présentations, comment aborder les PE et compagnie. Mais là, je pense que c'est plutôt la 2e phase, c'est celle où tu parlais où déjà nous entre nous, comment on se définit les connecteurs, comment on gère les périodes de dev et finalement la le pré-cadrage, bah on l'a passé donc on y reviendra dès qu'on va être capable de refaire des nouveaux, dès qu'on va réattaquer des nouveaux sujets. Pour moi, là faut peut-être se focuser sur. Comment maintenant on déroule?

00:48:48 Speaker 1
Maintenant qu'on a un cadrage, on n'a pas de validation formelle effectivement, quel temps on se donne, quel quels objectifs on se donne, qu'est ce qu'on, qu'est-ce qu'on fait? Et plutôt cadrer la phase de dev plutôt que de se se redire on part à posteriori, on se dit on cadre la phase de workshop alors que finalement on l'a passée.

00:49:05 Speaker 4
Ouais, en gros, tu devrais mettre ton truc là de cadrage avant, ça c'était fait un peu dans le passé, mais c'est avant connector identification.

00:49:16 Speaker 3
Voilà, pour TPRM et H et Monitoring, on les a commencé enfin il y a pas très longtemps quand même, non?

00:49:22 Speaker 1
Bah il y a 2 3 semaines, enfin sur TPRM, je pense qu'on a commencé. Ouais, il y a ça va faire quasiment un mois, sur un client monitoring, pareil,3 semaines, 4 semaines. Après, t'as eu plus de délais parce qu'on les a abandonné, parce que du coup il y a eu d'autres sujets qui sont venus entre-temps, donc on les a pas rebougés. Mais tu vois, je pense qu'il y a vraiment ces 2 phases-là, c'est à dire qu'il y a le pré-cadrage qu'il faut qu'on dise comment on fait les workshops. Quel format, comment on les fait, qui est capable de les faire, quel est les outils nécessaires?? Tu vois, aujourd'hui, il y a que moi qui peut faire du transcript, comment demain on travaille sur les sujets de transcript de tout ça et comment on met à dispo le ce premier proto et compagnie.

00:50:01 Speaker 1
Et là, on est dans une phase plus réalisation qu'il faut qui elle du coup a déjà pas mal d'inconnues. Donc tu vois, on va falloir qu'on s'en qu'on voit tout de suite. Déjà parce que vu qu'on a des objectifs court terme sur l'implémentation.

00:50:12 Speaker 1
Tu vois, quelque part, c'est là la priorité, c'est que on se focus sur l'implémentation et si on a le temps, bah effectivement, après on pourra revenir un peu plus en détail sur la partie en amont ou ce genre de choses.

00:50:25 Speaker 3
Je pense aussi que je partais des 6 semaines qu'on avait qu'on avait là du 4 novembre et je n'étais pas encore dans la phase de prototypage, donc c'était pour ça que je j'avais commencé le planning maintenant.

00:50:41 Speaker 3
Et dans je pense que si on va commencer à jouer à nos use cases, on va, on va commencer le prototypage et les des connecteurs, et cetera, en même temps. au moins.

00:50:48 Speaker 1
Oui, c'est ça. Et du coup, quelque part, c'est plus, c'est plus là en disant bon, bah OK, même si c'est pas complètement fini, fignoler, disons qu'on est plutôt sur la fin et c'est que c'est maintenant. Voilà comment comment on veut s'organiser pour que du coup on puisse développer ces trucs-là efficacement.

00:51:03 Speaker 3
Voilà, donc pourquoi on a encore des sur le type, donc là je vais essayer donc aller 2 cette semaine.

00:51:11 Speaker 1
Oui, oui, c'est ça, il faut qu'on et il faut que chacun liste toutes ces questions-là aujourd'hui. Du coup, on faudra qu'on fasse le tri. Tu vois, c'est ce qu'on a dit tout à l'heure, et qu'est-ce qui est du domaine de l'environnement, qu'est-ce qui est du domaine des librairies, qu'est-ce qui est du domaine du use case?? Qu'on regarde un petit peu qu'est-ce qui est des domaines qu'il faut revoir avec les end-users pour qu'on se dise OK, là il faut Ben en fait finalement, on voit qu'il faut redemander aux end-users plutôt là et qu'on en qu'on en tire une méthodologie.

00:51:41 Speaker 3
Ok, si enfin ça vous va de rester sur le format qu'à la salle actuellement?

00:51:45 Speaker 1
Ouais, de toute façon, on reste sur le format et puis si ça a besoin de l'adapter, on l'adaptera. Si c'est bon format, on le garde. Tu vois, il y a pas de faut commencer par un truc.

00:52:05 Speaker 3
Que Ouais, l'application.

00:52:11 Speaker 1
Ouais, vas-y.

00:52:13 Speaker 1
Non non parce que je disais parce que là du coup t'as le oui non c'est bon parce que t'as bien le use case dev. Effectivement, moi je vais partir sans la partie connector. Du coup, pendant ce temps-là, on peut parce que du coup on peut-on n'est pas obligé de on peut-on peut avoir une implémentation qui est directe sans connecteur. Ça veut dire que du coup on n'est pas obligé de tout passer en librairie si on n'a pas passé par exemple la capacité à le passer en librairie. Et du coup, on peut se le prévoir si effectivement on a la capacité à faire derrière. Il y a effectivement du usecase dev et du connector dev. Du coup, en connector dev,

00:52:43 Speaker 1
Bah faut peut être à chaque fois qu'on a un connecteur se dire ce qu'on se passe une demi-heure pour se dire Bah OK, qu'est ce qu'on tant qu'à se mettre sur le connecteur, est-ce que du coup qu'est ce qu'on veut y mettre dedans dans sa première version? est-ce que tu vois, est ce qu'on fait juste un truc dédié à au use case? Est Ce qu'on fait un connecteur un peu plus chiadé? Parce que du coup, on sait que derrière on va en avoir besoin très vite sur d'autres use cases.

00:53:08 Speaker 1
Oui, tout à fait. Ouais c'est oui, c'est oui, bah c'est ça, c'est toutes ces questions-là qui vont être là-dedans et qui de sur lequel vont découler le connecteur Development,

00:53:16 Speaker 3
Enfin tester l'application avec les données réelles, et cetera, le CSO et tout. Ouais, peut-être que c'est un peu long,

00:53:36 Speaker 1
Non?? Parce que du coup, c'est faut je te dis, il faut un peu de délai pour que ça étend un peu de reposer et de ouais, c'est exactement donc qu'on va devoir force fort.

00:53:45 Speaker 3
On là où on va devoir être attentif,

00:53:47 Speaker 1
C'est qu'on va devoir cadencer de plein plein de meetings pour forcer les gens à exactement voilà, avoir les avoir le bon réflexe et leur dire voilà, si vous voulez qu'on avance, bah la semaine prochaine, faut que vous ayez fait ça, vous avez fait ça. Si vous avez pas fait, bah effectivement,

00:53:59 Speaker 3
Hop, stand-by, on passe sur autre chose et en quelque chose qu'on regarde où on prend un peu plus rien. Enfin, je sais que ça fait rigide, et cetera, mais pour que nous, on ait le temps de bah de je sais pas de faire du ménage,.

00:54:20 Speaker 3
Sachant que en parallèle, on va toujours être dérangé par les obusqués qu'on aura.

00:54:25 Speaker 1
Oui, oui, tout à fait. Et puis et puis plus la prod, le machin, il y aura toujours oui,

00:54:29 Speaker 3
Oui, 10 jours, c'est peut-être en fait 3 jours effectifs quoi.

00:54:32 Speaker 1
Oui, à chaque fois, non non, tout à fait.

00:54:34 Speaker 3
Enfin, faut voir que les trucs en parallèle et je pense que ouais, enfin ça va être important.

00:54:38 Speaker 3
Donc cette espèce de functional free, quoi, en disant ou development free.

00:54:41 Speaker 1
Ouais, mais c'est ça. Et puis du coup, et comme ça va nous permettre voilà d'avoir un truc de bout en bout, de dire voilà un use case, on est capable de le sortir en tant de temps. Et quelque part, demain, on doit voir comment on est capable de l'accélérer parce que plus on aura de connecteurs, plus du coup finalement le use case dev va arriver vite, plus on va avoir d'entraînement et que les gens vont être onboarder et les workshops vont être aussi de plus en plus efficaces. Donc il va falloir qu'on parte sur une première durée qui va sur lequel on va voir, qu'on va devoir tracer et dire bah voilà, aujourd'hui, on sort en use case dans 6 semaines, demain en 5 semaines, après-demain en 3 semaines.

00:55:13 Speaker 3
Ouais, typiquement,

00:55:15 Speaker 3
Là si on regarde pour ACH monitoring et pour TPA. Scope, est-ce que il y a encore besoin de faire un meeting connecteur identification ou globalement on écoute,

00:55:26 Speaker 3
Vous pensez?

00:55:27 Speaker 1
Bah aujourd'hui, moi je dirais que ça vaut le coup de s'en faire un une demi-heure juste pour être sûr et de se dire voilà, on qu'est-ce qu'on met, tu vois à minima, qu'est-ce qu'on met dans, tu vois, j'ai besoin de charger un fichier Excel. Est-ce que du coup on a la capacité de faire ça? Est-ce que du coup tu vois ce qu'on disait tout à l'heure, est-ce qu'on fait un niveau d'interception au-dessus de c'est un Excel ou c'est un autre type de fichier ou compagnie? Est-ce que du coup je l'embarque pas directement? C'est à dire que directement dans mon code c'est moi qui lis l'Excel et puis terminé,

00:55:53 Speaker 1
Tu vois comme ça au moins ça permet de se de se dire très efficacement OK, qu'est-ce qu'on fait? Ou est-ce que du coup plutôt on le met au backlog plus tard? Parce que du coup, quand on le fait, on voudrait le faire avec ci, ça, et comme ça tu on commence à mettre un petit peu plus de d'informations sur chaque connecteur.

00:56:07 Speaker 3
OK, je pense que du coup on a un point. J'avais déjà commencé à.

00:56:16 Speaker 3
Moi du côté, je peux être et tout, mais donc nous, on va faire un point sur la partie analyse IA de la partie backend du TPR.

00:56:25 Speaker 1
Ah oui, alors et là c'est effectivement de l'analyse métier. Là, on parle pas de la partie métier, de ce que tu veux mettre ou de la partie technique.

00:56:33 Speaker 3
Non, la partie la partie technique, parce que du coup c'est toi qui va développer et bah toutes les règles. Enfin, il y a les bons patterns, les manières de ce qu'on peut faire nous chez Siabi, et cetera. Tu en avais parlé que il fallait qu'on s'en discute pour que. que tu puisses demander à la, enfin quand tu codes avec Claude le TPRB Hoscope, qui parte dans la bonne manière à l'analyse. Si tu vois, on s'est parlé de ça pour le TPRB Hoscope, c'est parce que les contrats c'est complexe, ça va être plusieurs contrats, il doit y avoir plusieurs sujets et tout. Et donc nous faut que encore sur TPRB Hoscope,

00:57:04 Speaker 3
On se fasse un petit point peut-être aujourd'hui dans la prévision.

00:57:07 Speaker 1
Oui oui bah non mais ça oui et ça et ça du coup ça pour moi ça rentre ça rentre bien dans la partie use case dev.

00:57:15 Speaker 1
Pas tant le connecteur, parce que là du coup t'es t'es vraiment lié. Là pour moi, c'est plus ce que t'es ce que tu me dis là. Pour moi, en tout cas, ce que je vois, c'est la partie plus fonctionnelle que technique.

00:57:23 Speaker 1
Après, potentiellement, ça aura peut-être des incidences techniques, mais c'est surtout bien définir quels sont les éléments fonctionnels qu'on veut mettre là-dedans et comment après derrière ça va se goupiller, c'est à dire soit c'est fait dans le use case, soit c'est fait dans le connecteur,

00:57:35 Speaker 1
Non?

00:57:36 Speaker 3
Ouais, moi c'était toi qui avait développé cette partie, en tout cas bon, on va vraiment ça partir,

00:57:42 Speaker 3
Mais du coup plus pour que.

00:57:44 Speaker 3
C'est un sujet technique pour que toi, quand tu développes bien Claude, tu puisses partir dans une approche qui est plutôt enfin qui est dans une bonne approche.

00:57:52 Speaker 1
Bah ouais, bah plutôt vraiment à mais le parce que du coup, effectivement, tu vois, je suis on je j'avais pas forcément la même vision, donc faut tu vois, faut pas hésiter à se mettre des points même s'ils sont pas, tu vois, c'est pas des sujets qui arriveront dans tous les dans tous les use cases. donc c'est mais tu vois. Après, faut de la même manière qu'on est assez agile sur les cycles de dev et compagnie, faut pas hésiter à se mettre des points pour qu'on se cale sur ces sujets-là.

00:58:17 Speaker 1
Parce que toi tu as tu as commencé à voir tout type sur TPR agentscope sur TPR agentscope non mais je sur TPRM au global oui et du coup TPRM agentscope est une sous-partie donc oui voilà et mais parce que enfin je crois que tu as tu avais envoyé un envoyé un tu as pas qu'une mode fer ou de non non j'ai pas de pour l'instant j'ai pas de backette OK mais ça c'est pour ça qu'il faut qu'on regarde une fois qu'on a le tu vois c'est pour ça que c'est vraiment cette phase de.

00:58:42 Speaker 1
Une fois qu'on a validé le, on va dire, le prototype de manière globale.

00:58:48 Speaker 1
On est prêt à lancer le avant, juste avant de lancer l'implémentation, c'est quoi est-ce qu'on met dedans et compagnie, qui est-ce qu'on se répartie? Et ça, je pense que c'est systématiquement un point qu'on doit avoir pour regarder. Tiens, il y a des trucs à préparer, il y a des trucs, voilà comment on va le faire, voilà l'approche qu'on a. Est-ce que du coup c'est l'approche cible? Est-ce que du coup on tente un truc parce que on a besoin de voir avec des vraies données ce qu'on a donné,

00:59:09 Speaker 3
Ce genre de chose, parfois en fait le test commence aussi en parallèle du prototypage, non? Oui.

00:59:24 Speaker 3
OK, et peut-être toi, Kenza, là, dans l'équipe, c'est quoi le temps que tu auras à disposition?? C'est quoi les choses que t'auras pour que? Bah voilà, on puisse on puisse bien avancer.

00:59:41 Speaker 1
Eh bah ça, du coup, bientôt tu devrais avoir pas mal de temps.

00:59:44 Speaker 1
Donc ce qui va être pas mal, c'est qu'effectivement il y a quand même une notion d'analyse aussi des données et de spec.

00:59:51 Speaker 1
Qui qu'il va falloir reprendre justement, peut-être formaliser. Tu vois ce qu'on ce que j'avais mis dans le dans l'i. hub, les requirements, bah faut peut-être repasser dessus, faut y a un travail.

00:59:59 Speaker 1
Est-ce que est-ce qui revient à ce que tu disais, ce qui est de dire bah qu'est-ce qu'on fiche comme contenu fonctionnel dans ce qu'on développe?

01:00:06 Speaker 1
Et y a peut-être une formalisation qu'il va falloir faire ou un travail de gérer avec les PO ces trucs-là pour qu'on les développe et quelque part que nous ça nous tombe comme dans un Jira avec une user story pour s'assurer que tout répond bien. que.

01:00:19 Speaker 4
C'est ça en fait. Moi, je suis passée sur les démos de l'IA, notamment pour tous, tu vois la maquette Be Smart, et je me suis rendu compte qu'il y a beaucoup de complexité dans les pages. OK, ils fonctionnent, ils sont bien, mais peut-être quelques petites réorganisations.

01:00:32 Speaker 1
Il faut que ça soit utile avec les PO, donc faut que ça soit utile pour toi, pour faire le est-ce que j'ai les données, du coup les données que je vais chercher, est-ce que du coup elles sont bien aujourd'hui?? Si on dit on sait que c'est dans Opale, ceci, cela, mais après pour d'autres cas, pour TPRM, il y a des 12 sources différentes. Où sont les sources? Il y a un travail à faire avec Benoît,

01:00:49 Speaker 4
C'est un travail avec Benoît, mais aussi par exemple l'histoire de dire à Vanessa ou Julie de voir la maquette auparavant. Pour moi, je pense je peux leur planifier un point pour regarder ensemble, les penser à regarder ensemble et juste recueillir le premier, leur premier retour. Mais même moi, le voir en amont et avoir quelques questions, ça peut être ils vont pas aimer et aller leur dire ça te va comme ça. Enfin voilà. Guider un peu, ouais, plutôt de PPO ouais,

01:01:14 Speaker 1
De Proxy PO ouais parce que j'ai pas moi,

01:01:17 Speaker 4
Il y a Damien qui a refusé de me donner la machine, enfin la LDE, c'est ça?

01:01:21 Speaker 1
Ouais, pour l'instant oui ça on va regarder ça. Pour l'instant on a dit on a dit que oui c'est alors c'est pas Damien qui a refusé, on a dit que pour l'instant c'était pas nécessaire, pareil pour moi, oui mais du coup la formation oui parce que Marc il m'a dit oui mais Damien il a refusé que t'es une LDE. Non c'est on a décidé, on a décidé avec Damien que pour l'instant on avait on avait pas besoin de LDE. Dans le découpage actuel, si demain on décide que pareil,

01:01:43 Speaker 4
Tu vois, c'est des trucs qui sont qu'on peut voir.

01:01:47 Speaker 1
Tu vois, tu peut-être que finalement tu as pas besoin de LDM, mais tu as peut-être besoin d'outils customs qu'on a besoin de faire. Tu vois, de la manière qu'on fait en monitoring, tu vois d'avoir un petit espèce de petit Jira ou de Kanban ou de trucs où tu as tes requirements, tous tes trucs pour faire tester ou pour onboarder les gens,

01:02:04 Speaker 1
C'est peut-être ça qu'il faut regarder.

01:02:06 Speaker 4
Ouais, par exemple, Marc il m'a demandé de voir avec toi Baptiste pour tout ce qui est de tester le code avec de l'i. a. Mais enfin voilà, vu que j'ai pas trop de vues dessus,

01:02:16 Speaker 4
Ouais, c'est un peu compliqué de tester là-dessus.

01:02:19 Speaker 4
OK, en gros,

01:02:20 Speaker 3
C'est cool, là je vois que les 12h00, c'est quoi une next step? Est-ce que toi tu pourras me partager, Bruno, les le? Les transcripts, ouais, je pense qu'il faut qu'on arrive à se peut-être juste 15 min 20 min pour parce que là on a dit plein de choses, remettre un peu le truc au plat et que on se répartisse maintenant du coup vraiment les next step sur ouais exactement, c'est cool et qu'on puisse se lancer en mode action.

01:02:40 Speaker 4
Tu peux nous mettre les transcripts quelque part dans l'IAE parce que quand il met l'aspect, il dit d'après ce qui ce qui a été dit dans oui on l'a ils sont alors sinon ils sont dans le pire,

01:02:49 Speaker 1
Ils sont dans mode dans Bitbecket aussi. Maintenant, je vais commencer à les rajouter, mais normalement sur l'IA.

01:02:56 Speaker 1
Mais ça, ouais, il va falloir qu'on commence à organiser, qu'on se mette les meetings de revue, soit d'organisation entre nous, soit de use case machin dans le bon timing et qu'au fur et à mesure on regarde, on ajuste. Voilà, là c'est pas grave si c'est pas target pour l'instant, on regarde et on se dit bon bah là ça c'est utile, ça on aurait dû faire plus tôt, ça on aurait dû faire plus tard et faut qu'on garde ce créneau de se dire bah du coup, est-ce que c'était bien ou est-ce que du coup on aurait pu le faire mieux?

01:03:22 Speaker 1
Mais je est-ce que je regarde pour un point D cet après-midi ou c'est plutôt Ah bah alors cet après-midi, moi je sais le seul problème c'est que du coup on doit récupérer nos macs avec Damien, donc je sais pas à quelle heure j'aurai fini, mais tu vois pareil, vu que c'est 1/4 d'heure 20 min, moi si je te ping et je te dis dès que je suis dispo, on se fait ce point-là.

01:03:37 Speaker 3
Ouais, OK, comme ça on enfin on est tous on est sûr de prioriser les bonnes choses.

01:03:43 Speaker 1
Oui, et moi je te dis dès que je suis dispo.

01:03:46 Speaker 3
Ouais, et toi pour c'est de quoi à quoi ton point mac? Parce que faut qu'on se fasse un petit point aussi du coup.

01:03:52 Speaker 1
C'est 14h30 16 h je crois la théorie.

01:03:54 Speaker 1
OK bon bah top mais je te dis dès que dès que je suis dispo je te je te ping et comme ça on enchaîne pareil ce aujourd'hui, je partirai pas forcément super tard mais sinon dès demain matin on peut enchaîner là-dessus à la première heure.

01:04:11 Speaker 3
OK nickel 20 et ben je veux bien transcrit aussi.

01:04:13 Speaker 1
Ouais comme ça je vous prépare ça.

01:04:17 Speaker 1
Merci à toi. Salut, hésite pas si tu as besoin quoi que ce soit.

01:04:23 Speaker 4
Ciao. Eh ben, c'est 12h00.
```
