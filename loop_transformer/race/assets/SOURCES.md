# Asset sources

| File | Source | Licence |
| --- | --- | --- |
| car.glb, car-far.glb | Own work: an original design, computed by the scripts in tools/body (game.py makes the shape, pack.mjs the two files). No model, drawing or photograph of another car went into it. | Same as the repository |
| road, road-n, grass, forest, sky | [Poly Haven](https://polyhaven.com): asphalt_04, leafy_grass, forest_leaves_03, kloofendal_48d_partly_cloudy_puresky. | CC0 |
| leaves, leaves-n | Painted by tools/build_leaves.py from photographed leaves: [ambientCG](https://ambientcg.com) LeafSet014, LeafSet016, LeafSet022 and LeafSet024; [Poly Haven](https://polyhaven.com) fir_tree_01, fern_02, nettle_plant and grass_medium_02. | CC0 |
| wood | Where trees stand and how many are conifers, 5 m a pixel, computed by tools/build_forest.py from the orthophotos DOP20 and the woodland of OpenStreetMap. © GeoBasis-DE / LVermGeoRP (2023), dl-de/by-2-0, https://www.lvermgeo.rlp.de [data processed]. Woodland © OpenStreetMap contributors. No photograph is stored here. | [dl-de/by-2-0](https://www.govdata.de/dl-de/by-2-0), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) |
| terrain.bin, ../elevation.json | [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) by Mapzen. Produced using Copernicus data and information funded by the European Union, EU-DEM layers. Built with tools/build_terrain.py. | Tile provenance pending, below |
| saira.woff2, saira-italic.woff2 | [Saira](https://fonts.google.com/specimen/Saira) | [SIL OFL 1.1](SAIRA-OFL.txt), © 2020 The Saira Project Authors |
| shop-floor.jpg | [Poly Haven](https://polyhaven.com) garage_floor: its roughness and colour mixed to one grey picture that shows wear on the floor and on metal | CC0 |
| shop-light.jpg, shop-light.bin, shop-light-low.bin | The light in the workshop, computed by tools/shop/light.py. Room, tools, hands and sounds of ../shop are our own scripts. | |
| shop-hands.bin | The gloves with bones, two levels of detail, computed by tools/shop/glove.mjs. Photographs of mechanics at work were only looked at; nothing is taken from them. | |
| shop-sleeve.bin | The folds of a sleeve at four angles of the elbow, computed by tools/shop/cloth.cpp and packed by tools/shop/cloth.mjs. | |
| shop-leg.bin | The folds of a trouser leg at four angles of the knee, from the same two scripts. | |
| shop-figure.bin | The mechanic: body, head and boots with bones, two levels of detail, and his safety glasses, computed by tools/shop/figure.mjs. He is no real person. | |
| three.js | [three.js r180](https://github.com/mrdoob/three.js), bundled | [MIT](THREE-LICENSE.txt), © 2010–2025 Three.js Authors |
| ../width.json | Measured with tools/build_width.py in the orthophotos DOP20 (0.2 m per pixel, flown 7 September 2023) along the OpenStreetMap centre line. © GeoBasis-DE / LVermGeoRP (2023), dl-de/by-2-0, https://www.lvermgeo.rlp.de [data processed]. Centre line © OpenStreetMap contributors. No picture is stored here. | [dl-de/by-2-0](https://www.govdata.de/dl-de/by-2-0), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) |
| ../nordschleife.json, ../line.json | Circuit coordinates © OpenStreetMap contributors. tools/build_line.py computes the racing line from that geometry. [Attribution and data source](https://www.openstreetmap.org/copyright) | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) |

## Terrain provenance

The builder samples zoom-14 Terrarium tiles around the circuit from the AWS elevation-tiles-prod bucket. It interpolates them onto a 20 m grid and smooths the derived centreline elevation. The stored credit identifies Mapzen and European Union-funded Copernicus EU-DEM layers. The checkout has no tile-by-tile contributor list, edition or accompanying redistribution terms. Before publishing the terrain, the owner should establish which datasets supplied these tiles and include their required notices, or replace the two derived files with data of documented provenance. [Terrain Tiles registry](https://registry.opendata.aws/terrain-tiles/)

## Changing the car

`python3 tools/body/game.py raw.glb` builds the car from the lines in tools/body/through.py, and `node tools/body/pack.mjs raw.glb loop_transformer/race/assets` makes the near and the far model. After a change of shape, `python3 tools/body/positions.py` moves the parts and screws that sit on the skin. The view expects metres, +Z forward, nodes named WheelFrontL, WheelFrontR, WheelRearL, WheelRearR and column (the steering wheel, whose axis y points at the driver), and body paint materials whose names start with "Paint 1". Every other node names its part of the catalogue in `extras.part`, and in `extras.only` the versions of the part that show it.
