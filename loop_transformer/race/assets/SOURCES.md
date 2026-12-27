# Asset sources

| File | Source | Licence |
| --- | --- | --- |
| car.glb, car-far.glb | [Car Concept](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/CarConcept) by Eric Chadwick, © 2024 Darmstadt Graphics Group GmbH. Simplified with tools/optimize_car.mjs. car.js changes paint, lamps, light bar and exhausts, and hides the logo plate. | CC BY 4.0 |
| road, road-n, grass, forest, sky | [Poly Haven](https://polyhaven.com): asphalt_04, leafy_grass, forest_leaves_03, kloofendal_48d_partly_cloudy_puresky. | CC0 |
| trees, trees-n | Computed by tools/grow_trees.py. Only the grass tuft is a picture, rendered from [Poly Haven](https://polyhaven.com) grass_medium_02. | CC0 (grass) |
| terrain.bin, ../elevation.json | [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) by Mapzen. Produced using Copernicus data and information funded by the European Union, EU-DEM layers. Built with tools/build_terrain.py. | Tile provenance pending, below |
| saira.woff2, saira-italic.woff2 | [Saira](https://fonts.google.com/specimen/Saira) | [SIL OFL 1.1](SAIRA-OFL.txt), © 2020 The Saira Project Authors |
| three.js | [three.js r180](https://github.com/mrdoob/three.js), bundled | [MIT](THREE-LICENSE.txt), © 2010–2025 Three.js Authors |
| ../width.json | Measured with tools/build_width.py in the orthophotos DOP20 (0.2 m per pixel, flown 7 September 2023) along the OpenStreetMap centre line. � GeoBasis-DE / LVermGeoRP (2023), dl-de/by-2-0, https://www.lvermgeo.rlp.de [data processed]. Centre line � OpenStreetMap contributors. No picture is stored here. | [dl-de/by-2-0](https://www.govdata.de/dl-de/by-2-0), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) |
| ../nordschleife.json, ../line.json | Circuit coordinates © OpenStreetMap contributors. tools/build_line.py computes the racing line from that geometry. [Attribution and data source](https://www.openstreetmap.org/copyright) | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) |

## Terrain provenance

The builder samples zoom-14 Terrarium tiles around the circuit from the AWS elevation-tiles-prod bucket. It interpolates them onto a 20 m grid and smooths the derived centreline elevation. The stored credit identifies Mapzen and European Union-funded Copernicus EU-DEM layers. The checkout has no tile-by-tile contributor list, edition or accompanying redistribution terms. Before publishing the terrain, the owner should establish which datasets supplied these tiles and include their required notices, or replace the two derived files with data of documented provenance. [Terrain Tiles registry](https://registry.opendata.aws/terrain-tiles/)

## Replacing the car

Use a model you have the right to redistribute. Run `node tools/optimize_car.mjs model.glb loop_transformer/race/assets`. The view expects metres, +Z forward, nodes named WheelFrontL, WheelFrontR, WheelRearL and WheelRearR, and body paint materials whose names start with "Paint 1". InteriorSteeringCylinder is optional and turns with the steering. Nodes whose names start with BodyHood, BodyDoorL and BodyDoorR can swing open and come off after a crash.
