# Ambilight Follow

Ein Leitlicht, dem Lampen folgen, mit einem Schalter pro Lampe, ob sie gerade folgt. Gedacht als Ersatz für eine HA-Lichtgruppe, wenn einzelne Lampen sich zeitweise ausklinken sollen.

## Was es macht

- **Leitlicht** (`light.<name>`): Ein Befehl (An/Aus, Helligkeit, Farbe, Weißton, Übergang) geht an alle Lampen, die gerade folgen. Der Zustand des Leitlichts wird wie bei einer Gruppe aus den folgenden Lampen abgeleitet.
  - Das Attribut `entity_id` nennt wie bei einer Lichtgruppe die Lampen, die gerade folgen. Integrationen, die Gruppenmitglieder lesen (z. B. Room Night Light), sehen so die einzelnen Lampen.
  - Der Weißton-Bereich (`min/max_color_temp_kelvin`) ist der Bereich, den alle folgenden Lampen können: größter Minimalwert, kleinster Maximalwert, begrenzt auf 1000–10000 K. Meldet keine Lampe einen Bereich oder überschneiden sich die Bereiche nicht, gilt 1000–10000 K. Anders als bei einer HA-Gruppe (Vereinigung der Bereiche) bietet der Regler so keine Werte an, die einzelne Lampen nicht zeigen können.
- **Schalter je Lampe** (`switch.<name>_<lampe>_follow`): Aus heißt, die Lampe ignoriert das Leitlicht. Der Zustand bleibt über Neustarts erhalten. Schaltest du eine Lampe wieder auf „folgt“, übernimmt sie sofort den aktuellen Zustand der anderen.
- **Alle folgen wieder** (`ambilight_follow.follow_all`, Knopf `button.<name>_everyone_follows`): schaltet alle Lampen wieder auf „folgt“ und gleicht sie an. Passt gut auf einen langen Tastendruck an der Fernbedienung.
- Szenen, die Lampen einzeln setzen, ändern nichts am „folgt“-Zustand. Weitergegeben werden nur Befehle, die an das Leitlicht gehen.

## Einrichtung

*Einstellungen → Geräte & Dienste → Integration hinzufügen → Ambilight Follow*, einen Namen vergeben (z. B. „Ambilight Living Room“). Danach über **Lampe hinzufügen** jede Lampe als eigenen Untereintrag ergänzen. Der Name bestimmt die Entity-IDs.

Ersetzt du eine bestehende Gruppe, entferne sie zuerst, damit das Leitlicht ihre Entity-ID bekommt (Szenen, Dashboards und Automationen, die `light.<name>` nutzen, funktionieren dann weiter).

### Mehrzonen-Lampen

Eine Lampe wie die Govee H1771 nimmt das Leitlicht als ganz normale Lampe entgegen. Das Zerlegen in Farbe für das Nachtlicht und einen Farbverlauf für die Wand übernimmt deren eigene Integration ([Govee BLE Zones](https://github.com/finnwessel/ha-govee-ble-zones), Licht „Ambilight“).

### Beispiel: langer Tastendruck stellt alles zurück

```yaml
triggers:
  - trigger: event
    event_type: zha_event
    event_data: { device_ieee: "00:11:22:33:44:55:66:77", command: off_hold }
actions:
  - action: ambilight_follow.follow_all
    target: { entity_id: light.ambilight_living_room }
```

## Entwicklung

```bash
pip install -r requirements_test.txt && pytest
```
