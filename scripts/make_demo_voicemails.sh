#!/usr/bin/env bash
# Generate the six stage-demo voicemails offline with macOS TTS (say), as 16 kHz mono WAV.
# All callers, names and numbers are fictional. Output: app/demo/voicemails/<nn>_<caller>_<case>.wav
# Voice names like "Flo" exist in many languages: always name the German variant explicitly,
# otherwise `say` reads the German script with an English voice (Whisper then detects English).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="$ROOT/app/demo/voicemails"
mkdir -p "$OUT"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

make() {  # make <file stem> <voice> <rate wpm> <text>
  local stem="$1" voice="$2" rate="$3" text="$4"
  say -v "$voice" -r "$rate" -o "$TMP/$stem.aiff" "$text"
  ffmpeg -nostdin -loglevel error -y -i "$TMP/$stem.aiff" -ac 1 -ar 16000 -c:a pcm_s16le "$OUT/$stem.wav"
  echo "ok  $stem.wav ($(ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 "$OUT/$stem.wav" | cut -c1-4) s)"
}

make "01_+49 171 4826193_notfall_brustschmerz" Anna 185 \
  "Ja hallo, hier ist Becker, Monika Becker. Ähm, mein Mann, der Klaus, der hat seit ungefähr einer halben Stunde so einen Druck auf der Brust, das zieht in den linken Arm, und er schwitzt ganz stark. Er sagt, es geht schon, aber ich hab Angst. Bitte rufen Sie mich ganz schnell zurück, null eins sieben eins, vier acht zwei sechs, eins neun drei."

make "02_+49 152 3390417_rezept" "Grandpa (German (Germany))" 170 \
  "Guten Tag, Hans Wegener hier, geboren am dritten März neunzehnhundertzweiundfünfzig. Ich bräuchte bitte wieder ein Rezept für mein Metformin, die tausend Milligramm. Ich hab noch für etwa eine Woche. Ich hole es dann am Donnerstag ab. Vielen Dank."

make "03_+49 160 7712045_termin_absage" "Sandy (German (Germany))" 190 \
  "Hallo, hier ist Lena Hoffmann. Ich habe morgen um zehn Uhr dreißig einen Termin bei Frau Doktor Albers, den muss ich leider absagen, mein Sohn ist krank. Können Sie mir bitte einen neuen Termin nächste Woche geben? Danke, tschüss."

make "04_+49 89 41120567_pharma" "Reed (German (Germany))" 185 \
  "Guten Morgen, mein Name ist Daniel Krüger von der Firma Medivera Pharma, Außendienst. Ich würde gern nächste Woche vorbeikommen und Ihnen unser neues Präparat zur Blutdrucksenkung vorstellen, ich bringe auch Muster mit. Rufen Sie mich gern zurück."

make "05_+49 30 99887766_spam" "Eddy (German (Germany))" 200 \
  "Herzlichen Glückwunsch! Ihre Praxis wurde ausgewählt. Sie haben einen Gutschein über fünfhundert Euro für Praxisbedarf gewonnen. Drücken Sie jetzt die Eins oder rufen Sie unsere kostenlose Hotline an, um Ihren Gewinn zu sichern."

make "06_+49 176 2203318_kein_notfall" "Flo (German (Germany))" 185 \
  "Hallo, hier ist Jonas Peters. Also, das ist jetzt kein Notfall, keine Sorge. Ich hatte letzte Woche diese Brustschmerzen beim Sport, das war ja abgeklärt und alles in Ordnung. Ich wollte nur fragen, ob der Arztbrief vom Kardiologen schon bei Ihnen angekommen ist. Danke."

ls -lh "$OUT"
