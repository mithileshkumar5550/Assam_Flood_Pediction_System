
var assam = ee.FeatureCollection('FAO/GAUL/2015/level1')
  .filter(ee.Filter.eq('ADM0_NAME', 'India'))
  .filter(ee.Filter.eq('ADM1_NAME', 'Assam'));
 
print('Assam state feature found:', assam.size());
 
var aoi = assam.geometry();
Map.centerObject(aoi, 7);
Map.addLayer(aoi, {color: 'grey'}, 'AOI - Assam State', false);
 

var preStart  = '2026-07-01';
var preEnd    = '2026-07-15';   // pre-flood / dry reference window
var postStart = '2026-07-20';
var postEnd   = '2026-08-01';   // post-flood window (after 19 Jul onset)
 

function getS1(start, end) {
  return ee.ImageCollection('COPERNICUS/S1_GRD')
    .filterBounds(aoi)
    .filterDate(start, end)
    .filter(ee.Filter.eq('instrumentMode', 'IW'))
    .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH'))
    .filter(ee.Filter.eq('orbitProperties_pass', 'DESCENDING'))
    .select('VH');
}
 
var preCollection  = getS1(preStart, preEnd);
var postCollection = getS1(postStart, postEnd);
 
print('Pre-flood S1 image count:', preCollection.size());
print('Post-flood S1 image count:', postCollection.size());
 

function speckleFilter(image) {
  return image.focal_median(50, 'circle', 'meters').rename('VH_filtered');
}
 
var preImage  = preCollection.mosaic().clip(aoi);
var postImage = postCollection.mosaic().clip(aoi);
 
var preFiltered  = speckleFilter(preImage);
var postFiltered = speckleFilter(postImage);
 

var waterThreshold = -18; // dB — standard smooth-water threshold for VH
 
var preWater  = preFiltered.lt(waterThreshold).rename('pre_water').selfMask();
var postWater = postFiltered.lt(waterThreshold).rename('post_water').selfMask();
 

var jrc = ee.Image('JRC/GSW1_4/GlobalSurfaceWater').select('seasonality');
var permanentWater = jrc.gte(10); // water present >=10 months/year historically
 
var newFloodedArea = postWater.updateMask(permanentWater.not()).rename('flooded');
 

// A larger drop in VH backscatter (pre minus post) indicates a stronger
// specular response from standing water -> used here as a simple proxy
// for relative flood severity/depth.
var diff = preFiltered.subtract(postFiltered).rename('diff');
 
var hazard = ee.Image(0)
  .where(diff.gt(0).and(diff.lte(3)),  1)  // Very Low
  .where(diff.gt(3).and(diff.lte(6)),  2)  // Low
  .where(diff.gt(6).and(diff.lte(9)),  3)  // Moderate
  .where(diff.gt(9).and(diff.lte(12)), 4)  // High
  .where(diff.gt(12),                   5) // Very High
  .clip(aoi)
  .updateMask(postWater.unmask(0).max(newFloodedArea.unmask(0)))
  .rename('hazard_class');
 

var sarVis    = {min: -25, max: 0};
var waterVis  = {palette: ['#00BFFF']};
var hazardVis = {
  min: 1, max: 5,
  palette: ['#c6dbef', '#6baed6', '#3182bd', '#08519c', '#08306b']
  // Very Low, Low, Moderate, High, Very High
};
 
Map.addLayer(preFiltered,  sarVis,    'Before Flood - Sentinel-1');
Map.addLayer(postFiltered, sarVis,    'After Flood - Sentinel-1');
Map.addLayer(preWater,     waterVis,  'Pre-Flood Water Mask');
Map.addLayer(postWater,    waterVis,  'Post-Flood Water Mask');
Map.addLayer(hazard,       hazardVis, 'Flood Hazard Classes');
 

var pixelArea = ee.Image.pixelArea().divide(10000); // hectares
 
var preWaterArea = pixelArea.updateMask(preWater).reduceRegion({
  reducer: ee.Reducer.sum(), geometry: aoi, scale: 30, maxPixels: 1e13, tileScale: 8, bestEffort: true
});
var postWaterArea = pixelArea.updateMask(postWater).reduceRegion({
  reducer: ee.Reducer.sum(), geometry: aoi, scale: 30, maxPixels: 1e13, tileScale: 8, bestEffort: true
});
var newFloodedAreaHa = pixelArea.updateMask(newFloodedArea).reduceRegion({
  reducer: ee.Reducer.sum(), geometry: aoi, scale: 30, maxPixels: 1e13, tileScale: 8, bestEffort: true
});
 
print('Pre-flood water area (ha):', preWaterArea);
print('Post-flood water area (ha):', postWaterArea);
print('New flooded area, excl. permanent water (ha):', newFloodedAreaHa);
 
var hazardClasses = [1, 2, 3, 4, 5];
var hazardLabels = {1: 'Very Low', 2: 'Low', 3: 'Moderate', 4: 'High', 5: 'Very High'};
 
var hazardAreaFC = ee.FeatureCollection(
  hazardClasses.map(function(cls) {
    var area = pixelArea.updateMask(hazard.eq(cls)).reduceRegion({
      reducer: ee.Reducer.sum(), geometry: aoi, scale: 30, maxPixels: 1e13, tileScale: 8, bestEffort: true
    }).get('area');
    return ee.Feature(null, {
      'hazard_class': cls,
      'hazard_label': hazardLabels[cls],
      'area_ha': area
    });
  })
);
print('Flood Hazard Area Summary (ha):', hazardAreaFC);
 

var legend = ui.Panel({
  style: {
    position: 'bottom-left',
    padding: '8px 15px'
  }
});
 
var legendTitle = ui.Label({
  value: 'Flood Hazard',
  style: {fontWeight: 'bold', fontSize: '14px', margin: '0 0 6px 0', padding: '0'}
});
legend.add(legendTitle);
 
var hazardPalette = ['#c6dbef', '#6baed6', '#3182bd', '#08519c', '#08306b'];
var hazardNames = ['Very Low', 'Low', 'Moderate', 'High', 'Very High'];
 
function makeLegendRow(color, label) {
  var colorBox = ui.Label({
    style: {
      backgroundColor: color,
      padding: '8px',
      margin: '0 6px 4px 0'
    }
  });
  var description = ui.Label({
    value: label,
    style: {margin: '0 0 4px 0'}
  });
  return ui.Panel({
    widgets: [colorBox, description],
    layout: ui.Panel.Layout.Flow('horizontal')
  });
}
 
for (var i = 0; i < hazardPalette.length; i++) {
  legend.add(makeLegendRow(hazardPalette[i], hazardNames[i]));
}
 
Map.add(legend);

var exportFolder = 'GEE_Assam_Floods_2026';
 
Export.image.toDrive({
  image: preFiltered,
  description: 'Assam2026_PreFlood_S1_VH',
  folder: exportFolder,
  region: aoi, scale: 20, maxPixels: 1e13
});
 
Export.image.toDrive({
  image: postFiltered,
  description: 'Assam2026_PostFlood_S1_VH',
  folder: exportFolder,
  region: aoi, scale: 20, maxPixels: 1e13
});
 
Export.image.toDrive({
  image: preWater.unmask(0),
  description: 'Assam2026_PreFlood_WaterMask',
  folder: exportFolder,
  region: aoi, scale: 20, maxPixels: 1e13
});
 
Export.image.toDrive({
  image: postWater.unmask(0),
  description: 'Assam2026_PostFlood_WaterMask',
  folder: exportFolder,
  region: aoi, scale: 20, maxPixels: 1e13
});
 
Export.image.toDrive({
  image: hazard.unmask(0),
  description: 'Assam2026_FloodHazard_Classes',
  folder: exportFolder,
  region: aoi, scale: 20, maxPixels: 1e13
});
 
Export.table.toDrive({
  collection: hazardAreaFC,
  description: 'Assam2026_FloodHazard_AreaSummary',
  folder: exportFolder,
  fileFormat: 'CSV'
});