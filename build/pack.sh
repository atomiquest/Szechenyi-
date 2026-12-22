cd "$(dirname "$0")/.."
G="npx gltf-transform"
$G meshopt build/bake/arch_raw.glb site/assets/arch.glb --level high --quantize-position 16 --quantize-normal 10 --quantize-texcoord 16 2>&1 | tail -2
[ -f build/bake/props_new.glb ] && $G meshopt build/bake/props_new.glb site/assets/props.glb --level high --quantize-position 14 --quantize-normal 10 --quantize-texcoord 14 2>&1 | tail -2
cp build/colliders_final.json site/assets/colliders.json
python3 build/manifest.py; ls -la site/assets
