// SPDX-License-Identifier: GPL-3.0-or-later
/*
  Bench test for the pen servo, holder v4e. Arduino Uno + MG90S. Serial Monitor at 115200:
    + and - = turn by 1 degree until the lever is exactly horizontal    s = direction test, the lever must go UP
    h = done, prints the three numbers for tuzka.cfg and unlocks        v = horizontal    d = pen down    n = pen up
    t = three times down and up    x = stop    ? = status
  Wiring: signal -> pin 9, servo plus -> + of a separate 5 V supply, servo minus -> GND next to pin 13, supply minus -> the other GND.

  Zvedani tuzky servem - zkouska na stole, drzak v4 (tuzka v krytu na vedeni)
  NE PRO v3: tam by packa pri 50 stupnich dolu narazila do krytu.
  Arduino Uno + servo MG90S

  ZAPOJENI
    signal serva (oranzovy nebo zluty)  -> pin 9
    plus serva   (cerveny)              -> +5 V ze zdroje, NE z Arduina
    minus serva  (hnedy nebo cerny)     -> GND na Arduinu
    minus zdroje                        -> druhe GND na Arduinu

  POLOHA: drz servo jako v krytu, nastojato, hridel vlevo dole, packa miri dozadu (od tebe).

  OVLADANI
    Nastroje -> Seriovy monitor, rychlost 115200. Napis pismeno a Enter:
      + a - = pootocit o 1 stupen, az je packa presne vodorovne
      s = zkusit smer (packa popojede o 15 stupnu NAHORU a vrati se)
      h = hotovo, packa je vodorovne a smer sedi (odemkne pohyb)
      v = zpatky do vodorovne polohy
      d = tuzka dolu        n = tuzka nahoru
      t = trikrat dolu a nahoru
      x = zastavit          ? = vypsat stav
*/
#include <Servo.h>

// ----- Tohle muzes menit -----
const byte PIN_SERVA = 9;
int        STRED  = 82;         // uhel serva, kdyz je packa vodorovne; doladi se znaky + a -
const int  SMER   = -1;         // kdyz packa pri zkousce s popojede DOLU, zmen znamenko
const int  NAHORU = 32;         // naklon packy nad vodorovnou, vic nez 36 ne: jezdec by tlacil do horniho dorazu
const int  DOLU   = 50;         // naklon pod vodorovnou; jezdec si sedne na spodni doraz uz asi pri 49
const int  RYCHLOST    = 200;   // stupnu za sekundu
const int  PULS_MIN    = 500;   // mikrosekundy pro 0 stupnu
const int  PULS_MAX    = 2400;  // mikrosekundy pro 180 stupnu
// -----------------------------

const int KROK_MS = 10;
const int PAUZA_MS = 500;

Servo servo;
// naklon packy od vodorovne, nahoru je plus
float poloha = 0;
float cil = 0;
bool odemceno = false;
byte zbyva = 0;              // kolik pohybu jeste ceka
bool zkouskaSmeru = false;
bool jede = false;
unsigned long minuly = 0;
unsigned long stojiOd = 0;

int naPuls(float naklon) {
  float uhel = constrain(STRED + SMER * naklon, 0, 180);
  return PULS_MIN + (int)((PULS_MAX - PULS_MIN) * uhel / 180.0 + 0.5);
}

void jed(float uhel) {
  cil = uhel;
  jede = true;
}

void zastav() {
  cil = poloha;
  zbyva = 0;
  zkouskaSmeru = false;
  jede = false;
}

void vypisStav() {
  Serial.print(F("Naklon "));
  Serial.print((int)round(poloha));
  Serial.print(F(", STRED "));
  Serial.print(STRED);
  Serial.print(F(", SMER "));
  Serial.print(SMER);
  Serial.println(odemceno ? F(", odemceno") : F(", zamceno"));
}

void povel(char c) {
  if (c == '\n' || c == '\r' || c == ' ') return;
  if (c == 'x') { zastav(); Serial.println(F("Stop")); return; }
  if (c == '?') { vypisStav(); return; }
  if (jede || zbyva > 0) { Serial.println(F("Jeste jede, pockej nebo dej x")); return; }

  if (c == '+' || c == '-') {
    if (odemceno || poloha != 0) { Serial.println(F("Jde to jen vodorovne a pred h")); return; }
    STRED = constrain(STRED + (c == '+' ? 1 : -1), 75, 105);
    servo.writeMicroseconds(naPuls(poloha));
    vypisStav();
  } else if (c == 's') {
    if (poloha != 0) { Serial.println(F("Nejdriv v = vodorovne")); return; }
    Serial.println(F("Packa ma popojet NAHORU"));
    zkouskaSmeru = true;
    zbyva = 1;
    jed(15);
  } else if (c == 'h') {
    odemceno = true;
    Serial.println(F("Odemceno: d = dolu, n = nahoru, v = vodorovne, t = trikrat"));
    Serial.print(F("Do tuzka.cfg opis: variable_stred: "));
    Serial.print(STRED);
    Serial.print(F("  variable_smer: "));
    Serial.print(SMER);
    Serial.print(F("  initial_angle: "));
    Serial.println(STRED + SMER * NAHORU);
  } else if (c == 'v') {
    Serial.println(F("Vodorovne"));
    jed(0);
  } else if (c == 'n') {
    if (!odemceno) { Serial.println(F("Zamceno. Nejdriv s = smer, pak h = hotovo")); return; }
    Serial.println(F("Nahoru"));
    jed(NAHORU);
  } else if (c == 'd' || c == 't') {
    if (!odemceno) { Serial.println(F("Zamceno. Nejdriv s = smer, pak h = hotovo")); return; }
    if (c == 't' && poloha != NAHORU) { Serial.println(F("Nejdriv n = nahoru")); return; }
    Serial.println(c == 'd' ? F("Dolu") : F("Trikrat dolu a nahoru"));
    if (c == 't') zbyva = 5;
    jed(-DOLU);
  } else {
    Serial.println(F("Neznam. Pouzij + - s h v d n t x ?"));
  }
}

void setup() {
  Serial.begin(115200);
  servo.writeMicroseconds(naPuls(0));  // hned prvni povel je "vodorovne"
  servo.attach(PIN_SERVA, PULS_MIN, PULS_MAX);
  Serial.println(F("Servo je uprostred a ceka."));
  Serial.println(F("1) Nasad packu co nejvic vodorovne, dolad znaky + a - a prisroubuj ji."));
  Serial.println(F("2) Napis s, packa ma jet nahoru. 3) Kdyz sedi, napis h."));
}

void loop() {
  if (Serial.available()) povel(Serial.read());

  unsigned long ted = millis();
  if (ted - minuly < (unsigned long)KROK_MS) return;
  minuly = ted;

  if (jede) {
    float krok = RYCHLOST * KROK_MS / 1000.0;
    if (fabs(cil - poloha) <= krok) {
      poloha = cil;
      jede = false;
      stojiOd = ted;
      if (zbyva == 0) Serial.println(F("Hotovo"));
    } else {
      poloha += cil > poloha ? krok : -krok;
    }
    servo.writeMicroseconds(naPuls(poloha));
  } else if (zbyva > 0 && ted - stojiOd >= (unsigned long)PAUZA_MS) {
    zbyva--;
    if (zkouskaSmeru) { zkouskaSmeru = false; jed(0); }
    else jed(poloha == -DOLU ? NAHORU : -DOLU);
  }
}
