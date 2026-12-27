# Asset sources

| File | Source | Licence |
| --- | --- | --- |
| car.glb, car-far.glb | [Car Concept](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/CarConcept) by Eric Chadwick, © 2024 Darmstadt Graphics Group GmbH. Simplified with tools/optimize_car.mjs. view.js changes paint, lamps, light bar and exhausts, and hides the logo plate. | CC BY 4.0 |
| road, road-n, grass, forest, sky, trees | [Poly Haven](https://polyhaven.com): clean_asphalt, leafy_grass, forest_ground_04, kloofendal_48d_partly_cloudy_puresky, and sprites rendered from fir_sapling_medium and tree_small_02 | CC0 |
| terrain.bin, ../elevation.json | [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) by Mapzen. Produced using Copernicus data and information funded by the European Union, EU-DEM layers. Built with tools/build_terrain.py. | See source |
| saira.woff2, saira-italic.woff2 | [Saira](https://fonts.google.com/specimen/Saira) | OFL 1.1 |
| three.js | [three.js r180](https://github.com/mrdoob/three.js), bundled | MIT |

## Replacing the car

Use a model you have the right to redistribute. Run `node tools/optimize_car.mjs model.glb loop_transformer/race/assets`. The view expects metres, +Z forward, nodes named WheelFrontL, WheelFrontR, WheelRearL and WheelRearR, and body paint materials whose names start with "Paint 1". InteriorSteeringCylinder is optional and turns with the steering.
