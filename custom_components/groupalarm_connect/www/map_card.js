// Einsatzkarte fürs Dashboard, einstellbar über die Oberfläche.

const OSM = "© OpenStreetMap-Mitwirkende";
const BKG = "© basemap.de / BKG";
const BASEMAP = (style) =>
  `https://sgx.geodatenzentrum.de/wmts_basemapde/tile/1.0.0/de_basemapde_web_raster_${style}/default/GLOBAL_WEBMERCATOR/{z}/{y}/{x}.png`;
const DARK = "invert(1) hue-rotate(180deg) brightness(0.9)";

const TILE_LAYERS = {
  osm: { label: "OpenStreetMap", attribution: OSM },
  osm_dark: { label: "OpenStreetMap dunkel", attribution: OSM, filter: DARK },
  basemap: { label: "Basemap (DE)", url: BASEMAP("farbe"), attribution: BKG },
  basemap_grey: { label: "Basemap grau (DE)", url: BASEMAP("grau"), attribution: BKG },
  basemap_dark: { label: "Basemap dunkel (DE)", url: BASEMAP("grau"), attribution: BKG, filter: DARK },
  basemap_binary: {
    label: "Basemap binär (DE)",
    url: BASEMAP("grau"),
    attribution: BKG,
    filter: "grayscale(1) contrast(4)",
  },
  satellite: {
    label: "VersaTiles Satellit",
    url: "https://tiles.versatiles.org/tiles/satellite/{z}/{x}/{y}",
    attribution: "© VersaTiles",
  },
};

const DWD_LAYERS = {
  none: "Kein DWD Layer",
  Niederschlagsradar: "Niederschlagsradar",
  "SF-Produkt": "Radarkomposit (SF), letzte 24 Stunden",
  "RADOLAN-RW": "Niederschlag der letzten Stunde",
  "RADOLAN-SQ": "Niederschlag der letzten 6 Stunden",
  Warnungen_Landkreise: "Wetterwarnungen auf Landkreisebene",
  Warnungen_Gemeinden: "Wetterwarnungen auf Gemeindeebene",
  Warnungen_Kueste: "Wetterwarnungen für Küstengebiete",
  Warnungen_Binnenseen: "Wetterwarnungen für Binnenseen",
  Blitzdichte: "Blitzdichte",
};

const limit = (tag, max) => (t) => parseFloat(t[tag]) <= max;
const limitQuery = (tag, max) =>
  `way[highway][${tag}](if:number(t["${tag}"])<=${max})`;
const WATER = ["fire_hydrant", "suction_point", "water_tank", "fire_water_pond"];

// Punkte aus OpenStreetMap, abgefragt über Overpass
const POI_LAYERS = {
  assembly_points: {
    label: "Sammelpunkte",
    icon: "mdi:account-group",
    color: "#2e7d32",
    query: ["nwr[emergency=assembly_point]"],
    match: (t) => t.emergency === "assembly_point",
  },
  water: {
    label: "Löschwasserentnahmestellen",
    icon: "mdi:fire-hydrant",
    color: "#c62828",
    query: [`nwr[emergency~"^(${WATER.join("|")})$"]`],
    match: (t) => WATER.includes(t.emergency),
  },
  defibrillators: {
    label: "Defibrillatoren",
    icon: "mdi:heart-flash",
    color: "#00897b",
    query: ["nwr[emergency=defibrillator]"],
    match: (t) => t.emergency === "defibrillator",
  },
  limit_2: {
    label: "Durchfahrt bis 2 m Höhe oder Breite",
    icon: "mdi:car-off",
    color: "#ef6c00",
    query: [limitQuery("maxheight", 2), limitQuery("maxwidth", 2)],
    match: (t) => limit("maxheight", 2)(t) || limit("maxwidth", 2)(t),
  },
  limit_3_8: {
    label: "Durchfahrt bis 3,8 m Höhe",
    icon: "mdi:truck-alert",
    color: "#ef6c00",
    query: [limitQuery("maxheight", 3.8)],
    match: limit("maxheight", 3.8),
  },
};
// Weiter draußen wären es zu viele Punkte für den öffentlichen Server.
const POI_MIN_ZOOM = 14;
const POI_MAX = 800;
const OVERPASS = [
  "https://overpass-api.de/api/interpreter",
  "https://overpass.private.coffee/api/interpreter",
];

const DEFAULTS = {
  tile_layer: "osm",
  dwd_layer: "none",
  layers: [],
  zoom: 16,
  height: 400,
  icon: "mdi:fire",
  icon_color: [0, 0, 0],
  show_home: true,
};

const LABELS = {
  entity: "Einsatzort (leer = alle Organisationen)",
  title: "Titel",
  tile_layer: "Kartenstil",
  dwd_layer: "DWD Layer",
  layers: "Zusätzliche Layer",
  zoom: "Zoomstufe",
  height: "Höhe",
  icon: "Symbol für den Einsatzort",
  icon_color: "Farbe des Symbols",
  show_home: "Zuhause anzeigen",
  geojson_url: "GeoJSON-URL",
};

const STYLE = `
  ha-card { overflow: hidden; height: 100%; }
  .map { isolation: isolate; background: var(--card-background-color, #ddd); }
  .marker { display: flex; align-items: flex-end; justify-content: center; }
  .marker ha-icon {
    --mdc-icon-size: 44px;
    filter: drop-shadow(0 0 2px #fff) drop-shadow(0 0 2px #fff);
  }
  .home ha-icon { --mdc-icon-size: 26px; color: #03a9f4; }
  .poi {
    display: flex; align-items: center; justify-content: center;
    border-radius: 50%; border: 1px solid #fff; color: #fff;
  }
  .note {
    padding: 4px 12px; font-size: 12px; color: var(--secondary-text-color, #666);
  }
  .poi ha-icon { --mdc-icon-size: 15px; display: flex; }
`;

const BASE = new URL(".", import.meta.url).href;
let leaflet;
const loadLeaflet = () =>
  // noConflict: andere Karten mit eigenem Leaflet nicht stören
  (leaflet ??= import(`${BASE}leaflet.js`).then(() => window.leaflet.noConflict()));

const options = (entries) => entries.map(([value, label]) => ({ value, label }));

class GroupalarmMapCard extends HTMLElement {
  static getStubConfig() {
    return { ...DEFAULTS };
  }

  static getConfigForm() {
    const select = (list, multiple) => ({
      select: { options: list, multiple, mode: multiple ? "list" : "dropdown" },
    });
    return {
      schema: [
        {
          name: "entity",
          selector: {
            entity: {
              filter: { integration: "groupalarm_connect", domain: "device_tracker" },
            },
          },
        },
        { name: "title", selector: { text: {} } },
        {
          name: "tile_layer",
          selector: select(options(Object.entries(TILE_LAYERS).map(([k, v]) => [k, v.label])), false),
        },
        { name: "dwd_layer", selector: select(options(Object.entries(DWD_LAYERS)), false) },
        {
          name: "layers",
          selector: select(
            options([
              ["seamap", "OpenSeaMap"],
              ...Object.entries(POI_LAYERS).map(([k, v]) => [k, `${v.label} (ab Zoomstufe ${POI_MIN_ZOOM})`]),
            ]),
            true
          ),
        },
        { name: "zoom", selector: { number: { min: 5, max: 19, step: 1, mode: "slider" } } },
        {
          name: "height",
          selector: {
            number: { min: 150, max: 1200, step: 10, mode: "box", unit_of_measurement: "px" },
          },
        },
        { name: "icon", selector: { icon: {} } },
        { name: "icon_color", selector: { color_rgb: {} } },
        { name: "show_home", selector: { boolean: {} } },
        { name: "geojson_url", selector: { text: { type: "url" } } },
      ],
      computeLabel: (field) => LABELS[field.name],
    };
  }

  setConfig(config) {
    this._config = { ...DEFAULTS, ...config };
    if (this._hass) this._build();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._build();
    else if (this._map) this._updateLocations();
  }

  connectedCallback() {
    this._timer = setInterval(() => this._refresh(), 5 * 60 * 1000);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
  }

  getCardSize() {
    return Math.ceil(this._config.height / 50);
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  async _build() {
    const config = this._config;
    const L = await loadLeaflet();
    // Die Einstellungen können sich inzwischen geändert haben.
    if (config !== this._config) return;
    this._map?.remove();
    this._resize?.disconnect();
    this._map = this._locationKey = this._poiBounds = this._dwd = undefined;

    const root = this.shadowRoot ?? this.attachShadow({ mode: "open" });
    const style = document.createElement("style");
    style.textContent = STYLE;
    const css = document.createElement("link");
    css.rel = "stylesheet";
    css.href = `${BASE}leaflet.css`;
    const loaded = new Promise((done) => (css.onload = css.onerror = done));
    const card = document.createElement("ha-card");
    if (config.title) card.header = config.title;
    const container = document.createElement("div");
    container.className = "map";
    container.style.height = `${config.height}px`;
    this._note = document.createElement("div");
    this._note.className = "note";
    this._note.textContent = "Zusätzliche Layer sind gerade nicht erreichbar.";
    this._note.hidden = true;
    card.append(container, this._note);
    root.replaceChildren(style, css, card);
    await loaded;
    if (config !== this._config) return;

    this._L = L;
    const map = (this._map = L.map(container, { maxZoom: 19 }));
    map.attributionControl.setPrefix(false);
    map.setView([this._hass.config.latitude, this._hass.config.longitude], config.zoom);

    await this._addTiles(config);
    if (config !== this._config) return;
    if (config.dwd_layer && config.dwd_layer !== "none") {
      this._dwd = L.tileLayer
        .wms("https://maps.dwd.de/geoserver/dwd/wms", {
          layers: config.dwd_layer,
          format: "image/png",
          transparent: true,
          version: "1.3.0",
          opacity: 0.6,
          attribution: "© Deutscher Wetterdienst",
        })
        .addTo(map);
    }
    if (config.layers.includes("seamap")) {
      L.tileLayer("https://tiles.openseamap.org/seamark/{z}/{x}/{y}.png", {
        maxZoom: 19,
        maxNativeZoom: 18,
        attribution: "© OpenSeaMap",
      }).addTo(map);
    }
    if (config.geojson_url) this._addGeoJson(config);

    const hasPois = config.layers.some((key) => POI_LAYERS[key]);
    this._pois = L.layerGroup([], { attribution: hasPois ? OSM : null }).addTo(map);
    this._locations = L.layerGroup().addTo(map);
    this._updateLocations();
    map.on("moveend", () => {
      clearTimeout(this._poiTimer);
      this._poiTimer = setTimeout(() => this._loadPois(), 600);
    });
    this._loadPois();
    // In noch verborgenen Reitern hat die Karte anfangs keine Größe.
    this._resize = new ResizeObserver(() => {
      const hidden = !map.getSize().x;
      map.invalidateSize();
      if (hidden && map.getSize().x) this._center();
    });
    this._resize.observe(container);
  }

  async _addTiles(config) {
    const layer = TILE_LAYERS[config.tile_layer] ?? TILE_LAYERS.osm;
    const url = layer.url ?? (await this._osmUrl());
    if (config !== this._config) return;
    this._tiles = this._L
      .tileLayer(url, {
        maxZoom: 19,
        maxNativeZoom: layer.url ? 18 : 19,
        attribution: layer.attribution,
        // OpenStreetMap lehnt Anfragen ohne Herkunft ab.
        ...(url.startsWith("https://tile.openstreetmap") && { referrerPolicy: "origin" }),
      })
      .addTo(this._map);
    if (layer.filter) this._tiles.getContainer().style.filter = layer.filter;
  }

  // Neuere Versionen von Home Assistant holen OpenStreetMap-Kacheln selbst.
  async _osmUrl() {
    try {
      const { token } = await this._hass.callWS({ type: "map_tiles/access_token" });
      return this._hass.hassUrl(`/api/map_tiles/raster/{z}/{x}/{y}.png?token=${token}`);
    } catch {
      return "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
    }
  }

  async _refresh() {
    if (!this._map) return;
    this._dwd?.setParams({ _: Date.now() });
    this._loadPois();
    const layer = TILE_LAYERS[this._config.tile_layer] ?? TILE_LAYERS.osm;
    // Der Zugang zu den Kacheln läuft nach einer halben Stunde ab.
    if (!layer.url) this._tiles?.setUrl(await this._osmUrl(), true);
  }

  async _addGeoJson(config) {
    try {
      const data = await (await fetch(config.geojson_url)).json();
      if (config !== this._config) return;
      this._L
        .geoJSON(data, {
          pointToLayer: (_, position) => this._L.circleMarker(position, { radius: 6 }),
        })
        .addTo(this._map);
    } catch (err) {
      console.warn("Groupalarm Einsatzkarte: GeoJSON nicht ladbar", err);
    }
  }

  _icon(className, icon, size, anchor, style = {}) {
    const element = document.createElement("div");
    element.className = className;
    Object.assign(element.style, { width: "100%", height: "100%", ...style });
    const symbol = document.createElement("ha-icon");
    symbol.icon = icon;
    element.append(symbol);
    return this._L.divIcon({
      html: element,
      className: "",
      iconSize: [size, size],
      iconAnchor: anchor,
    });
  }

  _updateLocations() {
    if (!this._locations) return;
    const { states, entities, config: home } = this._hass;
    const { entity, icon, icon_color: color, show_home } = this._config;
    const ids = entity
      ? [entity]
      : Object.values(entities)
          .filter(
            (e) =>
              e.platform === "groupalarm_connect" && e.entity_id.startsWith("device_tracker.")
          )
          .map((e) => e.entity_id);
    const places = ids
      .map((id) => [id, states[id]?.attributes])
      .filter(([, a]) => a?.latitude != null && a?.longitude != null)
      .map(([id, a]) => [id, a.latitude, a.longitude, a.friendly_name ?? id]);
    const key = JSON.stringify(places);
    if (key === this._locationKey) return;
    this._locationKey = key;
    this._points = places.map(([, lat, lon]) => [lat, lon]);

    this._locations.clearLayers();
    if (show_home) {
      this._L
        .marker([home.latitude, home.longitude], {
          icon: this._icon("marker home", "mdi:home", 26, [13, 13]),
          interactive: false,
        })
        .addTo(this._locations);
    }
    for (const [id, lat, lon, name] of places) {
      this._L
        .marker([lat, lon], {
          icon: this._icon("marker", icon, 44, [22, 41], { color: `rgb(${color})` }),
          title: name,
          zIndexOffset: 1000,
        })
        .on("click", () =>
          this.dispatchEvent(
            new CustomEvent("hass-more-info", {
              detail: { entityId: id },
              bubbles: true,
              composed: true,
            })
          )
        )
        .addTo(this._locations);
    }
    this._center();
  }

  _center() {
    if (this._points.length === 1) {
      this._map.setView(this._points[0], this._config.zoom);
    } else if (this._points.length) {
      this._map.fitBounds(this._points, { maxZoom: this._config.zoom, padding: [50, 50] });
    }
  }

  async _loadPois() {
    const config = this._config;
    const active = config.layers.map((key) => POI_LAYERS[key]).filter(Boolean);
    if (!active.length || !this._map) return;
    if (this._map.getZoom() < POI_MIN_ZOOM || !this._map.getSize().x) {
      this._pois.clearLayers();
      this._poiBounds = undefined;
      return;
    }
    // Nur neu abfragen, wenn der geladene Ausschnitt verlassen wird.
    if (this._poiBounds?.contains(this._map.getBounds())) return;
    const bounds = this._map.getBounds().pad(0.3);
    this._poiBounds = bounds;
    const box = [bounds.getSouth(), bounds.getWest(), bounds.getNorth(), bounds.getEast()]
      .map((value) => value.toFixed(5))
      .join(",");
    const query = `[out:json][timeout:15];(${active
      .flatMap((layer) => layer.query)
      .map((part) => `${part}(${box});`)
      .join("")});out tags center ${POI_MAX};`;

    const elements = await this._overpass(query);
    if (config !== this._config || bounds !== this._poiBounds) return;
    this._note.hidden = Boolean(elements);
    if (!elements) {
      // Neuer Versuch beim Verschieben oder mit der nächsten Aktualisierung
      this._poiBounds = undefined;
      return;
    }
    this._pois.clearLayers();
    for (const item of elements) {
      const layer = active.find((entry) => entry.match(item.tags ?? {}));
      const { lat, lon } = item.center ?? item;
      if (!layer || lat == null) continue;
      const { name, ref, maxheight, maxwidth } = item.tags;
      const limits = [maxheight && `Höhe ${maxheight} m`, maxwidth && `Breite ${maxwidth} m`];
      this._L
        .marker([lat, lon], {
          icon: this._icon("poi", layer.icon, 22, [11, 11], {
            background: layer.color,
            boxSizing: "border-box",
          }),
          title: [layer.label, name, ref, ...limits].filter(Boolean).join(" · "),
        })
        .addTo(this._pois);
    }
  }

  async _overpass(query) {
    for (const url of OVERPASS) {
      try {
        const response = await fetch(url, {
          method: "POST",
          body: new URLSearchParams({ data: query }),
          signal: AbortSignal.timeout(20000),
        });
        if (!response.ok) continue;
        const { elements, remark } = await response.json();
        // Bei Zeitüberschreitung kommt trotz Status 200 nur ein Hinweis.
        if (!remark) return elements;
      } catch {
        // nächster Server
      }
    }
    return undefined;
  }
}

if (!customElements.get("groupalarm-map-card")) {
  customElements.define("groupalarm-map-card", GroupalarmMapCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "groupalarm-map-card",
    name: "Groupalarm Einsatzkarte",
    description: "Einsatzort mit Wetter, Hydranten und mehr",
    preview: true,
  });
}
