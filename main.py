from ui import dock, plug

raw_anchors = [
    plug.AnchorItem("beauty_pass", "Merge2", ["Foreground Comp", "Cleanup"], 3),
    plug.AnchorItem("cam_main", "Camera2", ["Camera", "Setup"], 5),
    plug.AnchorItem("specular", "Grade", ["Color", "Foreground Comp"], 2),
    plug.AnchorItem("crypto_matte", "Cryptomatte", ["Channel", "Cleanup"], 4),
    plug.AnchorItem("deep_holdout", "DeepMerge", ["Deep", "Cleanup"], 1),
    plug.AnchorItem("geo_scene", "Scene", ["3D", "Setup"], 2),
    plug.AnchorItem("grade_final", "ColorCorrect", ["Color", "Grade"], 6),
]


def main():
    main.dock_ = plug.PlugUI()
    main.dock_.load_data(raw_anchors)
    main.dock_.show()
