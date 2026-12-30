"""Check the format of a Q14 prescription without tracing rays."""

import argparse
import json
import math
from pathlib import Path


SPECIFICATION = Path(__file__).with_name("spec.json")


def object_with_unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"invalid JSON number {value!r}")


def check_object(value, required, optional, name):
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be an object")
    missing = required.difference(value)
    extra = value.keys() - required - optional
    if missing or extra:
        raise ValueError(f"{name} has missing keys {sorted(missing)} or extra keys {sorted(extra)}")


def check_array(value, length, name):
    if not isinstance(value, list) or len(value) != length:
        raise ValueError(f"{name} must contain exactly {length} items")


def number(value, name, lower=-math.inf, upper=math.inf):
    if type(value) not in (int, float) or not lower <= value <= upper:
        raise ValueError(f"{name} must be a finite number in [{lower}, {upper}]")
    try:
        result = float(value)
    except OverflowError:
        raise ValueError(f"{name} must be a finite number") from None
    if not math.isfinite(result):
        raise ValueError(f"{name} must be a finite number")
    return result


def validate(data, spec=None):
    if spec is None:
        spec = json.loads(SPECIFICATION.read_bytes())
    geometry = spec["geometry"]
    glasses = spec["glass_catalog"]
    check_object(data, {"schema", "surfaces", "gaps_mm", "glass", "stop"}, set(), "prescription")
    if data["schema"] != "q14_prescription_v1":
        raise ValueError("schema must be q14_prescription_v1")

    check_array(data["surfaces"], 6, "surfaces")
    for index, surface in enumerate(data["surfaces"], 1):
        name = f"surface {index}"
        check_object(surface, {"radius_mm", "semi_diameter_mm"}, {"conic", "a4_per_mm3", "a6_per_mm5"}, name)
        radius = surface["radius_mm"]
        minimum_radius = geometry["min_abs_radius_mm"]
        if radius is not None and abs(number(radius, f"{name}.radius_mm")) < minimum_radius:
            raise ValueError(f"{name}.radius_mm must be null or have magnitude at least {minimum_radius:g} mm")
        number(surface["semi_diameter_mm"], f"{name}.semi_diameter_mm", *geometry["clear_semidiameter_mm"])
        number(surface.get("conic", 0), f"{name}.conic", *geometry["conic"])
        for key in ("a4_per_mm3", "a6_per_mm5"):
            limit = geometry[f"max_abs_{key}"]
            number(surface.get(key, 0), f"{name}.{key}", -limit, limit)

    check_array(data["gaps_mm"], 5, "gaps_mm")
    glass_bounds = geometry["glass_vertex_thickness_mm"]
    air_bounds = geometry["air_vertex_gap_mm"]
    gap_bounds = (glass_bounds, air_bounds, glass_bounds, air_bounds, glass_bounds)
    gaps = [number(value, f"gaps_mm[{index}]", *bounds)
            for index, (value, bounds) in enumerate(zip(data["gaps_mm"], gap_bounds))]
    track = geometry["max_lens_vertex_track_mm"]
    if math.fsum(gaps) > track:
        raise ValueError(f"sum of gaps_mm must be at most {track:g} mm")

    check_array(data["glass"], 3, "glass")
    for index, glass in enumerate(data["glass"]):
        if not isinstance(glass, str) or glass not in glasses:
            raise ValueError(f"glass[{index}] must be one of {', '.join(sorted(glasses))}")

    stop = data["stop"]
    check_object(stop, {"after_surface", "z_mm", "semi_diameter_mm"}, set(), "stop")
    after = number(stop["after_surface"], "stop.after_surface")
    if after not in (2, 4):
        raise ValueError("stop.after_surface must be 2 or 4")
    z_stop = number(stop["z_mm"], "stop.z_mm")
    number(stop["semi_diameter_mm"], "stop.semi_diameter_mm", *geometry["stop_semidiameter_mm"])
    vertex_index = int(after) - 1
    z_previous = sum(gaps[:vertex_index])
    z_next = z_previous + gaps[vertex_index]
    if not z_previous < z_stop < z_next:
        raise ValueError("stop.z_mm must lie between the bounding surface vertices of its air gap")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prescription", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.prescription.read_text(encoding="utf-8-sig"),
                          object_pairs_hook=object_with_unique_keys, parse_constant=reject_constant)
        validate(data)
    except (OSError, ValueError, RecursionError) as exc:
        parser.exit(1, f"Invalid prescription: {exc}\n")
    print("Prescription format and axial stop position checked.")


if __name__ == "__main__":
    main()
