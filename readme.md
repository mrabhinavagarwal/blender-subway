# Blender Subway Carriage — Late-1980s Underground Car

Procedural 19 m late-1980s subway carriage interior built with **Blender 5.3 Python (bpy)** and rendered with **Cycles** on an NVIDIA Tesla T4.

## Deliverables

- [MP4 preview (960×540, 24 fps, 10.0 s / 240 frames, H.264, 3.4 MB)](preview/subway_preview_960x540.mp4)
- [Blender project file](subway_carriage.blend)
- [Scene assembly script](build_subway.py) (also embedded in the `.blend` as a Text datablock)
- Stills: [frame 1](preview/subway_still_0001.png) · [frame 150](preview/subway_still_0150.png)

## Scene

- **19.0 m carriage interior** (2.72 m wide, 2.35 m ceiling), 676 objects, 27 Principled BSDF materials
- Warm ivory enamel wall panels with procedural colour/roughness variation, coat sheen, panel seams, and brushed-aluminium trim rails
- Dark brown vinyl bench seats (individual beveled cushions and backrests, grain bump, sheen) with stainless grab rails
- Stainless steel vertical stanchions, overhead rails, brackets, clamps, and hanging grab loops
- Rounded side windows with thick black rubber gasket seals and dark glossy tunnel glass; sliding double doors (3 per side) and end doors, each with rounded rubber-sealed windows, stainless kick plates, and car number plate "4172"
- Aged warm fluorescent ceiling fixtures (13 housings with emissive diffuser panels and matching area lights); one fixture has a subtle ballast flicker around frames 57–79
- Speckled vinyl floor with tile seams, ceiling vents, thresholds, and panel seams
- **Camera:** 35 mm lens, 1.6 m eye height, dolly from Y = -8.2 m to +5.8 m along the center aisle over 10 s, with subtle multi-frequency handheld shake/roll/pitch/bob baked per frame and subtle f/5.6 depth of field
- **Render:** Cycles on CUDA (Tesla T4), 20 samples + OpenImageDenoise, AgX Medium High Contrast, ~5.3 s/frame (~21.5 min total for 240 frames)

## Rebuild / Render

```bash
# Rebuild the .blend from scratch (edit OUT_DIR / PREVIEW_DIR at the top of the script if needed)
blender -b --factory-startup --python build_subway.py

# Render the animation with the GPU (output is configured as H.264 MP4 in the .blend)
blender -b subway_carriage.blend --cycles-device CUDA -a
```
