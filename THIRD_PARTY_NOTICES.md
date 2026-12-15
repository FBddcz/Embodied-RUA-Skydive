# Third-party notices

## Source provenance

The cockpit, simulator adapters, bounded Panda motion, installers and associated tests are extracted and adapted from [FBddcz/embodied-jev](https://github.com/FBddcz/embodied-jev), commit `a5470b795b35dd7e559886d4a1fe4b669ea6d599`, under the MIT license. The original copyright notice is retained in `LICENSE`.

This project contains no Jev or other model-provider client, saved-credential integration, policy runner, historical evaluation data or original experiment-gallery frontend. The original repository is not a runtime dependency.

## Optional Panda assets

The basic environment downloads `franka_emika_panda` from [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie/tree/822c2d8f877dd166c5b7d3c9f7e3c3b6589473b7/franka_emika_panda), revision `822c2d8f877dd166c5b7d3c9f7e3c3b6589473b7`. The package contains only a pinned file manifest; model XML, meshes and the original Apache-2.0 license are downloaded to `.sim/Panda` on request. Individual Git blob hashes are checked. Source files remain unmodified; task objects and control sites are added in memory.

## Optional LIBERO assets

The LIBERO installer retrieves official source/assets at commit `8f1084e3132a39270c3a13ebe37270a43ece2a01` from [Lifelong-Robot-Learning/LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO). Its license is retained in the external installation. No demonstration dataset or policy weights are bundled.

## Optional DexJoCo assets

The DexJoCo installer retrieves [brave-eai/dexjoco](https://github.com/brave-eai/dexjoco) at `1f877edf4ff00e5ae6ab2afc1083e0e8db01ad6a`, preserving its MIT license and the bundled Panda (Apache-2.0) and Allegro (BSD-2-Clause) model notices. Downloaded source files are hash-verified and unmodified. The upstream training stack, demonstration datasets and policy weights are not installed.

## OpenAI Skydive introductory screenshot

`docs/media/meet-skydive.png` is a user-supplied screenshot of [OpenAI's Meet Skydive page](https://openai.com/index/meet-skydive/), reproduced in the README for product identification and context. OpenAI retains rights in its artwork, product names and marks. This image is not covered by this repository's MIT license and is not evidence of affiliation, endorsement or a completed robotics evaluation.

## Dependencies and product names

MuJoCo, NumPy, FastAPI, Uvicorn and optional dependencies retain their own licenses. Skydive is referenced to describe the intended external screen operator. This is an independent community project, not an official Skydive SDK, client or endorsed benchmark.
