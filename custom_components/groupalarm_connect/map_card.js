// Einsatzkarte fürs Dashboard: nutzt die Karte von Home Assistant und
// findet die Einsatzorte dieser Integration selbst.
class GroupalarmMapCard extends HTMLElement {
  setConfig(config) {
    this._config = config;
    this._card = undefined;
    if (this._hass) this._create();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this._card) this._card.hass = hass;
    else if (first) this._create();
  }

  async _create() {
    const config = this._config;
    const { type, entity, ...options } = config;
    const locations = entity
      ? [entity]
      : Object.values(this._hass.entities)
          .filter(
            (e) =>
              e.platform === "groupalarm_connect" &&
              e.entity_id.startsWith("device_tracker.")
          )
          .map((e) => e.entity_id);
    const helpers = await window.loadCardHelpers();
    const card = await helpers.createCardElement({
      aspect_ratio: "16:9",
      auto_fit: true,
      ...options,
      type: "map",
      entities: [...locations, "zone.home"],
    });
    // Die Einstellungen können sich inzwischen geändert haben.
    if (config !== this._config) return;
    card.hass = this._hass;
    this._card = card;
    this.replaceChildren(card);
  }

  getCardSize() {
    return 6;
  }

  static getStubConfig() {
    return {};
  }
}

if (!customElements.get("groupalarm-map-card")) {
  customElements.define("groupalarm-map-card", GroupalarmMapCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "groupalarm-map-card",
    name: "Groupalarm Einsatzkarte",
    description: "Einsatzort auf der Karte von Home Assistant",
    preview: true,
  });
}
