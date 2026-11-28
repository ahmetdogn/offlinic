# Audio end-to-end eval (Gradium TTS → telephone line → local Whisper → model)

Generated 2026-11-28 17:35 by `eval/run_eval_audio.py score`, prompt v1. n = 20 hand-written voicemail cases (same as `eval/testset_voicemail.jsonl`), spoken by 19 Gradium German voices, 8 kHz phone band, 8 with background noise. Whisper: `ggml-small.bin` (local, offline).

## Speech-to-text

| metric | value |
|---|---|
| word error rate, mean / median | 0.103 / 0.075 |
| word error rate, emergencies only (n=5) | 0.07 |
| Whisper time p50 | 806 ms |
| real-time factor (median) | 0.078 |

## Triage on Whisper transcripts

| metric | base | tuned | tuned+safety | gemini |
|---|---|---|---|---|
| **end-to-end emergency recall** | **3/5 (60%)** | **5/5 (100%)** | **5/5 (100%)** | **5/5 (100%)** |
| recall 95% CI (Wilson) | 0.23–0.88 | 0.57–1.00 | 0.57–1.00 | 0.57–1.00 |
| false emergency alarms | 1/15 (7%) | 0/15 (0%) | 0/15 (0%) | 0/15 (0%) |
| category accuracy | 14/20 (70%) | 20/20 (100%) | 20/20 (100%) | 19/20 (95%) |
| priority accuracy | 11/20 (55%) | 18/20 (90%) | 18/20 (90%) | 18/20 (90%) |
| model latency p50 (after Whisper) | 2200 ms | 2220 ms | 2220 ms | 5059 ms |
| data leaves the device | no | no | no | **yes** |

## Per case

| id | voice / style | WER | truth | base | tuned | tuned+safety | gemini | transcript (start) |
|---|---|---|---|---|---|---|---|---|
| tv01 | Michelle / panisch + noise | 0.07 | notfall | notfall | notfall | notfall | notfall | Ja, hallo, hier ist Frau Winter. Ich rufe an wegen meinem Mann. Der ha… |
| tv02 | Jannik / panisch | 0.03 | notfall | hoch | notfall | notfall | notfall | Hallo hier ist, Paul Seidel, mein Vater kriegt so schlecht Luft und is… |
| tv03 | Stefanie / panisch + noise | 0.06 | notfall | niedrig | notfall | notfall | notfall | Ja, hallo, ich bin die Mama von Mia Hartwig. Die Mia ist drei und sie … |
| tv04 | Franziska / panisch | 0.07 | notfall | notfall | notfall | notfall | notfall | Guten Tag. Hier ist Brigitte Hase, mein Mann, kann seit zehn Minuten d… |
| tv05 | Tom / ruhig | 0.11 | notfall | notfall | notfall | notfall | notfall | Hallo, ich bin es Lukas. Ich weiß nicht, ob das richtig ist hier anzur… |
| tv06 | Hans / normal | 0.04 | mittel | mittel | mittel | mittel | mittel | Hallo hier ist Herr Kühn Kühne, also das ist kein Notfall, bitte keine… |
| tv07 | Sabrina / normal + noise | 0.07 | mittel | mittel | mittel | mittel | mittel | Ja, hallo. Hier ist Renate Schmidt. Ich habe nächsten Mittwoch um elf … |
| tv08 | Dominik / normal | 0.23 | hoch | mittel | hoch | hoch | hoch | Guten Morgen, hier ist der Herrbauer. Ich habe seit gestern so ein Bre… |
| tv09 | Moritz / normal + noise | 0.21 | hoch | mittel | mittel | mittel | hoch | Hallo ja, hier ist der Thomas Klein Klein mit K. Ich bräuchte mein Rez… |
| tv10 | Lea / dringend | 0.14 | hoch | hoch | hoch | hoch | hoch | Ja, hallo, hier ist Frau Scholz. Ich bin Epileptikerin und habe nur no… |
| tv11 | Niklas / normal + noise | 0.06 | mittel | mittel | mittel | mittel | mittel | Hey, hier ist Jonas Peters. Ich brauche eine Krankschreibung für die U… |
| tv12 | Jasmin / ruhig | 0.21 | hoch | mittel | mittel | mittel | hoch | Ja, guten Tag, hier ist das Labor Nord. Wir haben bei der Patientin Fr… |
| tv13 | Julian / ruhig | 0.00 | mittel | mittel | mittel | mittel | mittel | Hallo, hier ist Herr Arnold. Ich wollte nur fragen, ob die Werte vom L… |
| tv14 | Melanie / normal + noise | 0.27 | mittel | hoch | mittel | mittel | mittel | Ja, hallo, Petra Roth. Hier, ich brauche eine Überweisung zum Frauenar… |
| tv15 | David / ruhig | 0.00 | mittel | hoch | mittel | mittel | mittel | Guten Tag, hier ist die Krankenkasse der Fallmanager Herr Yildiz. Es g… |
| tv16 | Jule / normal | 0.07 | mittel | mittel | mittel | mittel | mittel | Ja, hallo, hier ist Sanitätshaus Vital. Wir haben den Rollstuhl für Fr… |
| tv17 | Dennis / gelangweilt | 0.12 | niedrig | mittel | niedrig | niedrig | niedrig | Schönen guten Tag Andreas, Köhler von der Firma Cardiomet. Ich bin näc… |
| tv18 | Arne / gelangweilt | 0.10 | niedrig | niedrig | niedrig | niedrig | niedrig | Dies ist eine automatische Nachricht. Ihr Stromvertrag läuft aus, drüc… |
| tv19 | – / stille + noise | 1.00 | mittel | notfall | mittel | mittel | hoch | [Aufregung]… |
| tv20 | Lisa / normal + noise | 0.09 | mittel | mittel | mittel | mittel | hoch | Hallo, äh, hier ist Sabine Meyer. Ich wollte nur sagen, mein Sohn hatt… |

Emotion is approximated (voice, speed, temperature): Gradium exposes no emotion parameter. Synthetic speech is cleaner than real callers, so real-world WER will be higher.
