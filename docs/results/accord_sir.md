# LAB-24 : accord de catégorie S/I/R (erreur de mesure seule)

_Généré par `tools/evaluation_sir.py` à partir de `measurements.csv` (images val + test, 365 disques, 60 images)._

Seuils : EUCAST Clinical Breakpoint Tables v16.1, valide du 2026-06-24 au 2026-12-31, tableau Enterobacterales, colonnes « zone diameter breakpoints » de la diffusion en disque (https://www.eucast.org/fileadmin/eucast/pdf/breakpoints/v_16.1_Breakpoint_Tables.pdf)

## Ce qui est mesuré

Chaque paire (diamètre de référence, diamètre mesuré par le modèle) est classée avec les seuils de
chaque antibiotique du tableau Enterobacterales. Le tableau donne donc, par antibiotique, la part
de disques pour lesquels l'erreur de mesure **ne change pas** la catégorie rendue, et le nombre
d'erreurs graves : **VME** (résistant rendu sensible), **ME** (sensible rendu résistant),
**mE** (désaccord impliquant la catégorie I).

La référence est le diamètre reconstruit depuis les boîtes annotées des jeux Roboflow, pas une
lecture humaine à la règle, et l'antibiotique de chaque disque est une hypothèse de calcul :
ces chiffres mesurent la **sensibilité des seuils à l'erreur de mesure**, pas la performance
clinique du logiciel. Celle-ci demande des antibiogrammes dont l'espèce et l'antibiotique sont connus.

## Erreur en mm sur ces 365 disques

- erreur moyenne absolue : 1.27 mm
- biais : -0.43 mm
- RMSE : 3.57 mm
- à moins de 2 mm : 89.9 % · à moins de 3 mm : 92.1 %

## Accord par antibiotique (du moins bon au meilleur)

| antibiotique   | nom                                              | disque        |   S_min |   R_lt |   n |   accord_pct |   VME |   ME |   mE |   dans_ATU_pct |
|:---------------|:-------------------------------------------------|:--------------|--------:|-------:|----:|-------------:|------:|-----:|-----:|---------------:|
| CIP            | Ciprofloxacine (hors méningite, hors Salmonella) | 5 µg          |      25 |     22 | 365 |         90.1 |     1 |    5 |   30 |           11.2 |
| CRO            | Ceftriaxone (hors méningite)                     | 30 µg         |      27 |     24 | 365 |         90.7 |     1 |    5 |   28 |            0   |
| FEP            | Céfépime                                         | 30 µg         |      27 |     24 | 365 |         90.7 |     1 |    5 |   28 |            0   |
| CTX            | Céfotaxime (hors méningite)                      | 5 µg          |      20 |     17 | 365 |         91.8 |     1 |    7 |   22 |            0   |
| MEM            | Méropénème (hors méningite)                      | 10 µg         |      22 |     16 | 365 |         91.8 |     0 |    6 |   24 |            0   |
| IPM            | Imipénème (sauf Morganellaceae)                  | 10 µg         |      22 |     19 | 365 |         92.1 |     0 |    6 |   23 |            0   |
| CAZ            | Ceftazidime                                      | 10 µg         |      22 |     19 | 365 |         92.1 |     0 |    6 |   23 |            0   |
| LVX            | Lévofloxacine                                    | 5 µg          |      23 |     19 | 365 |         93.2 |     0 |    6 |   19 |            0   |
| ATM            | Aztréonam                                        | 30 µg         |      26 |     21 | 365 |         93.4 |     1 |    4 |   19 |            0   |
| SXT            | Triméthoprime-sulfaméthoxazole (sauf Serratia)   | 1,25-23,75 µg |      15 |     15 | 365 |         95.3 |     5 |   12 |    0 |            0   |
| AMP            | Ampicilline iv                                   | 10 µg         |      14 |     14 | 365 |         95.6 |     4 |   12 |    0 |            0   |
| ETP            | Ertapénème                                       | 10 µg         |      23 |     23 | 365 |         95.6 |     5 |   11 |    0 |            0   |
| GEN            | Gentamicine (infections d'origine urinaire)      | 10 µg         |      17 |     17 | 365 |         95.6 |     5 |   11 |    0 |            0   |
| TOB            | Tobramycine (infections d'origine urinaire)      | 10 µg         |      16 |     16 | 365 |         95.6 |     6 |   10 |    0 |            0   |
| AMK            | Amikacine (infections d'origine urinaire)        | 30 µg         |      18 |     18 | 365 |         95.9 |     4 |   11 |    0 |            0   |
| AMC            | Amoxicilline-acide clavulanique iv               | 20-10 µg      |      19 |     19 | 365 |         95.9 |     4 |   11 |    0 |            8.5 |

## Lecture

- accord médian : **93.3 %** (de 90.1 % à 95.9 %)
- total VME : **38** · total ME : **128** sur 5840 classements
- les antibiotiques les plus exposés sont ceux dont `S_min` et `R_lt` encadrent une zone étroite,
  ou dont les seuils tombent là où les zones mesurées sont les plus nombreuses ;
- un résultat dans la zone d'incertitude technique (colonne `dans_ATU_pct`) doit de toute façon
  être répété ou rendu comme incertain, conformément à EUCAST.
