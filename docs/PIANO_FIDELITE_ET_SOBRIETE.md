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

La variante détaillée ajoute des résonances estimées dans le résidu autour de la fondamentale, puis affine les modes graves et dominants. Le modèle à 31 modes retire **21 modes** par ablation gloutonne, puis réajuste ses trois modes les plus énergétiques avec Powell, L-BFGS-B et l’évolution différentielle. L-BFGS-B gagne **0,0038 point de pourcentage** lors de cette passe. Retirer encore le mode le moins dommageable fait monter l’erreur à **7,58 %**. Cette sélection gloutonne n’établit pas un minimum global.

La saturation asymétrique ×4 a aussi été insérée après la somme tonale, en laissant le bruit de marteau sur sa branche séparée. Sur le modèle à 32 modes, son mélange réglé est presque nul (**0,0053**) et l’erreur passe seulement de **7,4039 % à 7,4014 %**, avec un bloc de plus. Je l’ai écartée : ce gain est négligeable.

Une branche distincte de bruit blanc aigu, passe-haut, passe-bas et enveloppe courte a été testée pour le marteau. Le solveur l’a presque supprimée et a déplacé son départ loin de l’attaque ; l’amélioration est de **0,00003 point** pour quatre blocs de plus. Cette branche n’est pas conservée.

J’ai aussi testé une légère dérive de fréquence sur les huit modes proches de la fondamentale : le score détaillé passe de 7,0527 % à **7,0050 %**, un gain de seulement **0,0477 point**. Remplacer ces huit modes par quatre modes à fréquence glissante échoue et monte à 13,27 %. Je ne change donc pas le moteur DSP pour ces pistes : leur gain ne justifie pas une nouvelle fonction ni son portage et sa validation sur les deux moteurs.

**Le seuil de 5 % n’est pas atteint** : le meilleur score mesuré est 6,89 %. Le score est une erreur numérique pondérée et ne garantit ni ressemblance perceptive, ni résultat équivalent sur une autre note. Le benchmark antérieur à neuf sources avec saturation et filtres a obtenu 61,6 % sur piano2.wav à 44,1 kHz ; sa fréquence d’échantillonnage diffère de la validation présente à 48 kHz.

Les trois candidats enregistrés sont examples/piano2-impact-body-detailed.monpatch, examples/piano2-impact-body-compact.monpatch et examples/piano2-impact-body-compact-32.monpatch. Le dépliage modal en oscillateur + enveloppe a été rerendu : les sorties restent finies et les écarts maximaux sont respectivement 7.45e-14, 9.36e-14 et 8.33e-14. Les mesures, paramètres de validation, empreintes et limites sont dans docs/piano2-impact-optimization-validation.json. Aucun WAV ni secret n’y est stocké.

Cette expérience est conservée comme **référence locale** (patchs + métriques), consultable lors d’une prochaine comparaison. Le générateur du site ne la réutilise pas automatiquement. Elle n’est pas versée à la mémoire collective : celle-ci enregistre actuellement, après consentement, des profils, pistes et récompenses, pas le patch complet ni le WAV. Le nombre de blocs est une convention de dépliage DSP ; il ne valide pas un schéma électronique réel, un prix ou une consommation.

## Limites de validation

- La mesure porte sur un extrait d’une note, pas sur un clavier complet, plusieurs vélocités, pédale, salle ou piano.
- Le budget de recherche a été mesuré sur un Mac local ; aucun gain de temps sur l’e2-micro n’est déduit.
- La contre-épreuve PCM compare un extrait à sa propre quantification ; elle ne valide pas un montage analogique.
- Le montage 2D/3D courant propose un Teensy et un codec, mais son dossier signale déjà que la traduction complète des blocs DSP et la validation électrique sont à faire. Les résultats présents ne justifient pas de présenter les filtres suggérés comme montage physique équivalent.
