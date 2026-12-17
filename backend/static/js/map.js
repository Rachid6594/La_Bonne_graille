/*
 * Cartes du site public : MapLibre GL JS + tuiles OpenFreeMap (gratuites, sans clé).
 * Module ES : "maplibre-gl" est résolu par l'import map de templates/_maplibre.html
 * (MapLibre 6 n'est plus distribué qu'en module).
 */
import * as maplibregl from 'maplibre-gl';

var BUILDINGS_LAYER_ID = 'graillemap-buildings-3d';
var PITCH_3D = 55;
var PIN_SIZE = 34; // pixels CSS
var COLOR_PATTERN = /^#[0-9a-fA-F]{6}$/;
var DEFAULT_COLOR = '#2436F5';

// OpenFreeMap : on garde les repères OSM utiles (monuments, gares, hôpitaux…) pour s'orienter,
// et on retire seulement la restauration / boissons qui doublonnent GrailleMap.
var FOOD_POI_CLASSES = ['fast_food', 'cafe', 'bar', 'beer', 'ice_cream', 'alcohol_shop'];
var FOOD_POI_SUBCLASSES = [
  'restaurant', 'fast_food', 'food_court', 'cafe', 'bar', 'pub', 'biergarten',
  'nightclub', 'ice_cream', 'bbq'
];

function hideBasemapPois(map) {
  var foodFilter = [
    'all',
    ['!', ['in', ['get', 'class'], ['literal', FOOD_POI_CLASSES]]],
    ['!', ['in', ['get', 'subclass'], ['literal', FOOD_POI_SUBCLASSES]]]
  ];
  var layers = map.getStyle().layers || [];
  for (var i = 0; i < layers.length; i++) {
    var layer = layers[i];
    if (layer['source-layer'] !== 'poi') continue;
    var existing = map.getFilter(layer.id);
    map.setFilter(layer.id, existing ? ['all', existing, foodFilter] : foodFilter);
  }
}

function safeColor(color) {
  return COLOR_PATTERN.test(color) ? color : DEFAULT_COLOR;
}

// Icônes SVG des catégories, chargées une seule fois chacune.
var iconCache = {};
function loadIcon(url) {
  if (!iconCache[url]) {
    iconCache[url] = new Promise(function (resolve) {
      var image = new Image();
      image.onload = function () { resolve(image); };
      image.onerror = function () { resolve(null); };
      image.src = url;
    });
  }
  return iconCache[url];
}

// PNG / fichiers media : l'illustration seule. SVG bibliothèque : pastille blanche + anneau.
function isRasterIcon(url) {
  return /\.png(\?|$)/i.test(url || '') || (
    (url || '').indexOf('/media/') !== -1 && !/\.svg(\?|$)/i.test(url || '')
  );
}

function drawPin(color, icon, pixelRatio, bare) {
  var size = (bare ? PIN_SIZE + 10 : PIN_SIZE) * pixelRatio;
  var canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  var ctx = canvas.getContext('2d');
  if (bare) {
    if (icon) {
      var scale = Math.min(size / icon.width, size / icon.height);
      var w = icon.width * scale;
      var h = icon.height * scale;
      ctx.drawImage(icon, (size - w) / 2, (size - h) / 2, w, h);
    }
    return ctx.getImageData(0, 0, size, size);
  }
  var radius = size / 2 - 2 * pixelRatio;
  ctx.beginPath();
  ctx.arc(size / 2, size / 2, radius, 0, 2 * Math.PI);
  ctx.fillStyle = '#ffffff';
  ctx.fill();
  ctx.lineWidth = 3 * pixelRatio;
  ctx.strokeStyle = safeColor(color);
  ctx.stroke();
  if (icon) {
    var side = size * 0.68;
    ctx.drawImage(icon, (size - side) / 2, (size - side) / 2, side, side);
  }
  return ctx.getImageData(0, 0, size, size);
}

// Les images « pin|couleur|adresse de l'icône » sont créées à la demande, une fois par combinaison.
// MapLibre 6 : seul le « resolver » peut fournir une image manquante (l'événement styleimagemissing ne le peut plus).
// Il est synchrone : on pose d'abord l'anneau seul, puis l'icône une fois le SVG chargé.
function registerPinImages(map) {
  map.setMissingStyleImageResolver(function (id) {
    if (id.indexOf('pin|') !== 0 || map.hasImage(id)) return;
    var parts = id.split('|');
    var color = parts[1];
    var url = parts.slice(2).join('|');
    var bare = isRasterIcon(url);
    var ratio = Math.min(Math.ceil(window.devicePixelRatio || 1), 3);
    map.addImage(id, drawPin(color, null, ratio, bare), { pixelRatio: ratio });
    if (!url) return;
    loadIcon(url).then(function (icon) {
      if (icon && map.hasImage(id)) map.updateImage(id, drawPin(color, icon, ratio, bare));
    });
  });
}

var SVG_NS = 'http://www.w3.org/2000/svg';

// Textes des boutons de MapLibre en français (bulles d'aide et lecteurs d'écran).
// Même liste que backoffice/src/lib/map-locale.ts : garder les deux identiques.
var MAP_LOCALE_FR = {
  'AttributionControl.ToggleAttribution': 'Afficher les sources de la carte',
  'AttributionControl.MapFeedback': 'Signaler une erreur sur la carte',
  'FullscreenControl.Enter': 'Plein écran',
  'FullscreenControl.Exit': 'Quitter le plein écran',
  'GeolocateControl.FindMyLocation': 'Me localiser',
  'GeolocateControl.LocationNotAvailable': 'Position indisponible',
  'LogoControl.Title': 'Logo MapLibre',
  'Map.Title': 'Carte',
  'Marker.Title': 'Repère',
  'NavigationControl.ResetBearing': 'Remettre le nord en haut',
  'NavigationControl.ZoomIn': 'Zoomer',
  'NavigationControl.ZoomOut': 'Dézoomer',
  'Popup.Close': 'Fermer',
  'GlobeControl.Enable': 'Vue globe',
  'GlobeControl.Disable': 'Vue à plat',
  'TerrainControl.Enable': 'Afficher le relief',
  'TerrainControl.Disable': 'Masquer le relief',
  'CooperativeGesturesHandler.WindowsHelpText': 'Ctrl + molette pour zoomer sur la carte',
  'CooperativeGesturesHandler.MacHelpText': '⌘ + molette pour zoomer sur la carte',
  'CooperativeGesturesHandler.MobileHelpText': 'Deux doigts pour déplacer la carte'
};

// Note GrailleMap : mêmes mots que apps/core/templatetags/graillemap.py, de 1 à 5.
var RATING_WORDS = ['À éviter', 'Bof', 'Correct', 'Très bon', 'Ça graille\u00a0!'];

function ratingWord(value) {
  var level = Math.min(Math.max(Math.round(value), 1), 5);
  return RATING_WORDS[level - 1];
}

// Calebasse pleine, même dessin que templates/_calebasse.html.
var CALEBASSE = [
  ['path', { d: 'M9.5 2.6c-1 1.1 1 1.9 0 3.2M14.5 2.6c-1 1.1 1 1.9 0 3.2', stroke: '#c9b6a2', 'stroke-width': '1.4', 'stroke-linecap': 'round', fill: 'none' }],
  ['path', { d: 'M4.6 11.5c.5-2.9 3.6-4.8 7.4-4.8s6.9 1.9 7.4 4.8z', fill: '#f2a32c' }],
  ['circle', { cx: '9.4', cy: '9.6', r: '1', fill: '#2436F5' }],
  ['circle', { cx: '14.2', cy: '9.1', r: '.85', fill: '#5f9b45' }],
  ['path', { d: 'M2.5 11.5h19c0 5-4.3 9-9.5 9s-9.5-4-9.5-9z', fill: '#a0602a' }],
  ['path', { d: 'M5 14c1.8 1.1 4.3 1.7 7 1.7s5.2-.6 7-1.7', stroke: '#c98a4b', 'stroke-width': '1.2', fill: 'none', 'stroke-linecap': 'round' }]
];

function calebasseIcon() {
  var svg = document.createElementNS(SVG_NS, 'svg');
  svg.setAttribute('class', 'calebasse');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  CALEBASSE.forEach(function (shape) {
    var node = document.createElementNS(SVG_NS, shape[0]);
    Object.keys(shape[1]).forEach(function (name) { node.setAttribute(name, shape[1][name]); });
    svg.appendChild(node);
  });
  return svg;
}

function pinElement(color, icon) {
  var bare = isRasterIcon(icon);
  var element = document.createElement('div');
  element.className = bare ? 'pin pin--bare' : 'pin';
  if (!bare) element.style.borderColor = safeColor(color);
  if (icon) {
    var image = document.createElement('img');
    image.src = icon;
    image.alt = '';
    element.appendChild(image);
  }
  element.setAttribute('aria-hidden', 'true');
  return element;
}

function firstSymbolLayerId(map) {
  var layers = map.getStyle().layers;
  for (var i = 0; i < layers.length; i++) {
    if (layers[i].type === 'symbol') return layers[i].id;
  }
  return undefined;
}

// Renvoie les ids des couches de bâtiments en relief, en ajoute une si le style n'en a pas.
function ensureBuildings3d(map) {
  var extrusions = map.getStyle().layers.filter(function (layer) {
    return layer.type === 'fill-extrusion';
  });
  if (extrusions.length) {
    return extrusions.map(function (layer) { return layer.id; });
  }
  if (!map.getSource('openmaptiles')) return [];
  map.addLayer({
    id: BUILDINGS_LAYER_ID,
    type: 'fill-extrusion',
    source: 'openmaptiles',
    'source-layer': 'building',
    minzoom: 14,
    paint: {
      'fill-extrusion-color': '#e3d7c6',
      'fill-extrusion-height': ['coalesce', ['get', 'render_height'], 4],
      'fill-extrusion-base': ['coalesce', ['get', 'render_min_height'], 0],
      'fill-extrusion-opacity': 0.85
    }
  }, firstSymbolLayerId(map));
  return [BUILDINGS_LAYER_ID];
}

/*
 * Vue de la carte : un fond (Plan, Relief, Satellite) et un mode (2D ou 3D), combinables.
 * La boussole de MapLibre remettait la carte à plat sans pouvoir revenir en 3D : elle est remplacée
 * par un vrai interrupteur 2D/3D. Tous les boutons suivent l'état réel, même quand on incline la
 * carte à la main.
 *   2D : carte à plat ; Relief ajoute l'ombrage du terrain, Satellite les images aériennes.
 *   3D : carte inclinée ; Plan et Relief montrent les bâtiments en volume, Relief et Satellite
 *        posent la carte sur le terrain.
 */
var PITCH_THRESHOLD = 10; // en dessous, la carte est considérée à plat
var TERRAIN_EXAGGERATION = 1.5;
var BASEMAP_STORAGE_KEY = 'graillemap.fond';
var SATELLITE_SOURCE = 'graillemap-satellite';
var SATELLITE_LAYER = 'graillemap-satellite';
var HILLSHADE_SOURCE = 'graillemap-hillshade';
var HILLSHADE_LAYER = 'graillemap-hillshade';
var TERRAIN_SOURCE = 'graillemap-terrain';

// Adresses des tuiles Relief et Satellite (réglages Django, balise <script id="map-config">).
var MAP_CONFIG = (function () {
  var node = document.getElementById('map-config');
  if (!node) return {};
  try {
    return JSON.parse(node.textContent) || {};
  } catch (error) {
    return {};
  }
})();

var STYLE_LIGHT = MAP_CONFIG.styleUrl || 'https://tiles.openfreemap.org/styles/liberty';
var STYLE_DARK = MAP_CONFIG.darkStyleUrl || 'https://tiles.openfreemap.org/styles/dark';

var BASEMAPS = [
  { id: 'plan', label: 'Plan', available: true },
  { id: 'nuit', label: 'Nuit', available: true },
  { id: 'relief', label: 'Relief', available: Boolean(MAP_CONFIG.terrainTiles) },
  { id: 'satellite', label: 'Satellite', available: Boolean(MAP_CONFIG.satelliteTiles) }
].filter(function (basemap) { return basemap.available; });

function styleForBasemap(id) {
  return id === 'nuit' ? STYLE_DARK : STYLE_LIGHT;
}

function storedBasemap() {
  var id = null;
  try {
    id = window.localStorage.getItem(BASEMAP_STORAGE_KEY);
  } catch (error) {
    // stockage indisponible (navigation privée) : fond par défaut
  }
  return BASEMAPS.some(function (basemap) { return basemap.id === id; }) ? id : 'plan';
}

function storeBasemap(id) {
  try {
    window.localStorage.setItem(BASEMAP_STORAGE_KEY, id);
  } catch (error) {
    // sans importance : le choix ne sera simplement pas retenu
  }
}

// Première couche de routes ou de bâtiments : l'ombrage du relief passe dessous.
function firstLayerAbove(map, sourceLayers) {
  var layers = map.getStyle().layers;
  for (var i = 0; i < layers.length; i++) {
    if (sourceLayers.indexOf(layers[i]['source-layer']) !== -1 || layers[i].type === 'symbol') {
      return layers[i].id;
    }
  }
  return undefined;
}

// Ajoute les sources et couches des fonds Relief et Satellite, masquées au départ.
function addBasemapLayers(map) {
  if (MAP_CONFIG.satelliteTiles && !map.getSource(SATELLITE_SOURCE)) {
    map.addSource(SATELLITE_SOURCE, {
      type: 'raster',
      tiles: [MAP_CONFIG.satelliteTiles],
      tileSize: 256,
      maxzoom: 19,
      attribution: MAP_CONFIG.satelliteAttribution
    });
    // Sous les noms de rues et de quartiers, qui restent lisibles par-dessus les images.
    map.addLayer({
      id: SATELLITE_LAYER,
      type: 'raster',
      source: SATELLITE_SOURCE,
      layout: { visibility: 'none' }
    }, firstSymbolLayerId(map));
  }
  if (MAP_CONFIG.terrainTiles && !map.getSource(TERRAIN_SOURCE)) {
    // Deux sources identiques : MapLibre conseille de ne pas partager celle du terrain et de l'ombrage.
    var dem = {
      type: 'raster-dem',
      tiles: [MAP_CONFIG.terrainTiles],
      tileSize: 256,
      maxzoom: 15,
      encoding: 'terrarium',
      attribution: MAP_CONFIG.terrainAttribution
    };
    map.addSource(HILLSHADE_SOURCE, dem);
    map.addSource(TERRAIN_SOURCE, Object.assign({}, dem));
    map.addLayer({
      id: HILLSHADE_LAYER,
      type: 'hillshade',
      source: HILLSHADE_SOURCE,
      layout: { visibility: 'none' },
      paint: {
        'hillshade-exaggeration': 0.6,
        'hillshade-shadow-color': '#5a4632',
        'hillshade-highlight-color': '#fffaf0'
      }
    }, firstLayerAbove(map, ['transportation', 'building']));
  }
}

function createMapView(map, pitch3d, hooks) {
  hooks = hooks || {};
  var state = { basemap: storedBasemap(), threeD: map.getPitch() > PITCH_THRESHOLD };
  var buildingLayers = [];
  var ready = false;
  var listeners = [];

  function setVisible(layerId, visible) {
    if (map.getLayer(layerId)) map.setLayoutProperty(layerId, 'visibility', visible ? 'visible' : 'none');
  }

  function apply() {
    if (!ready) return;
    var satellite = state.basemap === 'satellite';
    setVisible(SATELLITE_LAYER, satellite);
    setVisible(HILLSHADE_LAYER, state.basemap === 'relief');
    // En satellite, les toits sont déjà sur les images : pas de bâtiments en volume.
    buildingLayers.forEach(function (layerId) { setVisible(layerId, state.threeD && !satellite); });
    var wantTerrain = state.threeD && state.basemap !== 'plan' && state.basemap !== 'nuit'
      && Boolean(map.getSource(TERRAIN_SOURCE));
    if (wantTerrain && !map.getTerrain()) {
      map.setTerrain({ source: TERRAIN_SOURCE, exaggeration: TERRAIN_EXAGGERATION });
    } else if (!wantTerrain && map.getTerrain()) {
      map.setTerrain(null);
    }
  }

  function notify() {
    listeners.forEach(function (render) { render(state); });
  }

  function afterStyleLoad() {
    hideBasemapPois(map);
    if (hooks.onStyleReady) hooks.onStyleReady();
    buildingLayers = ensureBuildings3d(map);
    addBasemapLayers(map);
    ready = true;
    apply();
    notify();
  }

  // « pitch » est émis pendant l'inclinaison : la vue suit sans attendre la fin du mouvement.
  map.on('pitch', function () {
    var threeD = map.getPitch() > PITCH_THRESHOLD;
    if (threeD === state.threeD) return;
    state.threeD = threeD;
    apply();
    notify();
  });

  return {
    // À appeler au premier chargement du style.
    ready: function (layerIds) {
      addBasemapLayers(map);
      buildingLayers = layerIds;
      ready = true;
      apply();
    },
    toggle3d: function () {
      var to3d = !state.threeD;
      var bearing = map.getBearing();
      map.easeTo({
        pitch: to3d ? pitch3d : 0,
        bearing: to3d ? (Math.abs(bearing) < 1 ? -15 : bearing) : 0,
        duration: 800
      });
    },
    setBasemap: function (id) {
      if (id === state.basemap) return;
      var prevStyle = styleForBasemap(state.basemap);
      var nextStyle = styleForBasemap(id);
      state.basemap = id;
      storeBasemap(id);
      if (prevStyle !== nextStyle) {
        ready = false;
        if (map.getTerrain()) map.setTerrain(null);
        map.setStyle(nextStyle);
        map.once('style.load', afterStyleLoad);
        notify();
        return;
      }
      apply();
      notify();
    },
    // render(state) met à jour un bouton : appelé tout de suite puis à chaque changement.
    subscribe: function (render) {
      listeners.push(render);
      render(state);
    }
  };
}

function control(container) {
  return {
    onAdd: function () { return container; },
    onRemove: function () { container.remove(); }
  };
}

// Bouton 2D/3D placé dans les contrôles de la carte, sous le zoom.
function viewToggleControl(view) {
  var container = document.createElement('div');
  container.className = 'maplibregl-ctrl maplibregl-ctrl-group';
  var button = document.createElement('button');
  button.type = 'button';
  button.className = 'view-toggle';
  button.addEventListener('click', view.toggle3d);
  container.appendChild(button);
  view.subscribe(function (state) {
    button.textContent = state.threeD ? '2D' : '3D';
    button.title = state.threeD ? 'Passer en vue 2D' : 'Passer en vue 3D';
    button.setAttribute('aria-label', button.title);
  });
  return control(container);
}

// Choix du fond : Plan, Nuit, Relief, Satellite (ceux dont les tuiles sont configurées).
function basemapControl(view) {
  var container = document.createElement('div');
  container.className = 'maplibregl-ctrl maplibregl-ctrl-group basemap-switch';
  container.setAttribute('role', 'group');
  container.setAttribute('aria-label', 'Fond de carte');
  var buttons = BASEMAPS.map(function (basemap) {
    var button = document.createElement('button');
    button.type = 'button';
    button.textContent = basemap.label;
    button.dataset.basemap = basemap.id;
    button.addEventListener('click', function () { view.setBasemap(basemap.id); });
    container.appendChild(button);
    return button;
  });
  view.subscribe(function (state) {
    buttons.forEach(function (button) {
      var active = button.dataset.basemap === state.basemap;
      button.classList.toggle('is-active', active);
      button.setAttribute('aria-pressed', String(active));
    });
  });
  return control(container);
}

function addNavigation(map, view) {
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }));
  map.addControl(viewToggleControl(view));
  if (BASEMAPS.length > 1) map.addControl(basemapControl(view), 'top-left');
}

function showMessage(container, text) {
  var message = document.createElement('p');
  message.className = 'map-message';
  message.textContent = text;
  container.appendChild(message);
}

// Les noms viennent des utilisateurs : on passe par textContent, jamais par innerHTML.
function popupContent(props) {
  var root = document.createElement('div');
  root.className = 'popup';

  var title = document.createElement('a');
  title.className = 'popup-title';
  title.href = props.url;
  title.textContent = props.name;
  root.appendChild(title);

  var where = [props.district, props.city].filter(Boolean).join(', ');
  var meta = document.createElement('p');
  meta.className = 'popup-meta';
  meta.textContent = [props.category_name, where].filter(Boolean).join(', ');
  root.appendChild(meta);

  var rating = document.createElement('p');
  rating.className = 'popup-rating';
  if (props.review_count) {
    rating.appendChild(calebasseIcon());
    var word = document.createElement('strong');
    word.className = 'rating-word';
    word.textContent = ' ' + ratingWord(props.rating);
    rating.appendChild(word);
    rating.appendChild(document.createTextNode(
      ', ' + String(props.rating).replace('.', ',') + '/5 (' + props.review_count + ' avis)'
    ));
  } else {
    rating.textContent = "Pas encore d'avis";
  }
  root.appendChild(rating);

  return root;
}

function initHomeMap(container) {
  var initialBasemap = storedBasemap();
  var allPlaces = { type: 'FeatureCollection', features: [] };
  var placesLoaded = false;

  function addPlaceLayers() {
    if (map.getSource('places')) return;
    registerPinImages(map);
    map.addSource('places', {
      type: 'geojson',
      data: allPlaces,
      cluster: true,
      clusterRadius: 50,
      clusterMaxZoom: 15
    });
    map.addLayer({
      id: 'clusters',
      type: 'circle',
      source: 'places',
      filter: ['has', 'point_count'],
      paint: {
        'circle-color': '#1a1714',
        'circle-opacity': 0.85,
        'circle-radius': ['step', ['get', 'point_count'], 16, 10, 21, 50, 27],
        'circle-stroke-width': 2,
        'circle-stroke-color': '#ffffff'
      }
    });
    map.addLayer({
      id: 'cluster-count',
      type: 'symbol',
      source: 'places',
      filter: ['has', 'point_count'],
      layout: {
        'text-field': ['get', 'point_count_abbreviated'],
        'text-font': ['Noto Sans Bold'],
        'text-size': 13
      },
      paint: { 'text-color': '#ffffff' }
    });
    map.addLayer({
      id: 'places',
      type: 'symbol',
      source: 'places',
      filter: ['!', ['has', 'point_count']],
      layout: {
        'icon-image': ['concat', 'pin|', ['get', 'color'], '|', ['get', 'icon']],
        'icon-allow-overlap': true,
        'icon-ignore-placement': true
      }
    });
    map.addLayer({
      id: 'place-labels',
      type: 'symbol',
      source: 'places',
      filter: ['!', ['has', 'point_count']],
      minzoom: 14,
      layout: {
        'text-field': ['get', 'name'],
        'text-font': ['Noto Sans Regular'],
        'text-size': 12,
        'text-offset': [0, 1.6],
        'text-anchor': 'top'
      },
      paint: { 'text-color': '#1a1714', 'text-halo-color': '#ffffff', 'text-halo-width': 1.5 }
    });
  }

  var map = new maplibregl.Map({
    container: container,
    locale: MAP_LOCALE_FR,
    style: styleForBasemap(initialBasemap),
    center: [parseFloat(container.dataset.lng), parseFloat(container.dataset.lat)],
    zoom: parseFloat(container.dataset.zoom),
    pitch: PITCH_3D,
    bearing: -15,
    maxPitch: 70
  });
  var view = createMapView(map, PITCH_3D, { onStyleReady: addPlaceLayers });
  addNavigation(map, view);
  map.addControl(new maplibregl.GeolocateControl({ positionOptions: { enableHighAccuracy: true } }));

  map.on('load', function () {
    hideBasemapPois(map);
    addPlaceLayers();
    view.ready(ensureBuildings3d(map));

    if (placesLoaded) return;
    placesLoaded = true;
    fetch(container.dataset.source)
      .then(function (response) {
        if (!response.ok) throw new Error(response.status);
        return response.json();
      })
      .then(function (data) {
        allPlaces = data;
        var source = map.getSource('places');
        if (source) source.setData(allPlaces);
        if (!data.features.length) showMessage(container, 'La carte attend ses premiers lieux.');
      })
      .catch(function () {
        showMessage(container, 'Impossible de charger les lieux. Réessaie dans un instant.');
      });
  });

  map.on('click', 'clusters', function (event) {
    var feature = event.features[0];
    map.getSource('places')
      .getClusterExpansionZoom(feature.properties.cluster_id)
      .then(function (zoom) {
        map.easeTo({ center: feature.geometry.coordinates, zoom: zoom });
      });
  });

  var popup = new maplibregl.Popup({ offset: 14, maxWidth: '260px' });

  map.on('click', 'places', function (event) {
    var feature = event.features[0];
    popup
      .setLngLat(feature.geometry.coordinates)
      .setDOMContent(popupContent(feature.properties))
      .addTo(map);
  });

  ['clusters', 'places'].forEach(function (layerId) {
    map.on('mouseenter', layerId, function () { map.getCanvas().style.cursor = 'pointer'; });
    map.on('mouseleave', layerId, function () { map.getCanvas().style.cursor = ''; });
  });

  // Filtre par catégorie : on recalcule les données pour que les groupes restent justes.
  var chips = document.querySelectorAll('.chip[data-category]');
  chips.forEach(function (chip) {
    chip.addEventListener('click', function () {
      chips.forEach(function (other) {
        other.classList.toggle('is-active', other === chip);
        other.setAttribute('aria-pressed', String(other === chip));
      });
      popup.remove();
      var category = chip.dataset.category;
      var source = map.getSource('places');
      if (!source) return;
      source.setData(category ? {
        type: 'FeatureCollection',
        features: allPlaces.features.filter(function (feature) {
          return feature.properties.categories.indexOf(category) !== -1;
        })
      } : allPlaces);
    });
  });

  // Bouton au-dessus de la carte : il affiche la vue vers laquelle il bascule.
  var toggle = document.getElementById('toggle-3d');
  if (toggle) {
    toggle.addEventListener('click', view.toggle3d);
    view.subscribe(function (state) {
      toggle.setAttribute('aria-pressed', String(state.threeD));
      toggle.textContent = state.threeD ? 'Vue 2D' : 'Vue 3D';
    });
  }
}

function initPlaceMap(container) {
  var center = [parseFloat(container.dataset.lng), parseFloat(container.dataset.lat)];
  var map = new maplibregl.Map({
    container: container,
    locale: MAP_LOCALE_FR,
    style: styleForBasemap(storedBasemap()),
    center: center,
    zoom: 16.5,
    pitch: 50,
    cooperativeGestures: true
  });
  var view = createMapView(map, 50);
  addNavigation(map, view);
  map.on('load', function () {
    hideBasemapPois(map);
    view.ready(ensureBuildings3d(map));
  });
  new maplibregl.Marker({ element: pinElement(container.dataset.color, container.dataset.icon) })
    .setLngLat(center)
    .addTo(map);
}

var homeMap = document.getElementById('map');
if (homeMap) initHomeMap(homeMap);

var placeMap = document.getElementById('place-map');
if (placeMap) initPlaceMap(placeMap);
