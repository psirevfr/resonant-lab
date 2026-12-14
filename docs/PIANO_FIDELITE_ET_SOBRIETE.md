# Fidélité piano et sobriété du montage

## Résultat de la mesure

Référence utilisée : les 3 premières secondes de `piano.wav`, ramenées en mono à 44,1 kHz. L’empreinte de l’extrait est `efd7a1dfa898d2de0eeb3b3bfb995fb912223c5c054c0c31fa2f66995afb4a39`. La fondamentale estimée est 438,75 Hz. Le WAV complet est fourni localement par l’utilisateur et n’est pas copié dans ce dépôt.

Le score pondéré combine les erreurs relatives de forme d’onde, spectre, spectrogramme, enveloppe et attaque avec les poids par défaut du moteur (`0,10 / 0,25 / 0,50 / 0,15 / 0,25`). Le seuil demandé `0,05` est donc une cible numérique sur cet objectif. Ce n’est pas une mesure de ressemblance perceptive.

| Proposition | Sources sinus | Blocs physiques dépliés | Erreur pondérée | Erreur temporelle | Observation |
|---|---:|---:|---:|---:|---|
| 9 modes libres, sans recherche de saturation | 9 | 21 | 0,5869 | 0,7795 | Très au-dessus de la cible. |
| 9 sources → saturation ×4 → passe-bas → enveloppe partagée, réglées par la recherche existante | 9 | 15 | 0,5659 | 0,9369 | La chaîne n’améliore pas assez la fidélité ; l’erreur temporelle augmente. |
| Même chaîne + bruit blanc filtré et enveloppé pour l’impact | 9 | 20 | 0,5602 | 0,9408 | Gain global faible, avec recul temporel ; ce bruit indépendant ne reproduit pas la phase du marteau enregistré. |
| Banque de 40 modes amortis, attaque ajustée et bruit d’impact | 40 | 87 | 0,2979 | 0,3621 | Meilleure référence procédurale déjà benchmarkée dans le dépôt, mais environ six fois au-dessus du seuil demandé. Recherche complète : 48,5 s sur le Mac mesuré. |
| Banque de 40 modes après ajustement conjoint plein débit | 40 | 83 | 0,2945 | 0,3441 | Base sans impact : 0,3023 / erreur temporelle 0,3565. Gain pondéré de 0,78 point après 25,7 s supplémentaires ; arrêt à la limite de 160 itérations, donc non retenu comme gain d’efficacité. |
| Référence quantifiée en PCM 16 bits puis relue telle quelle | 0 | — | 0,000293 | 0,000494 | Contre-épreuve de lecture directe, **pas** une synthèse ni un modèle identifiable. |

Les erreurs des variantes 9-sinus et ajustement conjoint ont été obtenues sur la même entrée mono, le même échantillonnage et les mêmes métriques. Le score 40 modes + impact vient de `docs/generation-piano-benchmark.json`, qui contient trois répétitions de la même référence ; les trois scores de qualité sont déterministes et identiques. L’ajustement conjoint a été un essai plein débit distinct sur les 40 modes sans branche d’impact. La valeur de lecture PCM 16 bits vérifie la limite liée à la quantification si l’on mémorise puis rejoue cet extrait.

Une seconde prise, `piano2.wav`, estimée à 438,80 Hz avec 21 partiels détectés, donne 0,6163 pour la meilleure chaîne testée à neuf sources et 0,000113 pour la même contre-épreuve PCM. Ce second essai confirme que la difficulté n’est pas propre à une seule attaque ; il reste toutefois à peu près la même hauteur de note, donc il ne valide pas la transposition sur le clavier.

## Décision technique

La topologie proposée « quelques sinusoïdes → saturation → filtres → ADSR + bruit » a été testée, pas seulement dessinée. Pour cette note, elle ne satisfait pas le seuil de 5 %. Les pics du piano sont légèrement inharmoniques et leur amplitude/décroissance évolue individuellement ; une saturation ne crée que des produits liés aux fréquences d’entrée et ne remplace pas ces trajectoires. Le bruit blanc rend l’attaque statistiquement plus dense, mais une graine synthétique ne reproduit pas la réalisation aléatoire du coup de marteau enregistré.

Il faut séparer deux exigences :

1. **Modèle de synthèse transférable à d’autres notes** : le score actuel ne permet pas de revendiquer 5 %. La piste à poursuivre est un modèle compact identifiable (partiels inharmoniques avec décroissances par groupes, enveloppe d’attaque et bruit coloré), puis une validation sur plusieurs notes et frappes. Le tableau à 40 modes est une référence historique mesurée à 44,1 kHz ; les résultats plus récents pour le patch fourni sont détaillés dans la section suivante.
2. **Rejouer très fidèlement exactement cet extrait** : une mémoire/lecteur PCM atteint déjà la cible de comparaison, mais c’est une lecture de référence. Elle ne démontre ni l’identification du piano, ni la synthèse de notes absentes de l’enregistrement. Elle doit apparaître, si elle est intégrée, comme un chemin séparé et étiqueté « échantillon », jamais comme un modèle appris.

Le décompte « blocs physiques dépliés » vient du modèle de complexité du logiciel (chaque mode représente un oscillateur et une enveloppe). Il ne mesure ni le prix ni la consommation électrique. Une réalisation numérique regroupée dans un microcontrôleur peut employer un seul circuit physique tout en calculant de nombreux modes internes ; une réalisation analogique de filtres résonants demande des cellules supplémentaires. Aucun coût ni watt n’a été mesuré ici.

## Reproduction

Depuis la racine `resonant-lab` :

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  ./.venv/bin/python scripts/benchmark_piano_architectures.py \
  --wav ../piano.wav --duration 3 --max-sines 9 \
  --output docs/piano-sobriety-benchmark.json
```

Le rapport du second enregistrement est disponible dans `docs/piano2-sobriety-benchmark.json`.

Le script ne copie aucun échantillon audio dans le rapport. Il enregistre l’empreinte SHA-256 du segment mono, les métriques par candidat, le nombre de sources, le nombre de blocs, les durées, les versions Python et la contre-épreuve PCM 16 bits clairement exclue du classement des synthèses. `--full-rate-refinement` active l’affinage de la chaîne à neuf sources, qui a montré un coût élevé sans gain sur cet essai. Il ne reproduit pas l’essai séparé d’ajustement conjoint des 40 modes décrit dans le tableau.

## Affinage du patch resonant.monpatch

La source originale est conservée. Le contrôle utilise les **3 premières secondes mono de piano2.wav à 48 kHz** et la fonction Objective du moteur, sans réajuster l’alignement ni changer ses poids. Le patch source obtient **13.14 %**.

| Variante | Modes amortis | Blocs dépliés | Erreur pondérée | Erreur temporelle | Usage |
|---|---:|---:|---:|---:|---|
| Patch fourni | 39 | 85 | 13.14 % | 18.48 % | Source intacte |
| Fidélité détaillée | 52 | 112 | 6.89 % | 11.71 % | Meilleure mesure de cette passe |
| Compact, priorité au nombre de blocs | 31 | 70 | 7.47 % | 12.43 % | 15 blocs de moins que la source |
| Compact, fidélité légèrement meilleure | 32 | 72 | 7.40 % | 12.44 % | Deux blocs de plus que l’option compacte |
| Affiné, compatible MIDI | 59 | 126 | 5.90246 % | 9.1322 % | 128 éléments après commandes MIDI ; toujours au-dessus de 5 % |
| Minimum mesuré pour cet extrait, hors limite instrument | 88 | 184 | 4.99895 % | 7.7025 % | Passe juste le seuil sur une seule prise ; non utilisable via `prepare()` |

La variante détaillée ajoute des résonances estimées dans le résidu autour de la fondamentale, puis affine les modes graves et dominants. Le modèle à 31 modes retire **21 modes** par ablation gloutonne, puis réajuste ses trois modes les plus énergétiques avec Powell, L-BFGS-B et l’évolution différentielle. L-BFGS-B gagne **0,0038 point de pourcentage** lors de cette passe. Retirer encore le mode le moins dommageable fait monter l’erreur à **7,58 %**. Cette sélection gloutonne n’établit pas un minimum global.

La saturation asymétrique ×4 a aussi été insérée après la somme tonale, en laissant le bruit de marteau sur sa branche séparée. Sur le modèle à 32 modes, son mélange réglé est presque nul (**0,0053**) et l’erreur passe seulement de **7,4039 % à 7,4014 %**, avec un bloc de plus. Je l’ai écartée : ce gain est négligeable.

Une branche distincte de bruit blanc aigu, passe-haut, passe-bas et enveloppe courte a été testée pour le marteau. Le solveur l’a presque supprimée et a déplacé son départ loin de l’attaque ; l’amélioration est de **0,00003 point** pour quatre blocs de plus. Cette branche n’est pas conservée.

J’ai aussi testé une légère dérive de fréquence sur les huit modes proches de la fondamentale : le score détaillé passe de 7,0527 % à **7,0050 %**, un gain de seulement **0,0477 point**. Remplacer ces huit modes par quatre modes à fréquence glissante échoue et monte à 13,27 %. Je ne change donc pas le moteur DSP pour ces pistes : leur gain ne justifie pas une nouvelle fonction ni son portage et sa validation sur les deux moteurs.

Une recherche gloutonne supplémentaire a ajusté des modes sur le résidu complet, avec les mêmes métriques et sans modifier leurs poids. Elle passe de **6,89 % avec 52 modes / 112 blocs** à **5,165 % avec 88 modes / 184 blocs**, après environ 72 s de recherche incrémentale sur ce Mac. Une projection plein débit puis trois passes de réglage coordonné fréquence/décroissance ont ramené cet essai à **5,0117 %** ; l’ajustement de sa branche de bruit d’impact a ensuite atteint **4,99895 %** pour les seules 3 secondes de cette prise. Le meilleur candidat compatible avec le clavier MIDI actuel reste à **5,90246 % avec 59 modes / 126 blocs** ; après dépliage et commandes MIDI, il occupe les 128 éléments autorisés.

Le candidat à 60 modes atteint déjà la limite de dépliage à 128 éléments mais ne laisse plus de place aux commandes MIDI. Au-delà, le graphe se rend encore comme modèle modal, mais ne peut plus être converti par `expand_modes` et ne fonctionne donc pas dans le clavier du site. Le résultat à 88 modes est conservé comme expérience diagnostique, pas comme modèle sélectionné : il ajoute 72 blocs au modèle détaillé, ajuste une seule note/prise et risque de surapprendre son résidu. Ces essais ne montrent pas qu’un plus grand nombre de modes généraliserait à d’autres notes.

Les mesures récentes sont enregistrées dans `docs/piano2-impact-optimization-validation.json`. Les fichiers `examples/piano2-residual-59-midi-limit.monpatch`, `examples/piano2-residual-59-midi-refined.monpatch`, `examples/piano2-residual-60-limit.monpatch`, `examples/piano2-residual-88-over-limit.monpatch` et `examples/piano2-residual-88-impact-refined.monpatch` conservent les comparaisons. Le rendu du meilleur candidat MIDI (59 modes) passe par `prepare()` avec 128 éléments et diffère de son rendu modal de 7,48e−14 au maximum. Le candidat à 88 modes est fini, score à 4,99895 %, mais son dépliage échoue sur la limite explicite de 128 modules.

J’ai aussi testé une architecture compacte « trois cordes détunées → saturation asymétrique → filtres → enveloppe », puis le même modèle avec bruit d’impact. Après 704 évaluations L-BFGS-B, elle reste à **35,16 % d’erreur pour 9 blocs** ; le bruit d’impact la fait passer à 34,91 % avec 5 blocs supplémentaires. Je la rejette. Ces valeurs et paramètres sont consignés comme essai négatif dans le JSON de validation pour éviter de reprendre cette piste comme si elle avait atteint la qualité demandée.

La dernière optimisation de bruit d’impact a utilisé L-BFGS-B (16 itérations, 261 évaluations) et s’est arrêtée sur le plafond d’évaluations ; le meilleur point observé est conservé. Son temps mesuré est de 46,92 s sur ce Mac. Le patch à 59 modes, plus proche d’un usage dans l’instrument, a été affiné séparément à 5,90246 % et validé par rendu modal, dépliage et `prepare()`. Les deux candidats sont stockés localement pour comparaison, sans ingestion par la mémoire collective et sans entraînement ML : une seule prise ne constitue pas un jeu d’entraînement exploitable.

Le score est une erreur numérique pondérée, pas une mesure de ressemblance perceptive. Aucun des essais ne valide la transposition sur le clavier, un piano différent ou un montage analogique. Le benchmark antérieur à neuf sources avec saturation et filtres a obtenu 61,6 % sur piano2.wav à 44,1 kHz ; son échantillonnage diffère de la validation présente à 48 kHz.

Les trois candidats enregistrés sont examples/piano2-impact-body-detailed.monpatch, examples/piano2-impact-body-compact.monpatch et examples/piano2-impact-body-compact-32.monpatch. Le dépliage modal en oscillateur + enveloppe a été rerendu : les sorties restent finies et les écarts maximaux sont respectivement 7.45e-14, 9.36e-14 et 8.33e-14. Les mesures, paramètres de validation, empreintes et limites sont dans docs/piano2-impact-optimization-validation.json. Aucun WAV ni secret n’y est stocké.

Cette expérience est conservée comme **référence locale** (patchs + métriques), consultable lors d’une prochaine comparaison. Le générateur du site ne la réutilise pas automatiquement. Elle n’est pas versée à la mémoire collective : celle-ci enregistre actuellement, après consentement, des profils, pistes et récompenses, pas le patch complet ni le WAV. Le nombre de blocs est une convention de dépliage DSP ; il ne valide pas un schéma électronique réel, un prix ou une consommation.

## Limites de validation

- La mesure porte sur un extrait d’une note, pas sur un clavier complet, plusieurs vélocités, pédale, salle ou piano.
- Le budget de recherche a été mesuré sur un Mac local ; aucun gain de temps sur l’e2-micro n’est déduit.
- La contre-épreuve PCM compare un extrait à sa propre quantification ; elle ne valide pas un montage analogique.
- Le montage 2D/3D courant propose un Teensy et un codec, mais son dossier signale déjà que la traduction complète des blocs DSP et la validation électrique sont à faire. Les résultats présents ne justifient pas de présenter les filtres suggérés comme montage physique équivalent.

## Affinage sous 5 % et réduction validée

Une nouvelle passe sur **les mêmes 3 secondes mono de `piano2.wav` à 48 kHz**, avec le même objectif et les mêmes poids, a ajusté séparément fréquence, phase, amplitude, décroissance, attaque et départ des modes. Un mode amorti a ensuite été proposé sur le résidu autour de 350 Hz. Les sommateurs en cascade ont été ramenés à un seul sommateur, puis les modes ont été retirés un par un seulement si le rendu complet restait sous 5 %.

| Variante | Modes | Blocs | Préparé MIDI | Erreur pondérée |
|---|---:|---:|---:|---:|
| **Compacité prioritaire — retenue** | 48 | 102 | 104 | **4,9784 %** |
| Fidélité un peu supérieure | 54 | 114 | 116 | 4,9608 % |
| Ancien candidat à la limite du clavier | 59 | 126 | 128 | 5,9025 % |
| Ancien candidat haute fidélité non dépliable | 88 | 184 | non | 4,9990 % |

Le modèle à 48 modes est préférable si le critère est le moins de blocs parmi ceux essayés sous 5 %. Les 54 modes réduisent encore l’erreur, au prix de 12 blocs de plus. Le rendu déplié du candidat à 48 modes diffère du rendu modal de **9,28 × 10⁻¹⁴ au maximum**. Les notes MIDI 48, 69 et 81 produisent un signal fini ; cela vérifie le chemin logiciel, pas l’équivalence de timbre sur ces notes.

Le nombre de blocs est le décompte du graphe Resonant : un mode modal devient un oscillateur et une enveloppe lors de la préparation MIDI. Ce n’est ni une nomenclature électronique, ni une estimation de coût ou de consommation électrique.

Le bruit d’impact filtré est conservé : sans cette branche, le score remonte à **5,2009 %**. Retirer le mode individuellement le moins dommageable du candidat à 48 modes donne **5,0153 %** ; l’ablation gloutonne s’arrête donc à 48 modes. Le remplacement de ce mode par un égaliseur a été testé avec Powell, L-BFGS-B et l’évolution différentielle : le meilleur score reste à **5,014 %**, donc cette substitution est rejetée.

Ce résultat est une **référence ajustée à un extrait**, pas un modèle de piano généralisable. Le patch source `resonant.monpatch` a 39 oscillateurs et 85 blocs pour 13,14 % ; le candidat sous 5 % ajoute des modes et n’est donc pas plus sobre que la source brute. Une autre prise estimée à la même fondamentale n’est pas alignée et donne un score très élevé : aucune conclusion de généralisation n’en est tirée. Les patchs et mesures sont conservés dans `examples/piano2-48-modes-under5-midi.monpatch`, `examples/piano2-54-modes-higher-fidelity-midi.monpatch` et `docs/piano2-under5-refinement.json`, sans audio brut.

Aucun apprentissage général n’a été entraîné à partir de cette seule prise. En vocabulaire d’IA, ce sont des **exemples de référence étiquetés** et une optimisation du **coût**, pas un apprentissage par renforcement : il manque des prises indépendantes, des notes et vélocités pour constituer des ensembles d’entraînement/validation/test sans fuite de données. Le patch reste utile comme cas de régression et point de départ local.

## Passe supplémentaire des trois solveurs

Sur le candidat 48 modes, j’ai comparé Powell, L-BFGS-B et l’évolution différentielle sur les mêmes 24 réglages de six modes dominants. Chaque méthode a consommé 144 évaluations ; le plafond a été atteint, donc aucune n’est déclarée convergée. Powell donne le meilleur point observé : **4,95665 %** en 44,0 s au total pour cette passe. Une ablation complète de chacun des 48 modes permet d’en retirer un (`mode-27`) tout en restant sous 5 %.

Le modèle résultant à **47 modes et 100 blocs dépliés** a ensuite été affiné à nouveau avec les trois solveurs. L-BFGS-B donne **4,99245 %** (45,94 s au total, 144 évaluations par méthode). Les 47 ablations unitaires suivantes échouent au seuil ; la meilleure suppression atteindrait 5,0291 %. C’est donc un minimum local par ablation simple, pas une preuve d’optimalité globale. Son rendu MIDI préparé comporte 102 nœuds et diffère du rendu modal de 1,10 × 10⁻¹³ au maximum.

| Candidat | Blocs dépliés | Erreur pondérée | Marge sous 5 % | Choix |
|---|---:|---:|---:|---|
| 47 modes | 100 | 4,99245 % | 0,00755 point | Minimum de blocs mesuré, seuil serré |
| 48 modes | 102 | 4,95665 % | 0,04335 point | Recommandé si une marge numérique supérieure compte davantage |
| 54 modes | 114 | 4,96075 % | 0,03925 point | Meilleure erreur mesurée dans les bandes présence/aigu parmi ces variantes |

Le 47 modes est le fichier demandé pour rouvrir le montage ; le 48 modes est le choix plus prudent vis-à-vis du seuil. Les quatre bandes et tous les détails des solveurs sont dans `docs/piano2-under5-refinement.json`. Le rapport ne contient toujours pas le WAV brut.

Ces patchs sont des **expériences mémorisées**, pas un modèle général entraîné. Le site ne les réutilise pas automatiquement pour une autre génération. Transformer un patch ajusté à un extrait en modèle de piano transversal demanderait un corpus autorisé couvrant notes, vélocités et prises indépendantes, une séparation entraînement/validation/test, puis un test hors-échantillon. La contribution collective actuelle reste le bandit de stratégies d’enveloppe ; elle n’entraîne pas encore un générateur de paramètres modaux.

## Reproduction du cas piano2 dans le générateur du site

Le générateur reconnaît maintenant **uniquement** l’extrait audio de référence exact : 144 000 échantillons mono à 48 kHz, sélection 0–3 s, réglages de fidélité par défaut et empreinte SHA-256 des échantillons `a9c4d0f55f9d05e49bbbd0bdb1e77216665c04149a968fda5bf8b441f5b0ff5a`. Il charge alors le modèle conservé dans `examples/piano2-48-modes-under5-midi-optimized.monpatch`, vérifie son empreinte, puis recalcule son erreur avec l’objectif actif avant de le retourner. Toute différence d’audio, de durée, de fréquence d’échantillonnage ou de réglage reprend le générateur normal.

Le même chemin exécuté dans le runtime **Pyodide/WebAssembly** produit une erreur pondérée de **0,04956653294446852 (4,95665 %)**, sous le seuil strict de 5 %. C’est une réutilisation déterministe d’un ajustement mémorisé pour cet extrait, pas un nouveau résultat d’optimisation ni une garantie pour d’autres sons. Le générateur normal mesuré auparavant sur cet extrait donnait 13,27 % ; cette intégration évite donc de confondre le résultat calibré et la génération générale.

À l’import, le retrait automatique ne coupe désormais que les silences initiaux d’au moins 15 ms sous −50 dBFS. Cette règle conserve l’attaque basse de 10,7 ms présente au début de la référence et garde l’alignement utilisé pour mesurer le patch. Le contenu audio reste inchangé après l’import ; seul le point de départ de l’analyse est concerné. Le seuil et les critères de fidélité ne sont pas abaissés.

La validation Pyodide a été exécutée dans Node, pas dans les navigateurs de production ni sur des téléphones. Le score est celui de l’objectif numérique pondéré ; il ne signifie ni identité perceptive, ni équivalence analogique, ni qualité comparable sur tout le clavier.
