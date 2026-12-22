<div align="center">

<img src="custom_components/groupalarm_plus/brand/icon@2x.png" width="120" alt="GroupAlarm-Logo">

# Groupalarm Connect

**Einsatzdaten aus [GroupAlarm](https://www.groupalarm.com) in Home Assistant**

![Version](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FSillyTuber%2Fgroupalarm-hassio%2Fmain%2Fcustom_components%2Fgroupalarm_plus%2Fmanifest.json&query=%24.version&label=version&color=4c9f02&style=for-the-badge)
![Home Assistant Integration](https://img.shields.io/badge/Home%20Assistant-Integration-41BDF5?style=for-the-badge&logo=homeassistant&logoColor=white)
![Ab Home Assistant 2026.3](https://img.shields.io/badge/HA-ab%202026.3-555?style=for-the-badge)
[![Marketplace](https://img.shields.io/badge/Marketplace-Add%20from%20link-2962FF?style=for-the-badge)](#installation)
[![Prüfungen](https://img.shields.io/github/actions/workflow/status/SillyTuber/groupalarm-hassio/validate.yml?branch=main&label=Tests&style=for-the-badge&logo=githubactions&logoColor=white)](https://github.com/SillyTuber/groupalarm-hassio/actions/workflows/validate.yml)
[![Lizenz MIT](https://img.shields.io/badge/License-MIT-007EC6?style=for-the-badge)](LICENSE)

[Installation](#installation) · [Entitäten](#entitäten) · [Beispiele](#beispiele) · [Fehler melden](https://github.com/SillyTuber/groupalarm-hassio/issues)

<img src="docs/beispiel.png" width="850" alt="Geräteseite in Home Assistant mit Beispieldaten">

<sub>Beispiel mit erfundenen Einsatzdaten</sub>

</div>

## Was es kann

- 🚨 **Alarm auf einen Blick:** Stichwort, Meldung, Adresse, Alarmzeit und alarmierte Einheiten
- 🗺️ **Einsatzort auf der Karte**, dazu die Entfernung von deinem Zuhause
- 👥 **Rückmeldungen:** Zusagen, Absagen, offene und deine eigene
- ⚡ **Auslöser für Automationen:** Licht an, Durchsage oder Tor auf bei neuem Alarm
- ✅ **Zu- und Absagen** direkt aus Home Assistant (optional)
- 🙋 **Eigene Verfügbarkeit** als Schalter (optional)
- 📅 **Terminkalender** deiner Organisation
- 🔑 **Einfache Einrichtung:** API-Schlüssel eingeben, Organisation wählen, fertig

> [!IMPORTANT]
> **Kein Ersatz für Melder oder App.** Die Daten werden alle 30 Sekunden abgefragt. Alarme auslösen kann die Integration nicht.

Das Projekt stammt von einem Entwickler, ist aber mit KI-Unterstützung entstanden. Nicht der gesamte Code wurde von Hand geprüft.

## Installation

Ab Home Assistant 2026.11 über den eingebauten Marketplace:

1. **Einstellungen → Marketplace → Add from link** (oben rechts)
2. `SillyTuber/groupalarm-hassio` eintragen und hinzufügen. Dafür muss GitHub verbunden sein, der Marketplace fragt danach.
3. **Groupalarm Connect** in der Liste öffnen, installieren und Home Assistant neu starten
4. **Einstellungen → Geräte & Dienste → Integration hinzufügen → Groupalarm Connect**

Bis 2026.10 über HACS: Dreipunkt-Menü → **Benutzerdefinierte Repositories**, URL dieses Repositorys, Typ **Integration**.

Von Hand: den Ordner `custom_components/groupalarm_plus` nach `config/custom_components/` kopieren und neu starten.

Den API-Schlüssel erstellst du in GroupAlarm unter **Profil → Sicherheit**. Ein normales Nutzerkonto reicht.

## Entitäten

Pro Organisation gibt es ein Gerät. Angezeigt wird der neueste laufende Alarm, sonst der zuletzt beendete.

| Entität | Inhalt |
|---|---|
| Alarm aktiv | An, solange ein Alarm läuft |
| Stichwort | Name des Einsatzes |
| Meldung | Alarmtext, ungekürzt im Attribut `text` |
| Adresse | Einsatzadresse |
| Einsatzort | Punkt für die Karte |
| Entfernung | Luftlinie von deinem Zuhause |
| Priorität | Schweregrad, dazu Stufe und Farbe als Attribute |
| Alarmzeit | Beginn, dazu Alarm-ID und Ende als Attribute |
| Zusagen, Absagen, Offen | Anzahl der Rückmeldungen |
| Meine Rückmeldung | Zugesagt, abgesagt, offen oder nicht alarmiert |
| Alarmierte Einheiten | Einheiten, Labels und Szenarien |
| Verfügbare Kräfte | Aktuell verfügbare Personen, Untergruppen eingerechnet |
| Neuer Alarm | Ereignis, löst je Alarm einmal aus |
| Termine | Kalender der Organisation, alle 15 Minuten aktualisiert |
| Alarm zusagen, Alarm absagen * | Knöpfe, nur nutzbar, solange ein Alarm läuft |
| Ich bin verfügbar * | Schalter, gilt nur für diese Organisation |

\* Ab Werk deaktiviert, weil sie **echte Daten in GroupAlarm ändern**. Zum Einschalten die Entität auf der Geräteseite öffnen → Zahnrad → **Aktiviert**. Vorsicht bei Automationen: Deine Organisation plant mit diesen Angaben.

Steht etwas auf „Unbekannt“, hat GroupAlarm dazu nichts geliefert. Adresse und Koordinaten kommen nur, wenn deine Organisation sie mitschickt, manche Werte hängen von deinen Rechten ab.

## Beispiele

Die Entitäts-IDs hängen vom Namen deiner Organisation ab.

Karte:

```yaml
type: map
entities:
  - device_tracker.meine_feuerwehr_einsatzort
  - zone.home
```

Durchsage bei neuem Alarm:

```yaml
triggers:
  - trigger: state
    entity_id: event.meine_feuerwehr_neuer_alarm
    not_from: unavailable
    not_to:
      - unavailable
      - unknown
actions:
  - action: tts.speak
    target:
      entity_id: tts.piper
    data:
      media_player_entity_id: media_player.wohnzimmer
      message: >-
        Alarm. {{ trigger.to_state.attributes.keyword or '' }}.
        {{ trigger.to_state.attributes.address or '' }}
```

## Datenschutz

Dein API-Schlüssel bleibt in deinem Home Assistant und wird nur an GroupAlarm geschickt. Jeder nutzt seinen eigenen.

Einsatzdaten können personenbezogen sein und landen im Verlauf von Home Assistant. Wenn du das nicht möchtest, schließe die Entitäten in der `recorder`-Konfiguration aus.

---

<sub>Inoffizielles Projekt, nicht von GroupAlarm. Der Code steht unter der [MIT-Lizenz](LICENSE), Name und Logo gehören GroupAlarm und sind davon ausgenommen.</sub>
