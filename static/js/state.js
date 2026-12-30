"use strict";
// State shared between files. Anything used by only one file lives in that file.

let resultsLayer = null;
let boundaryLayer = null;
let polygonDocument = null;
let busy = false;

// Every dataset the server offers, from /data_status. Fire queries stay disabled until one of them is loaded.
let datasets = [];
let fireDataReady = false;

let refreshFireDots = null;
let currentFireLayer = null;

let currentRadiusLayer = null;
let currentWatershedLayer = null;
