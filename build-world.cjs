// Static plate carrée map. Natural Earth 1:110m geography via world-atlas.
const atlas = require("world-atlas/countries-110m.json");
const {feature} = require("topojson-client");
const countries = feature(atlas, atlas.objects.countries).features;
const shapes = {};
for (const {properties, geometry} of countries) {
  if (properties.name === "Antarctica") continue;
  const rings = geometry.type === "Polygon" ? geometry.coordinates : geometry.coordinates.flat();
  shapes[properties.name] = rings.map(ring => "M" + ring.map(([lon, lat]) =>
    (lon+180).toFixed(1)+","+(90-lat).toFixed(1)).join(" ")+"Z").join("");
}
require("node:fs").writeFileSync("web/world.json", JSON.stringify(shapes));

