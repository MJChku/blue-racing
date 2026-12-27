# Wan source notices

The Python files in this directory come from Apple's MLX examples, revision `796f5b53cab69a3d48a44233ce21aae889e94a08`. The upstream MIT notice credits Apple Inc., 2023. The source headers also credit Apple Inc., 2026. [Included MIT licence](LICENSE) · [Upstream repository](https://github.com/ml-explore/mlx-examples)

`sampler.py` identifies the UniPC multistep scheduler from Hugging Face Diffusers v0.31.0 as the source of its flow-matching adaptation. The upstream scheduler is distributed under Apache License 2.0. [Scheduler source](https://github.com/huggingface/diffusers/blob/v0.31.0/src/diffusers/schedulers/scheduling_unipc_multistep.py) · [Included Apache licence](Apache-2.0.txt)

`pipeline.py` credits ModelTC/LightX2V for three TeaCache coefficient tables. The references in the vendored file point to the moving `main` branch. The exact original revisions and any separate data notices still need confirmation. [1.3B text-to-video](https://github.com/ModelTC/LightX2V/blob/main/configs/caching/teacache/wan_t2v_1_3b_tea_480p.json) · [14B text-to-video](https://github.com/ModelTC/LightX2V/blob/main/configs/caching/custom/wan_t2v_custom_14b.json) · [Image-to-video](https://github.com/ModelTC/LightX2V/blob/main/configs/caching/teacache/wan_i2v_tea_480p.json)
