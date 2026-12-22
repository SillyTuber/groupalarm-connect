# Groupalarm Connect für Home Assistant

Zeigt Einsatzdaten aus [GroupAlarm](https://www.groupalarm.com) als einzelne Entitäten in Home Assistant. Nur lesend: Es werden keine Rückmeldungen oder Alarme verschickt.

Inoffizielles Projekt, nicht von GroupAlarm. Name und Logo gehören GroupAlarm. **Kein Ersatz für Melder oder App**: Die Daten werden alle 30 Sekunden abgefragt.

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
| Verfügbare Kräfte | Aktuell verfügbare Personen |
| Neuer Alarm | Ereignis, löst je Alarm einmal aus |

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

Einsatzdaten können personenbezogen sein und landen im Verlauf von Home Assistant. Wenn du das nicht möchtest, schließe die Entitäten in der `recorder`-Konfiguration aus.
