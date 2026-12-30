"use strict";
// Base map tile layers.

 var Esrimap = L.tileLayer(
  'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
  { maxZoom: 18, attribution: 'Tiles © Esri', name: "Esrimap"  }
); 
var OpenStreetMap_Mapnik = L.tileLayer(
  'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
  { maxZoom: 19, attribution: '© OpenStreetMap contributors', name: "OpenStreetMap_Mapnik" }
); 
var OpenCycleMap = L.tileLayer(
  'https://tile.thunderforest.com/cycle/{z}/{x}/{y}.png?apikey=17dc0c0df61f47d4b13d3520ec5b1557',
  { maxZoom: 19, attribution: '© OpenStreetMap contributors', name: "OpenCycleMap" }
); 
var Transport = L.tileLayer(
  'https://tile.thunderforest.com/transport/{z}/{x}/{y}.png?apikey=17dc0c0df61f47d4b13d3520ec5b1557',
  { maxZoom: 19, attribution: '© OpenStreetMap contributors', name: "Transport" }
); 
var Landscape = L.tileLayer(
  'https://tile.thunderforest.com/landscape/{z}/{x}/{y}.png?apikey=17dc0c0df61f47d4b13d3520ec5b1557',
  { maxZoom: 19, attribution: '© OpenStreetMap contributors', name: "Landscape" }
); 
var Outdoors = L.tileLayer(
  'https://tile.thunderforest.com/outdoors/{z}/{x}/{y}.png?apikey=17dc0c0df61f47d4b13d3520ec5b1557',
  { maxZoom: 19, attribution: '© OpenStreetMap contributors', name: "Outdoors" }
); 
var SpinalMap = L.tileLayer(
  'https://tile.thunderforest.com/spinal-map/{z}/{x}/{y}.png?apikey=17dc0c0df61f47d4b13d3520ec5b1557',
  { maxZoom: 19, attribution: '© OpenStreetMap contributors', name: "SpinalMap" }
); 
var TransportDark = L.tileLayer(
  'https://tile.thunderforest.com/transport-dark/{z}/{x}/{y}.png?apikey=17dc0c0df61f47d4b13d3520ec5b1557',
  { maxZoom: 19, attribution: '© OpenStreetMap contributors', name: "TransportDark" }
); 
var Pioneer = L.tileLayer(
  'https://tile.thunderforest.com/pioneer/{z}/{x}/{y}.png?apikey=17dc0c0df61f47d4b13d3520ec5b1557',
  { maxZoom: 19, attribution: '© OpenStreetMap contributors', name: "Pioneer" }
); 
var MobileAtlas = L.tileLayer(
  'https://tile.thunderforest.com/mobile-atlas/{z}/{x}/{y}.png?apikey=17dc0c0df61f47d4b13d3520ec5b1557',
  { maxZoom: 19, attribution: '© OpenStreetMap contributors', name: "MobileAtlas" }
); 
var Neighbourhood = L.tileLayer(
  'https://tile.thunderforest.com/neighbourhood/{z}/{x}/{y}.png?apikey=17dc0c0df61f47d4b13d3520ec5b1557',
  { maxZoom: 19, attribution: '© OpenStreetMap contributors', name: "Neighbourhood" }
);
// Popular free base maps (no API key needed).
const esriTile = service => `https://server.arcgisonline.com/ArcGIS/rest/services/${service}/MapServer/tile/{z}/{y}/{x}`;
const EsriTopo = L.tileLayer(esriTile('World_Topo_Map'), { maxZoom: 19, attribution: 'Tiles © Esri' });
const EsriStreets = L.tileLayer(esriTile('World_Street_Map'), { maxZoom: 19, attribution: 'Tiles © Esri' });
const EsriNatGeo = L.tileLayer(esriTile('NatGeo_World_Map'), { maxZoom: 16, attribution: 'Tiles © Esri, National Geographic' });
const EsriDarkGray = L.tileLayer(esriTile('Canvas/World_Dark_Gray_Base'), { maxZoom: 16, attribution: 'Tiles © Esri' });
const EsriLightGray = L.tileLayer(esriTile('Canvas/World_Light_Gray_Base'), { maxZoom: 16, attribution: 'Tiles © Esri' });
const OpenTopoMap = L.tileLayer('https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png', { maxZoom: 17, attribution: '© OpenStreetMap contributors, SRTM · © OpenTopoMap (CC-BY-SA)' });
