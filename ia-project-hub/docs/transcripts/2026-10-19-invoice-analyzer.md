# Invoice Analyzer : atelier

Transcription brute, collée par Bruno le 19/10/2026 (lundi matin). Locuteurs non nommés par l'outil.

```
00:00:15 Speaker 1
Bonjour. Bonjour. Hello, hello.

00:00:25 Speaker 2
Dans le microphone là-haut.

00:00:27 Speaker 1
Excusez-moi 2 secondes.

00:00:33 Speaker 3
Bonjour. Est-ce que vous m'entendez?

00:00:35 Speaker 1
Ouais, ça y est, c'est bon.

00:00:42 Speaker 1
Il a perdu patience.

00:00:54 Speaker 2
J'allais te dire que tu nous fais signe quand tu le vois, mais non.

00:01:02 Speaker 2
Damien, tu me fais signe quand tu es là ?

00:01:05 Speaker 1
Sinon, on peut commencer. Je sais pas si on a déjà tout vu Invoice Analyzer là.

00:01:11 Speaker 1
Ouais, parce que moi je pense que c'est un Invoice Analyzer, c'est un rattrapage pour moi notamment ou un truc comme ça.

00:01:16 Speaker 2
Ou Ah, c'est plus qu'un rattrapage, c'est pour toi, il faut que tu saches ce qu'il en est. En gros, Damien,

00:01:23 Speaker 4
Mais Baptiste, tu peux peut-être présenter.

00:01:26 Speaker 1
Oui, c'est ça, parce que si Damien est juste sur l'invoice, autant que je fasse d'abord un petit récap rapide histoire que je voie où on en est.

00:01:34 Speaker 4
Tu vois déjà tout le.

00:01:38 Speaker 4
Toutes.

00:01:40 Speaker 1
C'est lundi matin, on y va doucement.

00:01:52 Speaker 3
Est-ce que tu vois bien mon écran ? Oui.

00:01:58 Speaker 3
Pour te recontextualiser sur le but de Inbox Analyzer,

00:02:03 Speaker 3
Aujourd'hui, d'un point de vue réglementation, on a besoin d'avoir une vision claire de nos fournisseurs IT.

00:02:09 Speaker 3
Tu vois tous nos fournisseurs qui nous fournissent des services ou des prestations.

00:02:14 Speaker 3
Et si c'était posé à l'époque, donc il y a tout le réglementation régulateur interne BNP et également la BCE avec toutes les règles de droit, et cetera. Oui, c'était posé la question de comment on connaît l'exhaustivité de tous nos fournisseurs. Et a priori, si on paye ses fournisseurs, c'est qu'ils nous fournissent quelque chose. Et donc il avait été convenu de se dire par les factures, dans ces factures, on va identifier nos fournisseurs et comme ça on aura une vision.

00:02:42 Speaker 4
On n'a pas de référentiel clair de nos fournisseurs. Si on prend sur ce qu'on a fait sur TPRM,

00:02:49 Speaker 1
Finalement, si on a fait le même, on est parti des contrats. Si on a un contrat avec un fournisseur, c'est que le fournisseur est là. C'est ça.

00:03:00 Speaker 4
Alors que si on prend les 2,

00:03:02 Speaker 1
Normalement, on est censé avoir soit des contrats où il y a jamais de facture, donc on sait que le contrat finalement est pas bon, peut-être terminé ou ce genre de choses. Et si on a une facture où il y a pas de contrat, ça veut dire qu'il manque un truc. Donc c'est un peu les 2 qui sont à rapprocher pour essayer de construire ce provider.

00:03:20 Speaker 3
Oui c'est ça.

00:03:32 Speaker 1
Non, on parle vraiment des factures, mais là, il y a pas d'analyse des factures parce que je sais qu'à un moment donné on parlait de rapprocher les factures aussi avec les purchase orders et compagnie. Non, ça c'est pas uniquement on regarde les factures,

00:03:43 Speaker 4
On regarde qui c'est quoi nous facture et on regarde quel est le statut, on regarde ouais ils nous lisent déjà tout ça, tous les providers ils nous analysent pour voir si c'est un reseller ou si c'est le vrai truc. Donc en fonction il regarde le fournisseur et regarde ce qu'on achète et en fonction de ce qu'on achète. Il voit si c'est lui qui le fournit ou pas, je sais pas, il voilà, il connaît Internet, il connaît tous les produits, il sait si c'est lui qui le fournit. Sinon, il nous dit c'est un reseller,

00:04:10 Speaker 4
Il nous met le nom du vrai fournisseur.

00:04:12 Speaker 5
Nous, comme ça,

00:04:13 Speaker 4
On a l'exhaustivité de nos fournisseurs en fonction. Donc si on a 10 factures, il nous met qu'une ligne avec la même chose et ça c'est la première étape, donc on revoit tout ça. Après, effectivement, il y avait une 2e étape qui est de dire

00:04:29 Speaker 4
Je compare cette liste de fournisseurs de ce produit avec ma MS liste pour voir si je l'avais déjà analysé ou si je l'ai bien dans mon scope. Si je l'ai pas dans mon scope, il va me sortir la liste des fournisseurs que j'ai pas dans mon scope et à revoir quoi.

00:04:45 Speaker 4
Voilà un peu le but du le but du projet et du coup,

00:04:49 Speaker 1
Le processus métier qui a été fait, c'est quoi ? C'est on prend une analyse One shot de tout le stock pour commencer et après on vient scanner en automatique tout les trucs, non ?

00:04:58 Speaker 4
Pour l'instant, une fois par an. Une fois par an, là on avait prévu de le faire en 2027 pour toutes les factures de 2026.

00:05:05 Speaker 1
Mais pourquoi les factures, elles sont où ? C'est quoi ?

00:05:09 Speaker 4
Ah voilà, ça c'est un peu la difficulté. Aujourd'hui, les factures sont très dispersées dans des outils très diverses, donc on est obligé, ça prend un peu de temps, ça prend beaucoup de temps de demander les factures à toutes les régions. Tu vois, faut que tu demandes en ISPL pour Amer, faut que tu demandes à Apaac ou pour Apaac. Pour FR, c'est Romain, pour UK, c'est quelqu'un d'autre.

00:05:33 Speaker 4
Eux, ils ont à priori un outil qui s'appelle SAP, ils saisissent là-dessus, mais je sais pas si c'est le même SAP et je sais pas s'ils les saisissent de la même façon ou quoi. Parce que, par exemple, en Inde, ils ont aucune description de la facture, donc on sait pas quoi.

00:05:49 Speaker 1
Donc en gros, ce que on se dit, si on prend un écran, les gens qui sont en charge, qu'on a identifié, qui gèrent des factures, ils balancent leurs factures là-dedans, ça vient alimenter le truc et on va au fur et à mesure, on OK.

00:05:59 Speaker 4
Pour l'instant, dans le processus,

00:06:00 Speaker 3
Quand on parle des factures, c'est pas les factures PDF. Il y a déjà en général des personnes qui t'entendent,

00:06:08 Speaker 4
On t'entend.

00:06:09 Speaker 5
Là, quand on voit les factures,

00:06:18 Speaker 3
On parle de Excel avec les champs,

00:06:23 Speaker 4
Les champs qui sont.

00:06:25 Speaker 1
Ah mais c'est déjà un retraitement des factures, c'est à dire que c'est même pas les factures en tant que tel. C'est.

00:06:31 Speaker 1
C'est même pas du LLM quelque part, c'est que les datas sont déjà renseignées dans Excel et qu'on va les constater, on va les récupérer ces informations-là dans Excel. Ou est-ce que c'est quand même le Excel qui est rempli via LLM qui analyse des,

00:06:45 Speaker 4
C'est rempli à la main ?

00:06:48 Speaker 3
A priori, et donc là nous ce qu'on a besoin, c'est qu'on a un tel qui m'a vendu ce produit, est-ce que déjà ce produit est dans mon scope? Est-ce que.

00:06:59 Speaker 3
Intel, c'est le vrai, c'est lui qui l'a créé, vendu. Ou alors, est-ce que c'est juste comme par exemple Amazon ou Apple qui vendent des produits ? Et ça, on utilise l'intelligence de l'IA pour pouvoir processer toutes ces lignes assez rapidement. Parce que pour te représenter, l'ensemble de toutes les factures, si on prend toutes les plaques, c'est entre 30 et 50 par an.

00:07:23 Speaker 3
Avant, c'était fait manuellement par les humains.

00:07:26 Speaker 3
Et pourquoi on se plonge pas aujourd'hui,

00:07:30 Speaker 1
Même si on est effectivement dans plein d'endroits aujourd'hui, pourquoi on va pas se plugger sur le mec qui a mis SPL, il doit stocker ça sur un SharePoint, sur un truc où il y a toutes les factures. Pourquoi c'est pas nous qui allons extraire ces données ?

00:07:44 Speaker 4
Les factures, je pense qu'il les upload dans la SAP, ils les mettent pas dans un.

00:07:47 Speaker 1
Ah c'est ça, il y a que dans SAP où on a les factures.

00:07:50 Speaker 4
Ouais, je sais pas, c'est quel outil en UK, effectivement, il nous a donné un outil pour aller télécharger une par une les factures si on voulait avoir le détail,

00:07:58 Speaker 5
Parce que des fois la ligne elle est pas.

00:08:02 Speaker 4
Ouais, ça c'est l'outil qui c'est l'outil qui fait les PDF à partir des je sais pas à partir des mails, mais bon, il y a un outil, voilà. On peut aller télécharger les factures, mais bon, c'est une par une quoi.

00:08:12 Speaker 1
C'est pas oui ça parce que en vrai même le vrai business process, c'est d'avoir au fur et à mesure qu'on ait des factures qui tombent, de s'assurer qu'effectivement ces factures-là sont bien liées à un fournisseur ou un reseller qui est bien onboardé.

00:08:24 Speaker 4
Tu vois, c'est là où c'est lié, c'est que la finance, c'est ce qu'ils font, c'est que l'équipe, c'est ça,

00:08:29 Speaker 1
Ils le font pas une fois par an, ils sont obligés de le faire,

00:08:31 Speaker 4
Ils le font au fil de l'eau pour rapprocher avec le tu vois. Enfin, c'est vrai qu'il faut avoir tous ces écosystèmes qui soient liés parce que c'est vrai que dès qu'on reçoit une facture. Eux, ils doivent le rapprocher à un fournisseur, qui est le fournisseur. On doit le rapprocher à un TPRM ou un truc comme ça exactement.

00:08:48 Speaker 1
Et après, il faudrait que tout ça soit lié.

00:08:51 Speaker 4
À la fin, c'est lié. Encore une fois, c'est des petits bouts qu'on fait un peu.

00:08:56 Speaker 4
Oui, c'est ça se parade, mais à la fin, comme on dit, si tu es office, on doit avoir tous ces écosystèmes.

00:09:02 Speaker 1
Oui, parce que quand on fait l'analyse, effectivement, on doit faire tout ça en même temps. C'est à dire que doit y avoir le rapprochement du Purchase d'un côté et le l'onboarding du vendor, voir d'autres choses effectivement si s'il y a. Mais c'est plus clair en tout cas.

00:09:19 Speaker 3
Ce qu'il faut savoir, c'est que ces fichiers sont donc il y a différentes personnes dans les différentes régions.

00:09:26 Speaker 3
Qui sont en tout cas nos points de contact pour nous les fournir. Mais ces fichiers sont des points communs, des cadres communs, mais pas tous au même format. Et donc voilà, l'un des challenges, c'est de réussir à analyser ces Excel qui ont des champs communs, mais pas forcément nommés de la même manière, pas forcément construits.

00:09:44 Speaker 1
Et ça, juste une question un peu à part, avec LLM, tu as essayé de voir si LLM nativement arrivait un peu à réconcilier ces formats de fichiers différents pour les aligner ou pas ? Ou si cette capacité existe,

00:09:57 Speaker 3
Pour l'instant, on ne les réconcilie pas dans le sens où on ne va pas les reconstruire pour qu'ils soient tous construits de la même manière. Par contre, ce qu'on fait, c'est que pour notre analyse, on a besoin de champ bien précis et avec le LM, on les identifie dans chaque fichier et ensuite on produit notre analyse.

00:10:13 Speaker 1
Oui, donc tu le fais déjà. Ouais, quelque part tu le fais, c'est bon,

00:10:18 Speaker 4
C'est la première étape.

00:10:21 Speaker 1
Et donc après, ça te sort une fois que tu charges, ça va te sortir. Tout est vas-y, fais la démo.

00:10:31 Speaker 3
Donc ça c'est juste une manette qu'on a fait pour travailler des visuels, mais c'est pas fonctionnel. Donc là, on a enfin disons que dans le process, ici je clique, je vais poser mon fichier. Là, on vient choisir la feuille de notre fichier Excel, on veut parce que on va avoir des fichiers de plusieurs, sélectionner notre feuille, là il y a l'IA qui fait la détection automatique des colonnes.

00:10:50 Speaker 3
Toute analyse se passe sur ces colonnes, bah on demande quand même à un humain de valider derrière que effectivement la colonne qu'on voulait identifier c'est bien que tu avec un texte, si c'est pas la bonne, elle peut venir changer.

00:11:00 Speaker 5
On lance notre analyse.

00:11:03 Speaker 3
Là, on a donc l'IA qui va traiter, et cetera, produire son compte-rendu. Et là, on arrive sur une vue, alors il y a beaucoup de choses, mais sur une vue aujourd'hui avec quelques KPI, les informations. Et ce qu'on t'a pas encore dit, c'est que vu qu'on fait analyser les factures par l'IA,

00:11:18 Speaker 3
Ce qui se passe, c'est qu'on a pour que cette analyse par l'IA soit juste et un retour de confiance. Et on lui demande de venir, pour chaque analyse, chaque jugement qu'elle produit, pour chaque facture, se donner un score de confiance entre 0 et 1.

00:11:31 Speaker 3
Et nous, derrière, ça va nous servir à venir reviewer avec un humain des factures qui ont des scores bas, parce que l'IA peut nous avoir suffisamment pour classer et ça va être une bêtise pour que les humains sachent sur quelle ligne ils doivent prioritairement vérifier la réponse de l'IA.

00:11:47 Speaker 3
Nous, si on a une mauvaise classification, le médias dit c'est pas dans le scope ou c'est dans le scope, et cetera. On va voir à la fin notre liste qui est contaminée et des fournisseurs qu'on voulait pas avoir qui seront affichés.

00:11:59 Speaker 1
et donc là voilà, là tu donc là tu vois, t'as tes tu vois,

00:12:04 Speaker 4
T'as ton threshold là qui dit 70%, c'est mon taux minimum pour dire que c'est bon. Donc là il te dit bon, t'as l'overview, il te dit combien il y a de factures à analyser qui sont en dessous de ce threshold.

00:12:16 Speaker 4
Combien après il y a un 2e analyste et les supérieurs. Il peut trouver que c'est bizarre qu'un supérieur ait qu'une facture, donc il te les met aussi en exergue pour dire attention, celui-là c'est bizarre, à identifier il a qu'une facture ou 2 quoi.

00:12:32 Speaker 4
Donc là, t'es il est demandé une fois que tu as fait l'analyse de passer sur toutes les listes et de corriger si nécessaire.

00:12:42 Speaker 1
Et donc là, tu corriges et après ça veut dire que ça vient alimenter le nouveau référentiel de provider, c'est ça?

00:12:51 Speaker 4
Non, là ça vient pas alimenter un nouveau référentiel de provider,

00:12:54 Speaker 4
Ça te met ta liste de provider et aujourd'hui, là ça s'arrête ici. Normalement, ça va comparer avec ta liste actuelle de provider.

00:13:04 Speaker 4
Pour te dire, attention, tout cela je les ai pas retrouvé dans ton référentiel.

00:13:08 Speaker 1
Mais quelque part finalement ça devient le référentiel. Parce que si on dit qu'un provider est provider uniquement s'il facture,

00:13:15 Speaker 1
Là quelque part, si tu les valides une fois que tu les as reviewé et que tu as dit oui, ça c'est bon, celui il existe et compagnie, c'est cet endroit-là qui devient un peu ton référentiel.

00:13:22 Speaker 4
Faut que tu veux créer des nouvelles lignes dans mon référentiel pour dire tout le référentiel et après ça l'air moi d'aller chercher le TPRM parce qu'il y en a un.

00:13:34 Speaker 1
Mais ça quelque part, c'est là où ça doit peut-être être intégré complètement dans la partie provider de ce qu'on avait maquetté avec le TPRM, c'est qu'en fait on a un référentiel qui doit exister,

00:13:47 Speaker 1
Qui a des choses validées, soit parce que du coup pareil il y a le contrat et donc on l'a validé. Parce que finalement ce que tu dis c'est que même s'il y a un contrat, il est pas forcément provider actif. Donc on doit avoir du coup s'il y a un provider, il est forcément provider parce qu'il a été provider un jour parce qu'on a eu un contrat. Par contre, on sait pas s'il est actif ou pas. Pour dire s'il est actif, on sait qu'il y a une facture. Donc là, du coup, si on a contrat plus facture, on sait qu'il est actif, il y a pas de débat. Mais sinon, ça veut dire que bah là ça devient en fait un sous-élément qui permet de rafraîchir en fait finalement le ton référentiel.

00:14:18 Speaker 3
Ouais, pour moi on peut avoir des contrats actifs mais sur lesquels on est pas facturé tout à fait.

00:14:24 Speaker 1
Non non, mais il y a plusieurs vues, c'est à dire que effectivement on peut avoir le contrat actif ou pas, mais c'est tous ces éléments là qui nécessiteront à la fin revue.

00:14:32 Speaker 1
Parce que effectivement un contrat qui est actif, qui court, mais sur lequel on n'a pas de facture, bah c'est peut-être c'est possible. Et donc dans ce cas-là, bah là c'est effectivement les GOC rock lock qui doivent dire bah que là ce provider là est bien actif, on le maintient, il y a pas de facture ou pas. Par contre, effectivement, on doit avoir un certain nombre de et ce qu'on a pas aujourd'hui dans le référentiel provider, c'est tous les providers qu'il faut rechecker, soit pas de contrat, soit facture, soit triple reseller et du coup on arrive pas à signer correctement au bon provider. Pour que du coup Bah tu puisses avoir ce référentiel qui soit partagé par tout le monde et quelque part c'est là où tu et là t'as et du coup tu te retrouves avec un vrai référentiel de provider TPRM avec leur vrai statut.

00:15:08 Speaker 1
Si par exemple il y a une facture, pas de contrat, toi tu dois pouvoir éditer. Je rattache le contrat.

00:15:13 Speaker 1
Quand tu rattaches le contrat, ça va chercher automatiquement via une analyse du contrat tous les éléments pour le remplir.

00:15:18 Speaker 4
Ouais c'est ça.

00:15:21 Speaker 4
Là, c'est un bout qui nous dit je reçois des factures.

00:15:26 Speaker 4
Mais encore une fois, ça peut être le cas compliqué, c'est que voilà, il voit que c'est un reseller, donc il te dit bon ton vrai truc c'est Cisco, mais tu l'as acheté par, je sais pas,

00:15:34 Speaker 4
Bitty.

00:15:35 Speaker 1
Et t'as bien les 2 dans le en tant que provider, le reseller est bien un provider et le sous-jacent il va être un provider.

00:15:43 Speaker 4
Non, le reseller, on s'en fout complètement. Voilà,

00:15:48 Speaker 4
On regarde que Cisco et après c'est là où il faut qu'on trouve un contrat avec Cisco qui existe.

00:15:54 Speaker 4
Peut-être que vous pensez que oui, mais pour les petits softwares qu'on achète, AG Grid ou les trucs comme ça, on a pas de contrat avec AG Grid pour l'instant.

00:16:04 Speaker 3
Donc ce qui se passe, c'est que le but c'est qu'on ait envie de pouvoir revenir un an après, 2 ans après, ou et cetera, sur les analyses qui ont été faites.

00:16:11 Speaker 3
Et on quand on fait notre review et ensuite on peut avoir une vue de nos analyses passées, dans un onglet analyse historique pour pouvoir en réouvrir certaines si on a envie d'aller.

00:16:24 Speaker 1
Quel est l'intérêt de voir, de revoir les analyses passées?

00:16:29 Speaker 3
En revoyant l'analyse passée, tu vois surtout la liste de supérieurs qui en a été sorti.

00:16:34 Speaker 3
Oui, dans le périmètre de l'application qui est pas relié à d'autres choses. C'est un endroit où on va par exemple stocker les analyses de Hamer, à Pac, et cetera. Et quelqu'un qui a un an après, deux ans après, de revenir dedans, il peut la télécharger et avoir accès aux informations.

00:16:49 Speaker 1
Oui, mais l'analyse finalement elle nous sert pas parce qu'on a besoin de savoir, c'est pour chaque provider qui a été validé ou invalidé, qu'est-ce qu'il l'a ramené dans le système? Donc à la limite, ça serait plutôt le détail du provider qui doit dire : Je suis arrivé ici parce que je suis sorti par l'analyse des contrats amer fournis à telle date, puis j'ai été reviewé par Benoît en telle date.

00:17:11 Speaker 1
Et donc ça, parce que l'analyse, finalement, c'est juste du data processing.

00:17:16 Speaker 2
Non, tu as également des reviews.

00:17:18 Speaker 2
Et ça te donne en même temps cet onglet là à 2 notions. La première, c'est de donner la preuve que l'analyse a été faite par LLM et qu'elle était les choix qui ont été faites par le programme et quels étaient les choix qui ont été faites à l'époque.

00:17:34 Speaker 1
Oui, mais la preuve tu la veux, tu la veux par provider. C'est pas de l'analyse, on va pas se reprendre.

00:17:38 Speaker 2
T'as des cas où LLM dit moi je ne considère pas qu'il est et toi en tant que oui,

00:17:44 Speaker 1
Mais c'est pour ça, c'est bien le contrat qui dit, le contrat, il va dire. Analyser une première fois, premier janvier en automatique par les analyseurs, proposition de trucs actifs. Benoît est arrivé dessus, il a dit non, c'est pas actif parce que du coup c'était une erreur, c'est une mauvaise analyse. C'est peut-être 6 mois après ré-analyser et compagnie, cette fois-ci tamponné comme actif par un. Mais c'est bien l'analyse finalement. Ce que dit Bruno,

00:18:06 Speaker 4
C'est que, effectivement, tout ça va alimenter déjà notre base fournisseur.

00:18:11 Speaker 4
Et c'est sur cette base fournisseur qu'il faut avoir l'historique de chaque fournisseur.

00:18:14 Speaker 1
Ça c'est la technique pour savoir si effectivement les si on veut,

00:18:19 Speaker 4
Si on veut dire comment l'améliorer.

00:18:21 Speaker 1
Personne n'a besoin d'analyser la facture ou d'avoir un historique de ce qui a été sorti au niveau de la facture.

00:18:27 Speaker 4
Non, la facture c'est sur un autre système,

00:18:29 Speaker 3
On n'est pas le référentiel des factures.

00:18:39 Speaker 3
Qui peuvent être les demandes du régulateur.

00:18:41 Speaker 1
Mais oui, c'est ce que je veux dire, c'est plutôt de l'audit technique qu'il faut avoir, mais c'est pas une fonctionnalité user finalement, c'est pour nous, pour s'assurer, pour améliorer l'analyse, pour avoir le détail de combien ça a processé, en combien de temps, avec quel contexte d'analyse,

00:18:55 Speaker 1
Contexte d'analyse qui va évoluer en fonction des c'est ce que je disais,

00:19:00 Speaker 2
Mais c'est oui, on a des cas où le score est très bas mais que l'analyste va dire non. Mais là je suis sûr que c'est bon. Donc il va dire OK, je valide cette ligne alors que le score est très bas et ça cet historique-là.

00:19:14 Speaker 1
Mais tu l'auras pas là parce que là c'est le score de l'analyse, c'est pas le score du contrat.

00:19:17 Speaker 2
Si c'est ça, là on peut rééditer tout et donc revoir tout ce qui est derrière.

00:19:22 Speaker 1
Là on regarde l'analyse en tant que batch d'analyse data, c'est-à-dire que ça est pour un admin, quelqu'un qui peut regarder ce qu'on doit avoir. C'est effectivement un onglet provider avec ce détail d'analyse. Ou à la limite être capable de sélectionner une période sur laquelle ces providers-là ont été mis à jour pour avoir effectivement les trucs. Mais l'analyse en tant que telle, c'est pas une fonctionnalité. Tu vois quel est le persona qui a besoin de regarder l'historique ?

00:19:48 Speaker 2
Lui, le persona qui a fait l'analyse,

00:19:52 Speaker 2
Il a besoin de pouvoir dire voilà, moi ce jour-là le programme me disait C'est ça à 0,1 et moi j'ai dit non, mais moi j'ai été faire mon travail,

00:20:01 Speaker 1
J'ai vérifié donc je suis sûr que ça il va pas reprendre toute l'analyse. Enfin il va pas faire ça.

00:20:06 Speaker 2
Par contre, quand il revient à l'année suivante,

00:20:08 Speaker 1
Il peut se dire, ah l'année dernière, qu'est-ce que j'avais. Il va regarder l'analyse encore une fois,

00:20:12 Speaker 1
Je suis complètement d'accord avec toi, c'est juste une question.

00:20:15 Speaker 1
Oui, mais du coup, le pivot

00:20:18 Speaker 1
Il va regarder le fournisseur et il va avoir l'historique, que ça soit qu'il y ait une analyse, pas d'analyse parce que ça se trouve tu peux aussi dans un référentiel comme ça, tu peux avant que ça ait tourné, si on fait ça qu'une fois par an, te dire que tiens Benoît, il sait qu'il y a ce provider qui va l'aborder dans TPRM et compagnie et que du coup il va le créer tout de suite. Donc il peut être créé à la main sans analyse. Ensuite, il peut avoir plusieurs analyses, il peut avoir plusieurs interventions manuelles et c'est ça qu'il faut. C'est cet historique là qui est intéressant. C'est pas l'historique du batch qui des fois on en prendra 3, des fois on prendra 10, des fois on prendra 150 parce que c'est ça.

00:20:48 Speaker 1
À la limite, c'est plus quelque part dans l'amélioration de notre capacité d'analyse et de se dire, peut-être, pour un admin, c'est de se dire sur ces trucs-là, j'ai généré 90 % au-dessus de mon seuil de validation,

00:21:01 Speaker 1
Demain je vais aller à 95%. Comment je l'améliore du coup c'est. En plus de l'amélioration du process, mais c'est pas une fonctionnalité business user.

00:21:11 Speaker 3
Il faut s'assurer que tu as une analyse en 24, une en 25, une sur que du coup le Microsoft soit exactement le même.

00:21:27 Speaker 1
Oui, mais ça c'est pareil. L'analyse aujourd'hui elle est annuelle, mais demain. On doit pouvoir être capable de d'être à la volée, le de se prendre toutes les factures qui tombent en temps réel même si on pousse le truc jusqu'au bout. Et en fait, du coup, t'as on a pas besoin d'analyse. Donc tout ça doit être un truc qui doit être processé en background directement via ton via ton contexte avec ton avec ton LLM. Et finalement, on s'en fiche que ça soit mensuel, truc machin, c'est aujourd'hui, ça sera que annuel parce que c'est très compliqué de récupérer les trucs demain si on se plug au au SAP.

00:21:58 Speaker 1
Eh bah ça se trouve, on peut les sortir tous les jours et du coup tous les jours on a de l'analyse. Donc finalement, ce truc-là il va juste nous servir à se dire Bah OK, si je fais 60% de matching automatique, eh bah ça veut dire qu'il faut que j'améliore mon process d'analyse. Très bien, mais du coup d'un point de vue user, il a juste plus de travail, mais c'est pas lui qui va forcément l'analyser et du coup ça nous on va s'en s'en servir. Mais effectivement, tu vois, c'est vraiment du data processing qui est pas un business case.

00:22:24 Speaker 3
La vue que tu veux c'est une vue en fonction du fournisseur, oui.

00:22:27 Speaker 1
Pour moi, c'est ça, c'est ça le ce qui doit sortir de là, c'est à dire que du coup c'est pas ton module, c'est pas un invoice analyzer. Ce qu'on veut faire c'est un référentiel de provider et un des moyens pour avoir ce référentiel de provider, c'est d'avoir une fonction qui les extrait, les te les propose via de l'invoice analysis, ce qui tu vois est un peu différent.

00:22:43 Speaker 4
Alors si je peux même aller plus loin, effectivement. Du coup, c'est là où ça peut faire sens, c'est que dans la réunion juste qu'on avait avant, là c'était de mettre ma mess list sur un outil. Du coup, lui, il peut directement voir si c'est lié à mes list, me proposer.

00:22:57 Speaker 4
Les liens qui vont bien entre ce provider, le produit et une ligne de ma liste, tu vois, pour dire ce que tu veux,

00:23:03 Speaker 1
C'est vraiment avoir un référentiel qui soit le plus à jour possible, le plus quali possible. Voilà, et il faut qu'il analyse les contrats, les invoices, peut-être pas.

00:23:10 Speaker 4
Tu dis mon point d'entrée, c'est le provider, je suis d'accord, mais il faut que j'ai aussi mon point d'entrée qui soit mon produit, que j'ai mon building bloc.

00:23:20 Speaker 1
Tu vois exactement, j'ai mon.

00:23:26 Speaker 1
C'était quoi mes fournisseurs avant et après je clique sur mon fournisseur et je vois et c'est là où du coup tu pivotes référentiel et tu vas pouvoir les pivoter et ça en fait c'est des sous fonctions qu'on va rajouter. Premier truc, c'est PMS manuel, très bien, maintenant on rajoute un module qui rajoute ça. Demain, si on se blogue Happywise, pareil, on peut faire une analyse et compagnie et on peut-être la relancer ou alors c'est pas un bouton parce que c'est l'ensemble automatique et donc dans ce cas-là tous les jours ça vient analyser mais du coup c'est peut-être en terme de. Vision de l'outil, ça change rien en fonction,

00:23:57 Speaker 1
C'est à dire que les fonctions sont exactement les mêmes, mais effectivement ça donne une autre lisibilité sur le l'utilisation de l'outil. Et finalement, le premier chose qu'on veut voir, c'est bah quelle est ma liste de provider?

00:24:08 Speaker 4
Et donc du coup là-dessus, ce qu'il a pas dit, c'est que quand quelqu'un corrige quelque chose, il faut que l'i. a s'en souvienne et que si elle retrouve la même facture, elle reprenne pas son analyse à elle.

00:24:19 Speaker 1
Mais ce qui a c'est ça et que du coup il va relire d'abord le référentiel.

00:24:22 Speaker 4
Voici l'historique, c'est un peu aussi ça.

00:24:24 Speaker 1
Le but de l'historique c'est aussi que l'IA se base sur cet historique pour en tout cas l'historique il faut le garder mais c'est à dire que du coup voilà c'est pas le c'est pas ça qui est en avant ça c'est pareil c'est un élément sous-jacent du procès d'analyse.

00:24:36 Speaker 2
Alors après le deuxième intérêt de cet onglet c'était que comme les phases sont longues on pouvait reprendre une phase plus tard.

00:24:45 Speaker 1
C'est à dire que on a l'avantage, mais ça reste de la gestion technique. On va dire de pour pouvoir faire de la persistance de données.

00:24:53 Speaker 2
Qui n'était pas sur un processus qui n'est pas finalisé.

00:24:55 Speaker 1
Ah non mais moi je suis enfin c'est ça. Moi je suis d'accord sur l'écran. Je dis juste que effectivement si on prend un persona, ça effectivement c'est un data admin machin qui va gérer les process, qui va les suivre, qui si il s'est planté, va pouvoir le relancer, va voir où ça en est.

00:25:08 Speaker 1
Machin va pouvoir customiser les règles si on dit que finalement le contexte pour le rock,

00:25:12 Speaker 4
Pour le régional, parce qu'il finit pas tout son analyse.

00:25:16 Speaker 1
Du coup, moi j'ai envie de te dire, tu as un bouton d'analyse qui dit dernière analyse, faites le temps sur 100% du scope ou pas. Sur le ROC finalement, t'as pas besoin d'aller regarder les logs de l'analyse, tu veux juste savoir si c'est fait ou pas fait. Ouais, c'est ça. Et c'est juste en disant voilà, il y a peut-être la partie UI qu'il faut peut-être reprendre et pour le goc,

00:25:34 Speaker 4
C'est vrai que si on plug les 2, si on plug ça et ou je sais pas quoi, là il peut aller encore plus loin pour dire ça. Voilà maintenant que tu as fait ton analyse. C'est ce que tu faisais aussi avant, c'est l'étape 2, c'est de te dire maintenant voici l'écart avec les lignes que tu as déjà. Est-ce que tu veux que je te crée ces nouveaux providers ou pas?

00:25:54 Speaker 1
C'est ça. Et toi tu coches machin, tu regardes les détails.

00:25:56 Speaker 4
Oui, ça, celui-là, et il me crée mes lignes avec un minimum d'informations.

00:26:00 Speaker 1
Qui me t'as ton référentiel, tant de provider créé ce mois-ci, ajouter, supprimer, tu cliques dessus, tu regardes là-dessus, tu regardes en dessous des providers quels sont les produits associés.

00:26:13 Speaker 1
Et là, tu as déjà ta première étape après tes building blocks qui se mettent en place.

00:26:20 Speaker 1
Clair.

00:26:25 Speaker 1
Et dans settings, c'est quoi? C'est la, on va avoir le LLM. Ouais, c'est la le paramétrage du LLM,

00:26:31 Speaker 5
C'est comment l'admin technique.

00:26:36 Speaker 1
Oui, c'est pas du contexte qu'on donne au LLM pour faire l'analyse et ok.

00:26:42 Speaker 2
Et ça, on ne le voit que sur les environnements de DEF et pas sur la prod,

00:26:48 Speaker 2
Parce que derrière c'est du paramétrage,

00:26:50 Speaker 4
C'est de l'ami technique. C'est peut-être l'avoir en prod, mais pour un ami technique,

00:26:54 Speaker 2
C'est très particulier. Oui, c'est ça.

00:26:56 Speaker 1
Ouais, mais finalement, effectivement, c'est le bon truc de toute façon dans le contexte, c'est de reprendre effectivement les précédentes analyses, le résultat des différents providers en disant voilà, là ça a été analysé, mais ça a été overridé par le GOC en tant qu'actif ou pas actif, ainsi de suite.

00:27:10 Speaker 1
Pour alimenter, c'est une autre source de contexte qu'il faut fournir au LLM en plus du prompt de base.

00:27:17 Speaker 2
C'est ça parce qu'on a vu que selon les moteurs, on avait pas les mêmes résultats, donc ça peut être intéressant. Ça c'est pas pour l'utilisateur mais pour nous,

00:27:29 Speaker 2
Responsable d'application,

00:27:31 Speaker 1
Non mais c'est pour ça qu'il faut challenger,

00:27:33 Speaker 2
Non mais pour avoir challengé régulièrement l'ensemble des moteurs qu'on a à disposition, dire voilà, tiens, on était sur ce moteur-là actuellement. On se rend compte que ce nouveau moteur est finalement plus adapté à la demande. Donc qu'est-ce qu'on fait ? Est-ce qu'on passe sur le nouveau moteur ou pas ?

00:27:50 Speaker 4
Et pour vous, pour l'admin technique,

00:27:52 Speaker 1
Il vous faut peut-être des stats pour voir si c'est un module de back testing.

00:28:04 Speaker 1
Tu relances, tu dis : relance-moi l'analyse avec ce modèle et compare-moi les résultats.

00:28:09 Speaker 1
Ou alors tu fais en dehors du truc.

00:28:11 Speaker 2
Enfin ça, je pense qu'il faut un module qu'il faudra implémenter, enfin une notion qu'il faudra implémenter pour l'ensemble de nos développements qui fonctionnent avec LLM, c'est de pouvoir les benchmarker en aval.

00:28:27 Speaker 2
Pour pouvoir dire voilà en tant qu'admin on s'est rendu compte que finalement sur cette applis c'est plutôt tel moteur, sur telle applis c'est tel autre moteur ou sur telle fonctionnalité parce qu'on a des fonctionnalités qui sont différentes et qui répondent mieux sur certains moteurs et d'autres sur d'autres.

00:28:43 Speaker 5
Ok. Du coup on en est où aujourd'hui sur ce module là?

00:28:52 Speaker 1
On a que le proto? Non mais je pensais.

00:28:56 Speaker 2
Baptiste je te laisse répondre.

00:29:03 Speaker 3
On a le moteur qui analyse alors sur le sur le périmètre que tu vois sur ici sur la maquette, on n'a pas aujourd'hui la gestion des fournisseurs passés, des choses comme ça.

00:29:14 Speaker 1
Ouais, mais en tout cas,

00:29:15 Speaker 3
On a une application.

00:29:17 Speaker 3
Fonctionnel mais qui aujourd'hui pas cette interface utilisateur. D'accord, c'est ça.

00:29:20 Speaker 1
On a bien le moteur d'analyse, il faut juste maintenant qu'on plug une UI qui va venir afficher tout ça.

00:29:27 Speaker 3
Et met en question aussi la partie du moteur dont on a dit bon pour sur quels éléments??

00:29:40 Speaker 1
Parce que sur le moteur, moi je suis plutôt aligné sur ce qui est.

00:29:42 Speaker 2
Dit autrement, c'est que aujourd'hui on a une version d'UI qui est développée. Oui, la version d'UI qu'on a à l'écran, c'est une version de maquette. On devait passer cette maquette sur la version développée pour prendre en compte les dernières remarques.

00:30:00 Speaker 2
Maintenant, aujourd'hui, avec ce changement de direction en terme de développement,

00:30:07 Speaker 2
Toute la question est de savoir où on va,

00:30:12 Speaker 2
Enfin, de ce qu'on a dit avec Damien, c'est que la version actuelle est figée, archivée et que maintenant on allait repartir sur un développement.

00:30:21 Speaker 2
UI plus, peut-être moteur derrière fonction des besoins avec les nouveaux outils.

00:30:28 Speaker 1
Ouais, c'est ça. Alors moi, pour moi, je pense que le moteur il y a pas, il y a pas grand-chose à changer, c'est juste effectivement l'u. i et repivoter ça effectivement refaire un petit proto en se disant que la fonctionnalité qu'on veut c'est la une gestion de référentiel provider avec ces sous fonctions-là et en fait, on va juste les replacer et quelque part, ça c'est du coup en termes de code, il y a pas d'intelligence machin, faut juste qu'on se fasse un petit proto, qu'on se le valide. Et c'est ça que je vois.

00:30:51 Speaker 3
Ouais, passer les analyses passées là en paramètre à l'IA pour l'informer. Ça c'est un truc sur lequel il faut travailler.

00:31:00 Speaker 3
Une vue fournisseur consolidée qui dépasse juste une analyse, c'est-à-dire qu'il faut encore réfléchir à comment on identifie uniquement un fournisseur parce que tu peux avoir le nom et parfois pas toujours.

00:31:12 Speaker 3
Ah oui, ça faut qu'on le fasse effectivement,

00:31:14 Speaker 1
Ça faut qu'on regarde avec Benoît comment un référentiel avec un ID du fournisseur.

00:31:19 Speaker 4
La difficulté,

00:31:21 Speaker 4
Je pense que si c'est la facture du fournisseur, c'est pas compliqué parce qu'il y a son vrai nom, et cetera. Donc ça, je pense qu'on peut retrouver. Par contre, c'est quand un reseller, lui, il doit te trouver ton fournisseur, mais c'est pas l'entité légale du fournisseur, le vrai,

00:31:38 Speaker 2
On te le fournit.

00:31:40 Speaker 4
Donc là, lui il peut pas, il peut pas te.

00:31:41 Speaker 1
Ah mais c'est là où t'auras effectivement le travail manuel de venir rattacher.

00:31:44 Speaker 4
Où il peut te dire avec qui t'as des contrats, si c'est Cisco France, Cisco US, il te propose les 2, lequel te paraît le plus pertinent pour avec qui tu es ton vrai fournisseur ? Parce que t'as déjà un contrat avec lui, parce que tu l'as déjà.

00:32:01 Speaker 4
Oui, encore une fois, c'est.

00:32:03 Speaker 4
Une fois que tu l'as fait, une fois, peut-être qu'après il s'en souviendra et te proposera le bon.

00:32:06 Speaker 1
Quoi. Si du coup c'est même si on dit que voilà, c'est pour te se à chaque fois, c'est toujours avec cette entité là. Bah voilà, ça fait partie des règles qu'on pourra rajouter dans le dans l'analyse et qui fera le truc.

00:32:17 Speaker 1
Mais non, pour moi c'est le moi, c'est pas la partie tu vois, c'est juste de la gestion de référentiel. En gros, c'est quelques tables, quelques ID. Il faut qu'on regarde effectivement côté métier ce qu'on veut mettre dans le provider, mais quelque part bah finalement on a déjà une MS liste qui les listes donc on a déjà toutes les informations nécessaires.

00:32:33 Speaker 1
Pour moi, ouais, faut juste refaire un petit prototy UI, mais derrière, ça va être juste repluggé toutes les fonctions que vous avez déjà déjà mises. En fait, là, il faut juste une réorg un petit peu plus orientée métier sur ce sur ce process-là et on est pas très à jour.

00:32:46 Speaker 3
Ouais, moi je pense que qu'on fasse ça vraiment comme technique pour voir exactement du coup, parce que moi j'ai l'impression que dans le moteur, le fait de passer les anciens fournisseurs,

00:32:57 Speaker 3
Ça c'est une petite modification à faire là-dessus.

00:32:59 Speaker 1
Ah oui, mais ça du coup ça pourrait être des fonctionnalités après d'amélioration du moteur et compagnie qu'on pourra qu'on pourra intégrer, mais en tant que tel. Déjà avec ce cette version, cette version d'analyseur, bah c'est une première version qui nous permet de tu vois le d'alimenter un référentiel et tu vois, on le l'améliorera au fur à mesure.

00:33:14 Speaker 3
Ben du coup, ça vaut le coup de se poser la question de du périmètre qu'on fixe. Est-ce qu'on se dit qu'on garde les mêmes fonctionnalités actuellement sur le moteur que ce qu'on avait avant? Mais par contre, on fait un gros travail de lui et la manière dont on présente les résultats.

00:33:29 Speaker 1
Ouais, moi je dirais que c'est la première étape, comme ça veut dire qu'on peut le rendre tout de suite fonctionnel. On peut commencer à le tester tout de suite sur des premiers providers, ça veut dire qu'on peut générer un premier référentiel de provider qu'on va pouvoir confronter avec la vision métier. Donc pour moi, ça et c'est là où on va se dire bah tiens, c'est du coup quand c'est ce qu'on avait dit nous on a on s'était dit que dans tous les cas cette année-là,

00:33:46 Speaker 4
On a dit qu'on le faisait en premier début 2027, donc on avait pas besoin d'historique parce que ça allait être le premier et que du coup au premier trimestre au premier semestre 2027, on rajoutait la le fait de. De pouvoir que l'IA s'appuie sur les résultats du premier trimestre pour s'enrichir.

00:34:03 Speaker 5
Donc non non,

00:34:06 Speaker 3
Je sais pas si ce meeting justement remettait en cause ce qu'on avait dit avant,

00:34:10 Speaker 5
Mais du coup non non, nickel.

00:34:13 Speaker 1
Bah du coup du coup, prochaine étape, je dirais effectivement refaire un petit proto de référentiel, regarder regarder peut-être par rapport à la MS liste toi Benoît, si dans ta ou et par rapport tu peux réutiliser le.

00:34:27 Speaker 1
La vue provider qui a été sur le proto TPRM pour voir Ben effectivement si ça soit ça correspond à ça. Est-ce que tu as d'autres informations que tu veux voir?? Et après, du coup, on peut replugger, on replug ces fonctions-là et le petit workflow qui dit: bah là tu toi tu viens éditer, tu viens valider ce genre de choses, mais en attendant, on peut-on peut et plugger un un premier truc et redessiner une petite UI.

00:34:53 Speaker 2
Est-ce que tout le monde a tout ?

00:34:58 Speaker 1
C'est bon Damien, une remarque, question, non, tu nous écoutes pas ou alors tu es 100% d'accord et on peut y aller, on va faire ça.

00:35:07 Speaker 1
Du coup, c'est écrit dans le transcript, du coup comme ça on a une preuve si jamais il dit qu'il est pas d'accord. Trop tard, j'ai coupé le l'enregistrement,

00:35:13 Speaker 5
On m'entend pas,

00:35:16 Speaker 1
Ben il vient mais il vient de couper le mute donc c'est qu'il nous entend.

00:35:20 Speaker 1
Ouais, il nous entend mais nous c'est parfait. Ben voilà, merci Damien, on valide.

00:35:34 Speaker 1
Non, mais il nous dira, il est assis à côté de nous, on rajoutera.

00:35:38 Speaker 1
Bon, bah nickel.

00:35:39 Speaker 1
Merci Baptiste, merci.

00:35:43 Speaker 1
Je crois qu'il communique Damien, mais oui.
```
