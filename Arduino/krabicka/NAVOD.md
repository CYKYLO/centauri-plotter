# Krabička na Arduino

Je na Uno, redukci od zdroje 5 V se svorkami, kondenzátor a spoj s prodlužkou k servu.
Venkovní rozměr s víčkem: 95 × 88 × 40 mm, k tomu 13 mm podložka pod USB kabelem. **Je to jen podle modelu, vytištěná ani vyzkoušená není.**

## Než začneš tisknout

Změř a zkus tohle:

1. Desku Uno: má mít asi 68,6 × 53,3 mm.
2. Redukci se svorkami: vejde se do délky 38, šířky 15 a výšky 14 mm. Obchod rozměr neuvádí.
3. Magnetem z ledničky zkus místo na tiskárně, kam krabičku chceš dát. Když nedrží, použij oboustrannou pásku.

Koupit: **4 neodymové magnety Ø 10 × 3 mm** a stahovací pásky 2,5 mm.

## Tisk

| Díl | Čas a materiál (A1 mini, PETG, odhad sliceru) |
|---|---|
| `arduino_krabicka.stl` | asi 2 h, 55 g |
| `arduino_vicko.stl` | 1 h 17 min, 26 g |

- PETG, vrstva 0,2 mm, 3 stěny, **bez podpěr**. Díly nech ležet tak, jak jsou v souboru.
- Víčko leží nápisy dolů.

## Složení

Zdroj musí být venku ze zásuvky a USB odpojené.

1. Uno polož shora na čtyři kolíky, USB konektorem do velkého výřezu.
2. Zástrčku zdroje zasuň do redukce a polož je na dvě podložky vedle Una. Kabel dej do úzkého výřezu `5V`.
3. Redukci přichyť stahovací páskou 2,5 mm, protáhni ji tunelem v podložce.
4. Zapoj dráty podle tabulky.
5. Kabel k servu veď výřezem `SERVO` a páskou ho přitáhni ke kotvě hned za stěnou.
6. Zkontroluj + a −. Pak zacvakni víčko.
7. Zasuň USB kabel a zástrčku přitáhni páskou k podložce pod výřezem. Kabel se tak při kreslení nevytáhne.

| Odkud | Kam |
|---|---|
| svorka + | prodlužka, prostřední žíla (+5 V) |
| Uno, GND vedle pinu 13 | prodlužka, žíla mínus |
| svorka − | Uno, druhé GND vedle 5V |
| Uno, pin 9 | prodlužka, signál |
| kondenzátor | delší nožička do +, pruh s mínusem do − |

**Plus ze zdroje nikdy nepatří do Una.** Kulatá zdířka na Unu je schválně zakrytá, zdroj 5 V do ní nepatří.

## Magnety

1. Kapsy jsou zespodu ve dně. Magnety do nich přilep vteřinovým nebo epoxidovým lepidlem.
2. Nech lepidlo zaschnout, než krabičku přiložíš na tiskárnu. Jinak magnety zůstanou na plechu.
3. Krabičku dej na rovný plech mimo větrání, pohyblivé části a snímač filamentu.
4. Zkus, jestli drží i s kabely. Když klouže, přidej oboustrannou pásku.

## Otevření

Zatlač tenkým šroubovákem do okének na bocích a víčko zvedni.
