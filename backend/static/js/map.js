/*
 * Cartes du site public : MapLibre GL JS + tuiles OpenFreeMap (gratuites, sans clé).
 * Module ES : "maplibre-gl" est résolu par l'import map de templates/_maplibre.html
 * (MapLibre 6 n'est plus distribué qu'en module).
 */
import * as maplibregl from 'maplibre-gl';

var BUILDINGS_LAYER_ID = 'graillemap-buildings-3d';
var PITCH_3D = 55;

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
  meta.textContent = [props.category_name, where].filter(Boolean).join(' · ');
  root.appendChild(meta);

  var rating = document.createElement('p');
  rating.className = 'popup-rating';
  rating.textContent = props.review_count
    ? '★ ' + String(props.rating).replace('.', ',') + '/5 (' + props.review_count + ' avis)'
    : "Pas encore d'avis";
  root.appendChild(rating);

  return root;
}

function initHomeMap(container) {
  var map = new maplibregl.Map({
    container: container,
    style: container.dataset.style,
    center: [parseFloat(container.dataset.lng), parseFloat(container.dataset.lat)],
    zoom: parseFloat(container.dataset.zoom),
    pitch: PITCH_3D,
    bearing: -15,
    maxPitch: 70
  });
  map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }));
  map.addControl(new maplibregl.GeolocateControl({ positionOptions: { enableHighAccuracy: true } }));

  var allPlaces = { type: 'FeatureCollection', features: [] };
  var buildingLayers = [];

  map.on('load', function () {
    buildingLayers = ensureBuildings3d(map);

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
      type: 'circle',
      source: 'places',
      filter: ['!', ['has', 'point_count']],
      paint: {
        'circle-color': ['get', 'color'],
        'circle-radius': 9,
        'circle-stroke-width': 2.5,
        'circle-stroke-color': '#ffffff'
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
        'text-offset': [0, 1.3],
        'text-anchor': 'top'
      },
      paint: { 'text-color': '#1a1714', 'text-halo-color': '#ffffff', 'text-halo-width': 1.5 }
    });

    fetch(container.dataset.source)
      .then(function (response) {
        if (!response.ok) throw new Error(response.status);
        return response.json();
      })
      .then(function (data) {
        allPlaces = data;
        map.getSource('places').setData(allPlaces);
        if (!data.features.length) showMessage(container, 'Aucun lieu publié pour le moment.');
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

  var toggle = document.getElementById('toggle-3d');
  if (toggle) {
    toggle.addEventListener('click', function () {
      var to3d = toggle.getAttribute('aria-pressed') !== 'true';
      toggle.setAttribute('aria-pressed', String(to3d));
      toggle.textContent = to3d ? 'Vue 2D' : 'Vue 3D';
      buildingLayers.forEach(function (layerId) {
        map.setLayoutProperty(layerId, 'visibility', to3d ? 'visible' : 'none');
      });
      map.easeTo({ pitch: to3d ? PITCH_3D : 0, bearing: to3d ? -15 : 0, duration: 800 });
    });
  }
}

function initPlaceMap(container) {
  var center = [parseFloat(container.dataset.lng), parseFloat(container.dataset.lat)];
  var map = new maplibregl.Map({
    container: container,
    style: container.dataset.style,
    center: center,
    zoom: 16.5,
    pitch: 50,
    cooperativeGestures: true
  });
  map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }));
  map.on('load', function () { ensureBuildings3d(map); });
  new maplibregl.Marker({ color: container.dataset.color }).setLngLat(center).addTo(map);
}

var homeMap = document.getElementById('map');
if (homeMap) initHomeMap(homeMap);

var placeMap = document.getElementById('place-map');
if (placeMap) initPlaceMap(placeMap);
