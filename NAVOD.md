# Centauri Plotter: kreslení perem na Elegoo Centauri Carbon

[English version](README.md)

Kryt hlavy s místem pro pero, servo na jeho zvedání, povely pro tiskárnu a plugin do OrcaSliceru. Pero nebo tužka zůstává v držáku i při tisku. Kreslí se text, obrázky, fotky a SVG.

## Než začneš

- **Tiskárna musí mít systém [COSMOS](https://github.com/OpenCentauri/cosmos) (Klipper) od OpenCentauri.** S původním systémem Elegoo to nefunguje.
- Kryt je pro Centauri Carbon 1 s jednotkou CANVAS. Na jiné tiskárně soubory nepoužívej.
- **Je to amatérský projekt vyzkoušený na jediné tiskárně**, a ta má jiné než původní motory. Většina rozměrů je z počítačového modelu. Díly ať před použitím zkontroluje někdo, kdo se v tom vyzná. Používáš je na vlastní riziko.
- **V předních rozích zbývá mezi krytem a rámem podle modelu jen asi 0,2 mm.** Bez `domu.cfg` s nasazeným krytem nikdy nenajížděj domů ani netiskni.
- Kryt nemá díl pro snímač původního krytu. Tiskárna po zapnutí napíše „Front cover has fallen off!“.

| Vyzkoušené na jedné tiskárně | Nevyzkoušené |
|---|---|
| složení v4e, servo, kabel v krytu | pauza, pokračování a zrušení kreslení (jen simulace) |
| najetí domů s krytem | výměna barev |
| čtverec 30 × 30 mm a krátký text | tisk filamentem, chlazení a stříhání s tímhle krytem a perem |
| | vložka na náplň Parker, krabička na Arduino |

## Co je kde

| Složka | Obsah |
|---|---|
| `Tiskarna povely` | `domu.cfg` (bezpečné najetí domů) a `tuzka.cfg` (servo) |
| `Arduino` | zkušební program, firmware Klipper pro Uno, krabička |
| `Orca plugin` | plugin Plotter a jeho zdrojové soubory |
| `Kontrola po aktualizaci.command` | kontrola tiskárny po aktualizaci, jen čte |

**Tištěné díly držáku jsou jen na MakerWorldu: [Pen Plotter Cover for Elegoo Centauri Carbon 1](https://makerworld.com/en/models/3998257-pen-plotter-cover-for-elegoo-centauri-carbon-1).** Kryt je úprava modelu [Elegoo Centauri Carbon 1 CANVAS Toolhead Cover](https://makerworld.com/en/models/3334469-elegoo-centauri-carbon-1-canvas-toolhead-cover) od autora Timmy a jeho licence nedovoluje dávat soubory jinam.

## Co koupit

| Věc | Počet |
|---|---|
| Arduino Uno (ATmega328P) a USB kabel | 1 |
| servo MG90S s páčkovým šroubkem a 2 samořeznými šroubky (asi 2 × 8 mm, nejvýš 10 mm) | 1 |
| zdroj 5 V, aspoň 2 A, a redukce se svorkami + a − | 1 |
| prodlužka kabelu serva, 3 žíly, tak dlouhá, aby prošla kabelovým řetězem | 1 |
| elektrolytický kondenzátor mezi + a − zdroje (obvykle 470 až 1000 µF, aspoň 10 V), doporučený | 1 |
| šroubek M3 × 6 se zapuštěnou hlavou: 4 na kryt, 2 na vedení | 6 |
| šroubek M3 × 8 se zapuštěnou hlavou na destičku pera, delší ne | 2 |
| nízká mosazná vložka M3, průměr 4,2 mm, délka nejvýš 3 mm | 4 |
| šroubek do plastu asi 2,6 mm, délka 10 až 16 mm, na držák ventilátoru (stačí původní) | 2 |
| pružinka z propisky, průměr do 4,8 mm, délka asi 25 mm | 1 |
| pero nebo tužka, průměr 7 až 8,6 mm, **délka do 80 mm** | 1 |
| nylon (PA) na tisk, asi 80 g | |

Ventilátor 5020 použiješ původní. Dál potřebuješ páječku na vložky a tenký křížový šroubovák (dřík do 4 mm, délka aspoň 7 cm).

## 1. Tisk

Tiskni z projektů 3MF, mají nastavené smrštění nylonu 98,5 %. Pro jiný materiál ho změň.

1. **Deska 1, zkušební kousek.** Zkus na něm servo, šroubky a konektor. Když nesedí, kryt netiskni.
2. **Deska 2, kryt. Podpěry jsou v projektu vypnuté a kryt je potřebuje, zapni nebo nakresli si je.** Patří ven: pod desku vedení, před kanál, mezi bloky serva, do kapsy a boční drážky, pod levý konec horní příčky a pod tenkou stěnu vlevo nahoře. **Uvnitř vzduchového kanálu žádné být nesmí**, hlídá to díl „Support blocker“, nemaž ho.
3. **Deska 3, malé díly.** Bez podpěr. Páčky a vedení jsou ve třech vůlích, použiješ od každého jednu.

## 2. Zapojení

Zapojuj, jen když je zdroj venku ze zásuvky a USB odpojené.

![Zapojení](obrazky/zapojeni.png)

| Odkud | Kam |
|---|---|
| servo, signál (oranžový nebo žlutý) | pin 9 na Arduinu |
| servo, plus (červený) | svorka + zdroje 5 V, **nikdy ne do Arduina** |
| servo, minus (hnědý nebo černý) | GND na Arduinu vedle pinu 13 |
| svorka − zdroje | druhé GND na Arduinu vedle 5V |
| kondenzátor | delší nožička na +, strana s pruhem na − |

Konektor serva jde nasadit i obráceně. Servo se pak nehýbe, tak hlídej barvy.

## 3. Nastavení serva na stole

Každé servo je jiné. **Čísla v `tuzka.cfg` platí jen pro jedno konkrétní servo, změř si svoje.**

1. V Arduino IDE nahraj `Arduino/tuzka_servo/tuzka_servo.ino` a otevři Sériový monitor, rychlost 115200. Potom zapoj zdroj. Servo najede doprostřed.
2. Drž servo nastojato, hřídel dole. Když se díváš přímo na hřídel, páčka má mířit vodorovně doleva (`obrazky/packa_na_servu.png`). Nasaď nejtěsnější páčku, která jde natlačit, a přišroubuj ji. Dolaď znaky `+` a `-`.
3. Napiš `s`. Páčka má popojet **nahoru**. Když jede dolů, změň v programu znaménko u `SMER`, nahraj ho a začni znovu.
4. Napiš `h`. Program vypíše tři čísla: `variable_stred`, `variable_smer` a `initial_angle`. **Opiš si je.**
5. Napiš `t`, páčka třikrát sjede a vyjede. Nakonec `v`, zůstane vodorovně.

## 4. Složení

Tiskárna je vypnutá a vychladlá, kryt je mimo hlavu.

1. Zatav vložky: 2 do jezdce, 2 do desky krytu. Musí být v rovině nebo kousek pod ní.
2. Navlékni jezdce na vedení **shora**, patka vedení patří dolů. Vyber nejtěsnější vedení, po kterém jezdec sjede vlastní vahou.
3. Vedení přišroubuj na desku dvěma M3 × 6. Hlavy musí být celé pod povrchem a jezdec musí volně jezdit.
4. Pružinku dej do šachty v jezdci a nahoře ji nasaď na kolík.
5. Kabel serva protáhni kapsou a otvorem v její pravé stěně. Jezdce zvedni asi o 6 až 9 mm, vlož servo zepředu s páčkou vodorovně a jezdce pusť. Kolík páčky má být v kapse jezdce.
6. Servo přitáhni zleva dvěma samořeznými šroubky, jen zlehka: spodní s páčkou vodorovně, horní s páčkou dole (`d`).
7. Odpoj zdroj i USB. Ventilátor zasuň zezadu na dva kolíky a přitáhni ho držákem, dva šroubky shora. Do samotného ventilátoru žádný šroubek nepatří.
8. Kabel zatlač do drážky v pravém boku. Okénkem ho vrať dovnitř, za ventilátorem nahoru a otvorem ve střeše ven. **Z boku nesmí nikde vyčnívat.**
9. Kryt nasaď **bez síly** a přitáhni čtyřmi M3 × 6 křížem. Když nedosedá, hledej, co překáží. Kabely nesmí být přiskřípnuté.
10. Pero vlož až po prvním najetí domů. Zasouvá se zespodu a drží ho destička. Hrot má být asi 4 mm **pod** tryskou, když je jezdec dole.

**Potom při vypnuté tiskárně projeď hlavou rukou celý okraj se zavřenými dvířky.** Hlavně oba přední rohy, místo střihu filamentu a kabely. Když se cokoli dotkne, motory nepouštěj.

## 5. Klipper do Arduina

Zkušební program nahraď firmwarem Klipper. Servo přitom nesmí mít proud.

- **Mac:** nainstaluj `avrdude` (`brew install avrdude`) a v Terminálu ve složce projektu spusť `bash "Arduino/klipper_uno/Nahrat do Arduina.command"`. Potvrď slovem `ano`.
- **Jinde:** `avrdude -c arduino -p atmega328p -P PORT -b 115200 -D -U flash:w:klipper_uno.hex:i`, místo `PORT` dej port Arduina.

Firmware je sestavený z [Kalico](https://github.com/KalicoCrew/kalico), verze `122c70c8c04bed1c97f316b76650bdfdc192b7ab`, kterou měl COSMOS `d7c8da0df1`. Pro jinou verzi ho sestav znovu: stáhni zdroj té verze, zkopíruj do něj `klipper_uno.config` jako `.config` a spusť `make olddefconfig` a `make`.

## 6. Povely do tiskárny

Dělej to, jen když tiskárna netiskne a zdroj serva je odpojený.

1. Zazálohuj `printer.cfg`.
2. Zapoj Arduino do USB tiskárny a zjisti jeho cestu: `ls /dev/serial/by-id/`.
3. V `tuzka.cfg` přepiš tři místa označená `ZMEN / CHANGE`: cestu, `initial_angle` a dvojici `variable_stred` a `variable_smer`.
4. Nahraj `domu.cfg` a `tuzka.cfg` do složky k `printer.cfg`.
5. Do `printer.cfg` přidej pod ostatní `[include ...]`, ale nad blok `SAVE_CONFIG`, v tomhle pořadí:
   ```
   [include domu.cfg]
   [include tuzka.cfg]
   ```
6. Restartuj Klipper. Dej prsty pryč a zapoj zdroj 5 V. **Servo hned skočí nahoru.**
7. Zvedni hlavu vysoko a spusť `TUZKA_TEST`. Servo se dvakrát spustí a zvedne.

**První najetí domů:** bez pera. Hlavu posuň rukou doprostřed, nesmí stát úplně vlevo ani vpravo. Měj ruku u vypínače. Hlava má jet dopředu, 6 cm zpátky, teprve potom doprava, na střed a znovu dopředu, nakonec Z.

Když tiskárna při najíždění zastaví moc brzy, hledej nejdřív tření nebo překážku. Citlivost nárazu (`driver_SGTHRS`) je pro každou tiskárnu a motory jiná, proto tu žádná není.

## 7. Plugin

1. V OrcaSliceru otevři **Soubor > Pluginy**, zvol instalaci místního pluginu, vyber `Orca plugin/centauri_plotter_any.py` a aktivuj ho. Vyzkoušené v Orce 2.5.5.
2. Povol mu zápis do složky Stažené. Nahoře přibude záložka **Plotter**.
3. Zadej adresu tiskárny, najdeš ji na jejím displeji.

Poloha hrotu je přednastavená podle modelu: 22,4 mm vlevo a 32,8 mm před tryskou. Kreslí se s tryskou 2 mm nad papírem. Pero dosáhne na plochu asi 233 × 223 mm.

## 8. První kreslení

1. Papír polož rovně tam, kde je v náhledu. Hlava ať nestojí u kraje.
2. Vyber **Test** (čtverec 30 × 30 mm) a **Odeslat do tiskárny**.
3. Na displeji potvrď, že je papír vložený. Tiskárna najede domů a hned kreslí. **Buď u toho.**
4. Změř, kde čtverec vyšel, a rozdíl zadej v části **Upřesnit podle nakresleného testu**.

Servo pero spustí na začátku a zvedne na konci. Mezi čarami zvedá osa Z.

## Pozor

- **Bez proudu nebo signálu stlačí pružinka pero asi 4 mm pod trysku.** Před vypnutím tiskárny, serva nebo Arduina pero vyndej nebo zvedni hlavu.
- Při tisku filamentem smí pero zůstat v držáku, jen když je zvednuté. Při tisku jednotlivých kusů po sobě („podle objektu“) ho vyndej. Na tiskárně to vyzkoušené není, poprvé buď u toho.
- Při kreslení nevytahuj USB Arduina.
- Soubory musí začínat `plotter_`, podle toho tiskárna pozná kreslení. Nepřejmenovávej je.
- **Po každé aktualizaci** tiskárny nebo Orcy spusť ve složce projektu `python3 "Kontrola po aktualizaci.command"`, ještě před najetím domů. Nic nemění, jen vedle sebe uloží zálohu `printer.cfg`. Tu nikam nedávej, patří jen tvojí tiskárně.

## Jak to odebrat

Sundej kryt. Z `printer.cfg` smaž oba přidané řádky `[include ...]` a restartuj Klipper.

## Licence a zdroje

Autor: Automatic Centauri Plotter.

Obsah téhle složky je pod [GPL-3.0](LICENSE). Tištěný kryt sem nepatří, má vlastní licenci na MakerWorldu.

- Kryt vychází z modelu od autora Timmy (MakerWorld, Standard Digital File License – Community Use).
- Zjednodušené obrysy hlavy a rámu v simulaci pluginu jsou podle [OpenCentauri CAD](https://github.com/OpenCentauri/cad) (GPL-3.0).
- Firmware je Kalico (GPL-3.0), povely navazují na COSMOS (GPL-3.0).
