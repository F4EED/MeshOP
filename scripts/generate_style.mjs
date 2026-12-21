import fs from "node:fs";

const moduleUrl = process.argv[2];
const output = process.argv[3];
if (!moduleUrl || !output) {
  console.error("usage: node generate_style.mjs <basemaps-module> <output>");
  process.exit(1);
}

const { layers, namedFlavor } = await import(moduleUrl);
const style = {
  version: 8,
  sources: {
    protomaps: {
      type: "vector",
      attribution:
        '<a href="https://github.com/protomaps/basemaps">Protomaps</a> © <a href="https://osm.org/copyright">OpenStreetMap</a>',
      url: "pmtiles:///maps/bundled/france-light.pmtiles",
    },
  },
  layers: layers("protomaps", namedFlavor("light"), { lang: "fr" }),
  glyphs: "/vendor/fonts/{fontstack}/{range}.pbf",
  sprite: "/vendor/sprites/v4/light",
};
fs.writeFileSync(output, JSON.stringify(style));
console.log(`style ${style.layers.length} couches`);
