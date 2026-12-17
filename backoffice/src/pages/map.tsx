import { useQuery } from '@tanstack/react-query'
import {
  GeolocateControl,
  Map as MapLibreMap,
  NavigationControl,
  setWorkerUrl,
  type FilterSpecification,
  type GeoJSONSource,
  type MapLayerMouseEvent,
} from 'maplibre-gl'
import maplibreWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { useEffect, useRef, useState } from 'react'

import { MAP_LOCALE_FR } from '@/lib/map-locale'
import { Link, useNavigate } from 'react-router'
import type { Feature, FeatureCollection, Point } from 'geojson'
import 'maplibre-gl/dist/maplibre-gl.css'

// Vite déplace le bundle : sans ça le worker MapLibre ne démarre pas et aucune tuile ne charge.
setWorkerUrl(maplibreWorkerUrl)

import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { api } from '@/lib/api'
import type { AdminCategory } from '@/lib/types'
import { cn } from '@/lib/utils'

const STYLE_LIGHT = 'https://tiles.openfreemap.org/styles/liberty'
const STYLE_DARK = 'https://tiles.openfreemap.org/styles/dark'
const BASEMAP_KEY = 'graillemap.fond'
const CENTER: [number, number] = [-1.5197, 12.3714]
const ZOOM = 12
const PIN_SIZE = 34
const DEFAULT_COLOR = '#c45c26'
const COLOR_PATTERN = /^#[0-9a-fA-F]{6}$/

type Basemap = 'plan' | 'nuit'

function storedBasemap(): Basemap {
  try {
    return localStorage.getItem(BASEMAP_KEY) === 'nuit' ? 'nuit' : 'plan'
  } catch {
    return 'plan'
  }
}

function styleForBasemap(id: Basemap) {
  return id === 'nuit' ? STYLE_DARK : STYLE_LIGHT
}

type PlaceProps = {
  id: string
  name: string
  district: string
  city: string
  rating: number | null
  review_count: number
  categories: string[]
  category_name: string
  icon: string
  color: string
  status?: string
}

type PlacesGeoJSON = FeatureCollection<Point, PlaceProps>

function safeColor(color: string) {
  return COLOR_PATTERN.test(color) ? color : DEFAULT_COLOR
}

function isRasterIcon(url: string) {
  return /\.png(\?|$)/i.test(url) || (url.includes('/media/') && !/\.svg(\?|$)/i.test(url))
}

function drawPin(color: string, icon: HTMLImageElement | null, pixelRatio: number, bare = false) {
  const size = (bare ? PIN_SIZE + 10 : PIN_SIZE) * pixelRatio
  const canvas = document.createElement('canvas')
  canvas.width = size
  canvas.height = size
  const ctx = canvas.getContext('2d')!
  if (bare) {
    if (icon) {
      const scale = Math.min(size / icon.width, size / icon.height)
      const w = icon.width * scale
      const h = icon.height * scale
      ctx.drawImage(icon, (size - w) / 2, (size - h) / 2, w, h)
    }
    return ctx.getImageData(0, 0, size, size)
  }
  const radius = size / 2 - 2 * pixelRatio
  ctx.beginPath()
  ctx.arc(size / 2, size / 2, radius, 0, 2 * Math.PI)
  ctx.fillStyle = '#ffffff'
  ctx.fill()
  ctx.lineWidth = 3 * pixelRatio
  ctx.strokeStyle = safeColor(color)
  ctx.stroke()
  if (icon) {
    const side = size * 0.68
    ctx.drawImage(icon, (size - side) / 2, (size - side) / 2, side, side)
  }
  return ctx.getImageData(0, 0, size, size)
}

const iconCache = new Map<string, Promise<HTMLImageElement | null>>()

function loadIcon(url: string) {
  let pending = iconCache.get(url)
  if (!pending) {
    pending = new Promise((resolve) => {
      const image = new Image()
      image.onload = () => resolve(image)
      image.onerror = () => resolve(null)
      image.src = url
    })
    iconCache.set(url, pending)
  }
  return pending
}

const FOOD_POI_CLASSES = ['fast_food', 'cafe', 'bar', 'beer', 'ice_cream', 'alcohol_shop']
const FOOD_POI_SUBCLASSES = [
  'restaurant',
  'fast_food',
  'food_court',
  'cafe',
  'bar',
  'pub',
  'biergarten',
  'nightclub',
  'ice_cream',
  'bbq',
]

/** Garde les repères OSM (monuments, gares…) ; masque restos/cafés qui doublonnent GrailleMap. */
function hideBasemapPois(map: MapLibreMap) {
  const foodFilter: FilterSpecification = [
    'all',
    ['!', ['in', ['get', 'class'], ['literal', FOOD_POI_CLASSES]]],
    ['!', ['in', ['get', 'subclass'], ['literal', FOOD_POI_SUBCLASSES]]],
  ]
  for (const layer of map.getStyle().layers ?? []) {
    const sourceLayer = 'source-layer' in layer ? layer['source-layer'] : undefined
    if (sourceLayer !== 'poi') continue
    const existing = map.getFilter(layer.id)
    map.setFilter(
      layer.id,
      (existing ? ['all', existing, foodFilter] : foodFilter) as FilterSpecification,
    )
  }
}

function registerPinImages(map: MapLibreMap, isAlive: () => boolean) {
  map.setMissingStyleImageResolver((id) => {
    if (!id.startsWith('pin|') || map.hasImage(id)) return
    const parts = id.split('|')
    const color = parts[1] ?? DEFAULT_COLOR
    const url = parts.slice(2).join('|')
    const bare = isRasterIcon(url)
    const ratio = Math.min(Math.ceil(window.devicePixelRatio || 1), 3)
    map.addImage(id, drawPin(color, null, ratio, bare), { pixelRatio: ratio })
    if (!url) return
    void loadIcon(url).then((icon) => {
      if (!isAlive() || !icon || !map.hasImage(id)) return
      map.updateImage(id, drawPin(color, icon, ratio, bare))
    })
  })
}

function addPlaceLayers(map: MapLibreMap, data: PlacesGeoJSON) {
  map.addSource('places', {
    type: 'geojson',
    data,
    cluster: true,
    clusterRadius: 50,
    clusterMaxZoom: 15,
  })
  map.addLayer({
    id: 'clusters',
    type: 'circle',
    source: 'places',
    filter: ['has', 'point_count'],
    paint: {
      'circle-color': '#14213D',
      'circle-opacity': 0.9,
      'circle-radius': ['step', ['get', 'point_count'], 16, 10, 21, 50, 27],
      'circle-stroke-width': 2,
      'circle-stroke-color': '#ffffff',
    },
  })
  map.addLayer({
    id: 'cluster-count',
    type: 'symbol',
    source: 'places',
    filter: ['has', 'point_count'],
    layout: {
      'text-field': ['get', 'point_count_abbreviated'],
      'text-font': ['Noto Sans Bold'],
      'text-size': 13,
    },
    paint: { 'text-color': '#ffffff' },
  })
  map.addLayer({
    id: 'places',
    type: 'symbol',
    source: 'places',
    filter: ['!', ['has', 'point_count']],
    layout: {
      'icon-image': ['concat', 'pin|', ['get', 'color'], '|', ['get', 'icon']],
      'icon-allow-overlap': true,
      'icon-ignore-placement': true,
    },
  })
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
      'text-anchor': 'top',
    },
    paint: {
      'text-color': '#14213D',
      'text-halo-color': '#ffffff',
      'text-halo-width': 1.5,
    },
  })
}

export function MapPage() {
  const navigate = useNavigate()
  const containerRef = useRef<HTMLDivElement>(null)
  const mapRef = useRef<MapLibreMap | null>(null)
  const placesRef = useRef<PlacesGeoJSON>({ type: 'FeatureCollection', features: [] })
  const [category, setCategory] = useState('')
  const [basemap, setBasemap] = useState<Basemap>(storedBasemap)
  const [ready, setReady] = useState(false)

  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => api.get<AdminCategory[]>('/api/admin/categories/'),
  })

  const { data: geojson, isLoading, isError } = useQuery({
    queryKey: ['admin-places-geojson'],
    queryFn: () => api.get<PlacesGeoJSON>('/api/admin/places/geojson/'),
  })

  useEffect(() => {
    const container = containerRef.current
    if (!container || mapRef.current) return

    let alive = true
    const map = new MapLibreMap({
      container,
      locale: MAP_LOCALE_FR,
      style: styleForBasemap(storedBasemap()),
      center: CENTER,
      zoom: ZOOM,
      pitch: 55,
      bearing: -15,
      maxPitch: 70,
    })
    mapRef.current = map
    registerPinImages(map, () => alive)
    map.addControl(new NavigationControl({ visualizePitch: true }), 'top-right')
    map.addControl(
      new GeolocateControl({ positionOptions: { enableHighAccuracy: true } }),
      'top-right',
    )

    function onStyleReady() {
      if (!alive) return
      hideBasemapPois(map)
      if (!map.getSource('places')) addPlaceLayers(map, placesRef.current)
      map.resize()
      setReady(true)
    }

    map.on('load', onStyleReady)

    const ro = new ResizeObserver(() => {
      if (alive) map.resize()
    })
    ro.observe(container)

    map.on('click', 'clusters', (event: MapLayerMouseEvent) => {
      const feature = event.features?.[0]
      const geometry = feature?.geometry
      if (!feature || !geometry || geometry.type !== 'Point') return
      const source = map.getSource('places') as GeoJSONSource
      const clusterId = feature.properties?.cluster_id as number
      const center = geometry.coordinates as [number, number]
      void source.getClusterExpansionZoom(clusterId).then((zoom) => {
        if (!alive) return
        map.easeTo({ center, zoom })
      })
    })

    map.on('click', 'places', (event: MapLayerMouseEvent) => {
      const id = event.features?.[0]?.properties?.id as string | undefined
      if (id) navigate(`/lieux/${id}`)
    })

    for (const layerId of ['clusters', 'places'] as const) {
      map.on('mouseenter', layerId, () => {
        map.getCanvas().style.cursor = 'pointer'
      })
      map.on('mouseleave', layerId, () => {
        map.getCanvas().style.cursor = ''
      })
    }

    return () => {
      alive = false
      ro.disconnect()
      map.remove()
      mapRef.current = null
      setReady(false)
    }
  }, [navigate])

  function chooseBasemap(id: Basemap) {
    if (id === basemap) return
    const map = mapRef.current
    setBasemap(id)
    try {
      localStorage.setItem(BASEMAP_KEY, id)
    } catch {
      // ignore
    }
    if (!map) return
    setReady(false)
    map.setStyle(styleForBasemap(id))
    map.once('style.load', () => {
      registerPinImages(map, () => Boolean(mapRef.current))
      hideBasemapPois(map)
      addPlaceLayers(map, placesRef.current)
      map.resize()
      setReady(true)
    })
  }

  useEffect(() => {
    if (!geojson) return
    placesRef.current = geojson
    const map = mapRef.current
    if (!map || !ready) return
    const source = map.getSource('places') as GeoJSONSource | undefined
    if (!source) return
    const filtered = category
      ? {
          type: 'FeatureCollection' as const,
          features: geojson.features.filter((feature: Feature<Point, PlaceProps>) =>
            feature.properties.categories.includes(category),
          ),
        }
      : geojson
    source.setData(filtered)
  }, [geojson, category, ready])

  const activeCategories = categories.filter((item) => item.is_active)
  const error = isError ? 'Impossible de charger les lieux.' : null

  return (
    <div className="absolute inset-0">
      <div className="pointer-events-none absolute inset-x-0 top-0 z-10 flex flex-wrap items-center gap-2 p-3 md:p-4">
        <div
          className="pointer-events-auto flex max-w-full flex-wrap gap-1.5 rounded-xl border border-border bg-card/95 p-1.5 shadow-sm backdrop-blur"
          role="group"
          aria-label="Filtrer par catégorie"
        >
          <Button
            type="button"
            size="sm"
            variant={category === '' ? 'default' : 'ghost'}
            onClick={() => setCategory('')}
            className="h-8"
          >
            Tout
          </Button>
          {activeCategories.map((item) => (
            <Button
              key={item.id}
              type="button"
              size="sm"
              variant={category === item.slug ? 'default' : 'ghost'}
              onClick={() => setCategory(item.slug)}
              className="h-8 gap-1.5"
            >
              <span
                className="size-2.5 rounded-full border-2"
                style={{ borderColor: item.color }}
                aria-hidden
              />
              {item.name}
            </Button>
          ))}
        </div>
        <div
          className="pointer-events-auto flex gap-1 rounded-xl border border-border bg-card/95 p-1.5 shadow-sm backdrop-blur"
          role="group"
          aria-label="Fond de carte"
        >
          <Button
            type="button"
            size="sm"
            variant={basemap === 'plan' ? 'default' : 'ghost'}
            onClick={() => chooseBasemap('plan')}
            className="h-8"
          >
            Plan
          </Button>
          <Button
            type="button"
            size="sm"
            variant={basemap === 'nuit' ? 'default' : 'ghost'}
            onClick={() => chooseBasemap('nuit')}
            className="h-8"
          >
            Nuit
          </Button>
        </div>
      </div>

      {/* MapLibre impose position:relative : hauteur en % du cadre absolute du parent. */}
      <div
        ref={containerRef}
        role="application"
        className="h-full w-full bg-muted"
        aria-label="Carte des lieux"
      />

      {(isLoading || !ready) && (
        <div className="pointer-events-none absolute inset-0 z-20 grid place-items-center bg-background/40">
          <Skeleton className="h-24 w-48" />
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="absolute inset-x-0 bottom-4 z-20 mx-auto w-fit rounded-lg border border-destructive/30 bg-card px-4 py-2 text-sm text-destructive shadow-sm"
        >
          {error}
        </div>
      )}

      {ready && geojson && geojson.features.length === 0 && (
        <div
          role="status"
          className="absolute inset-x-0 bottom-4 z-20 mx-auto flex w-fit flex-col items-center gap-2 rounded-lg border border-border bg-card px-4 py-3 text-sm shadow-sm"
        >
          <p className="text-muted-foreground">Aucun lieu pour le moment.</p>
          <Link to="/lieux" className={cn('text-sm font-medium text-mil underline-offset-4 hover:underline')}>
            Voir les lieux
          </Link>
        </div>
      )}

      {ready && geojson && geojson.features.some((f) => f.properties.status === 'PENDING') && (
        <div
          role="status"
          className="pointer-events-none absolute bottom-4 left-4 z-20 rounded-lg border border-border bg-card/95 px-3 py-2 text-xs shadow-sm backdrop-blur"
        >
          <span className="inline-flex items-center gap-2">
            <span className="size-2.5 rounded-full bg-[#E67E22]" aria-hidden />
            Orange = en attente de validation
          </span>
        </div>
      )}
    </div>
  )
}
