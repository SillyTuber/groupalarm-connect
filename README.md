<div align="center">

<img src="custom_components/groupalarm_connect/brand/icon@2x.png" width="120" alt="GroupAlarm-Logo">

# Groupalarm Connect

**Einsatzdaten aus [GroupAlarm](https://www.groupalarm.com) in Home Assistant**

![Version](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FSillyTuber%2Fgroupalarm-connect%2Fmain%2Fcustom_components%2Fgroupalarm_connect%2Fmanifest.json&query=%24.version&label=version&cacheSeconds=300&color=4c9f02&style=for-the-badge)
![Home Assistant Integration](https://img.shields.io/badge/Home%20Assistant-Integration-41BDF5?style=for-the-badge&logo=homeassistant&logoColor=white)
![Ab Home Assistant 2026.3](https://img.shields.io/badge/HA-ab%202026.3-555?style=for-the-badge)
[![Marketplace](https://img.shields.io/badge/Marketplace-Add%20from%20link-2962FF?style=for-the-badge)](#installation)
[![Prüfungen](https://img.shields.io/github/actions/workflow/status/SillyTuber/groupalarm-connect/validate.yml?branch=main&label=Tests&cacheSeconds=300&style=for-the-badge&logo=githubactions&logoColor=white)](https://github.com/SillyTuber/groupalarm-connect/actions/workflows/validate.yml)
[![Lizenz MIT](https://img.shields.io/badge/License-MIT-007EC6?style=for-the-badge)](LICENSE)

[Installation](#installation) · [Einrichtung](#einrichtung) · [Entitäten](#entitäten) · [Beispiele](#beispiele) · [Fehler melden](https://github.com/SillyTuber/groupalarm-connect/issues)

<img src="docs/beispiel.png" width="850" alt="Geräteseite in Home Assistant mit Beispieldaten">

<sub>Beispiel mit erfundenen Einsatzdaten</sub>

</div>

## Was es kann

- 🚨 **Alarm auf einen Blick:** Stichwort, Meldung, Adresse, Alarmzeit und alarmierte Einheiten
- 🗺️ **Einsatzort auf der Karte**, dazu die Entfernung von deinem Zuhause
- 👥 **Rückmeldungen:** Zusagen, Absagen, offene und deine eigene
- ⚡ **Auslöser für Automationen:** Licht an, Durchsage oder Tor auf bei neuem Alarm
- 📅 **Terminkalender** deiner Organisation
- ✅ **Zusagen, absagen, Verfügbarkeit ändern** direkt aus Home Assistant (optional)

> [!IMPORTANT]
> **Kein Ersatz für Melder oder App.** Die Daten werden regelmäßig abgefragt und kommen dadurch etwas verzögert an.

Das Projekt stammt von einem Entwickler, ist aber mit KI-Unterstützung entstanden. Nicht der gesamte Code wurde von Hand geprüft.

## Installation

Du brauchst Home Assistant ab 2026.3 und ein normales GroupAlarm-Konto.

1. **Einstellungen → Marketplace → Add from link** öffnen und `SillyTuber/groupalarm-connect` eintragen
2. **Groupalarm Connect** installieren und Home Assistant neu starten

<details>
<summary>Home Assistant 2026.10 oder älter, oder Installation von Hand</summary>

- **HACS:** Dreipunkt-Menü → Benutzerdefinierte Repositories → URL dieses Repositorys, Typ **Integration**
- **Von Hand:** den Ordner `custom_components/groupalarm_connect` nach `config/custom_components/` kopieren und neu starten

</details>

## Einrichtung

1. In GroupAlarm unter **Profil → Sicherheit** einen API-Schlüssel erstellen
2. In Home Assistant **Einstellungen → Geräte & Dienste → Integration hinzufügen → Groupalarm Connect** wählen
3. Schlüssel eingeben, Organisationen und Abfrageintervall festlegen

### Abfrageintervall

Standard sind **10 Sekunden**, möglich sind 5 bis 300. Ändern kannst du es jederzeit bei der Integration über **Konfigurieren** (Zahnrad).

> [!NOTE]
> GroupAlarm erlaubt höchstens **500 API-Anfragen pro Minute**.

Pro Abfrage gehen bei einer Organisation etwa vier Anfragen raus, je weitere Organisation zwei mehr. Bei einer Organisation sind das rund 24 pro Minute mit 10 Sekunden und 48 mit 5 Sekunden. Nutzt du GroupAlarm noch mit anderen Programmen über die API, stell das Intervall lieber höher.

## Entitäten

Pro Organisation gibt es ein Gerät. Angezeigt wird der neueste laufende Alarm, sonst der zuletzt beendete.

**Alarm**

| Entität | Inhalt |
|---|---|
| Alarm aktiv | An, solange ein Alarm läuft |
| Neuer Alarm | Ereignis, löst je Alarm einmal aus |
| Stichwort | Name des Einsatzes |
| Meldung | Alarmtext, ungekürzt im Attribut `text` |
| Priorität | Schweregrad, dazu Stufe und Farbe als Attribute |
| Alarmzeit | Beginn, dazu Alarm-ID und Ende als Attribute |
| Alarmierte Einheiten | Einheiten, Labels und Szenarien |
| Adresse | Einsatzadresse |
| Einsatzort | Punkt für die Karte |
| Entfernung | Luftlinie von deinem Zuhause |

**Rückmeldungen und Organisation**

| Entität | Inhalt |
|---|---|
| Zusagen, Absagen, Offen | Anzahl der Rückmeldungen |
| Meine Rückmeldung | Zugesagt, abgesagt, offen oder nicht alarmiert |
| Verfügbare Kräfte | Aktuell verfügbare Personen, Untergruppen eingerechnet |
| Termine | Kalender der Organisation, alle 15 Minuten aktualisiert |

**Steuerung (ab Werk deaktiviert)**

| Entität | Wirkung |
|---|---|
| Alarm zusagen, Alarm absagen | Sendet deine Rückmeldung, nur nutzbar, solange ein Alarm läuft |
| Ich bin verfügbar | Ändert deine Verfügbarkeit, nur für diese Organisation |

Diese drei **ändern echte Daten in GroupAlarm**, und deine Organisation plant damit. Zum Einschalten die Entität auf der Geräteseite öffnen → Zahnrad → **Aktiviert**.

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

- Dein API-Schlüssel bleibt in deinem Home Assistant und wird nur an GroupAlarm geschickt. Jeder nutzt seinen eigenen.
- Einsatzdaten können personenbezogen sein und landen im Verlauf von Home Assistant. Wenn du das nicht möchtest, schließe die Entitäten in der `recorder`-Konfiguration aus.

---

<sub>Inoffizielles Projekt, nicht von GroupAlarm. Der Code steht unter der [MIT-Lizenz](LICENSE), Name und Logo gehören GroupAlarm und sind davon ausgenommen.</sub>
