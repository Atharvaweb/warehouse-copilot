from decimal import Decimal, ROUND_HALF_UP
from itertools import product
from math import pi

from scripts.synthetic.config import SimulationConfig
from scripts.synthetic.randomness import RandomContext


CATEGORY_WEIGHTS = {
    "CABLE_MANAGEMENT": 25,
    "STEEL_SUPPORTS": 20,
    "STRUCTURAL_STEEL": 15,
    "ELECTRICAL": 15,
    "FASTENERS": 15,
    "MECHANICAL": 10,
}

CATEGORY_PREFIXES = {
    "CABLE_MANAGEMENT": "CT",
    "STEEL_SUPPORTS": "SB",
    "STRUCTURAL_STEEL": "SS",
    "ELECTRICAL": "EC",
    "FASTENERS": "FT",
    "MECHANICAL": "MC",
}

# Approximate material densities in kg/m3.
STEEL_DENSITY = 7850
STAINLESS_DENSITY = 8000
COPPER_DENSITY = 8960


def decimal_value(value, places=3):
    """Convert a calculated value to a positive Decimal."""

    if value is None:
        return None

    precision = Decimal("1").scaleb(-places)

    result = Decimal(str(value)).quantize(
        precision,
        rounding=ROUND_HALF_UP,
    )

    return max(result, precision)


def allocate_categories(total):
    """Allocate exact catalogue counts using category weights."""

    counts = {
        category: total * weight // 100
        for category, weight in CATEGORY_WEIGHTS.items()
    }

    remaining = total - sum(counts.values())

    ranked = sorted(
        CATEGORY_WEIGHTS,
        key=lambda category: (
            total * CATEGORY_WEIGHTS[category] % 100
        ),
        reverse=True,
    )

    for category in ranked[:remaining]:
        counts[category] += 1

    return counts


def cable_management_variants():
    """Generate cable tray and cable ladder specifications."""

    variants = []

    combinations = product(
        ["Perforated cable tray", "Cable ladder"],
        [100, 150, 200, 300, 450, 600, 750, 900],
        [50, 75, 100, 150],
        [2000, 3000, 6000],
        [1.5, 2.0, 2.5, 3.0],
    )

    for kind, width, height, length, thickness in combinations:

        # Approximate proportion of solid steel remaining
        # after perforation or ladder construction.
        solid_fraction = (
            0.70 if kind == "Perforated cable tray"
            else 0.35
        )

        metal_volume = (
            (width + 2 * height)
            * length
            * thickness
            / 1e9
        )

        weight = (
            metal_volume
            * STEEL_DENSITY
            * solid_fraction
        )

        variants.append({
            "item_name": (
                f"{kind} {width}x{height}x{length} mm "
                f"- {thickness} mm"
            ),
            "subcategory": kind.upper().replace(" ", "_"),
            "unit_of_measure": "EA",
            "material_type": "Carbon steel",
            "material_grade": "S275",
            "surface_finish": "Hot-dip galvanised",
            "length_mm": length,
            "width_mm": width,
            "height_mm": height,
            "thickness_mm": thickness,
            "unit_weight_kg": weight,
            "unit_volume_m3": (
                length * width * height / 1e9
            ),
            "requires_certificate": True,
            "requires_inspection": True,
            "tracking_type": "BATCH",
            "handling_instructions": (
                "Protect galvanised surfaces and edges. "
                "Use approved handling equipment."
            ),
        })

    return variants


def steel_support_variants():
    """Generate fabricated steel support brackets."""

    variants = []

    combinations = product(
        ["S275", "S355"],
        [150, 200, 300, 450, 600, 750, 900],
        [40, 50, 75, 100],
        [4, 6, 8, 10],
        [100, 150, 200, 250],
    )

    for grade, length, width, thickness, height in combinations:

        # Simplified two-plate bracket geometry.
        weight = (
            (length + height)
            * width
            * thickness
            / 1e9
            * STEEL_DENSITY
        )

        variants.append({
            "item_name": (
                f"{grade} support bracket "
                f"{length}x{width}x{height} mm "
                f"- {thickness} mm"
            ),
            "subcategory": "SUPPORT_BRACKET",
            "unit_of_measure": "EA",
            "material_type": "Carbon steel",
            "material_grade": grade,
            "surface_finish": "Hot-dip galvanised",
            "length_mm": length,
            "width_mm": width,
            "height_mm": height,
            "thickness_mm": thickness,
            "unit_weight_kg": weight,
            "unit_volume_m3": (
                length * width * height / 1e9
            ),
            "requires_certificate": True,
            "requires_inspection": True,
            "tracking_type": "BATCH",
            "handling_instructions": (
                "Protect fabricated edges and mounting surfaces."
            ),
        })

    return variants


def structural_steel_variants():
    """Generate structural steel plates and flat sections."""

    variants = []

    combinations = product(
        ["S275", "S355"],
        [200, 300, 500, 750, 1000, 1500, 2000, 3000],
        [100, 150, 200, 300, 500, 750, 1000],
        [6, 8, 10, 12, 15, 20, 25],
    )

    for grade, length, width, thickness in combinations:

        volume = length * width * thickness / 1e9
        weight = volume * STEEL_DENSITY

        variants.append({
            "item_name": (
                f"{grade} structural steel plate "
                f"{length}x{width}x{thickness} mm"
            ),
            "subcategory": "STRUCTURAL_PLATE",
            "unit_of_measure": "EA",
            "material_type": "Carbon steel",
            "material_grade": grade,
            "surface_finish": "Mill finish",
            "length_mm": length,
            "width_mm": width,
            "height_mm": thickness,
            "thickness_mm": thickness,
            "unit_weight_kg": weight,
            "unit_volume_m3": volume,
            "requires_certificate": True,
            "requires_inspection": True,
            "tracking_type": "BATCH",
            "handling_instructions": (
                "Use suitable rated lifting equipment. "
                "Protect material identification markings."
            ),
        })

    return variants


def electrical_variants():
    """Generate electrical cable specifications per metre."""

    variants = []

    combinations = product(
        ["Power cable", "Control cable"],
        [2, 3, 4, 5, 7, 12, 19],
        [1.5, 2.5, 4, 6, 10, 16, 25, 35, 50, 70, 95],
        ["Armoured", "Unarmoured"],
    )

    for kind, cores, area, construction in combinations:

        if kind == "Power cable" and cores > 5:
            continue

        if kind == "Control cable" and area > 6:
            continue

        copper_weight = (
            cores * area * 1e-6 * COPPER_DENSITY
        )

        # Synthetic allowance for insulation, sheath
        # and optional armour.
        multiplier = (
            1.80 if construction == "Armoured"
            else 1.35
        )

        weight_per_metre = copper_weight * multiplier

        equivalent_diameter = (
            2 * ((cores * area / 0.60) / pi) ** 0.5
        )

        outer_diameter = equivalent_diameter + (
            6 if construction == "Armoured" else 3
        )

        variants.append({
            "item_name": (
                f"{construction} {kind.lower()} "
                f"{cores}-core {area} mm2"
            ),
            "subcategory": kind.upper().replace(" ", "_"),
            "unit_of_measure": "M",
            "material_type": "Copper conductor",
            "material_grade": None,
            "surface_finish": "Insulated outer sheath",
            "length_mm": 1000,
            "width_mm": outer_diameter,
            "height_mm": outer_diameter,
            "thickness_mm": None,
            "unit_weight_kg": weight_per_metre,
            "unit_volume_m3": (
                pi * (outer_diameter / 2000) ** 2
            ),
            "requires_certificate": True,
            "requires_inspection": True,
            "tracking_type": "BATCH",
            "handling_instructions": (
                "Store on suitable drums or reels. "
                "Protect cable sheath from damage."
            ),
        })

    return variants


def fastener_variants():
    """Generate steel and stainless steel hex bolts."""

    variants = []

    combinations = product(
        ["8.8", "10.9", "A4-80"],
        [8, 10, 12, 16, 20, 24, 30, 36],
        [20, 30, 40, 50, 60, 80, 100, 120, 150, 200],
    )

    for grade, diameter, length in combinations:

        if length < diameter * 1.5:
            continue

        stainless = grade == "A4-80"

        density = (
            STAINLESS_DENSITY
            if stainless
            else STEEL_DENSITY
        )

        shank_volume = (
            pi * (diameter / 2) ** 2 * length
        )

        # Approximate hex-head dimensions.
        head_width = diameter * 1.6
        head_height = diameter * 0.65

        head_volume = (
            0.866
            * head_width ** 2
            * head_height
        )

        weight = (
            (shank_volume + head_volume)
            / 1e9
            * density
        )

        variants.append({
            "item_name": (
                f"Hex bolt M{diameter}x{length} mm "
                f"- grade {grade}"
            ),
            "subcategory": "HEX_BOLT",
            "unit_of_measure": "EA",
            "material_type": (
                "Stainless steel"
                if stainless
                else "Carbon steel"
            ),
            "material_grade": grade,
            "surface_finish": (
                "Plain stainless"
                if stainless
                else "Zinc plated"
            ),
            "length_mm": length + head_height,
            "width_mm": head_width,
            "height_mm": head_width,
            "thickness_mm": None,
            "unit_weight_kg": weight,
            "unit_volume_m3": (
                (length + head_height)
                * head_width ** 2
                / 1e9
            ),
            "requires_certificate": True,
            "requires_inspection": True,
            "tracking_type": "BATCH",
            "handling_instructions": (
                "Keep grades and manufacturing batches separated."
            ),
        })

    return variants


def mechanical_variants():
    """Generate industrial steel pipe specifications."""

    variants = []

    combinations = product(
        ["Carbon steel", "Stainless steel"],
        [21.3, 26.9, 33.7, 48.3, 60.3, 88.9,
         114.3, 168.3, 219.1],
        [2.0, 3.0, 4.0, 5.0, 6.0, 8.0],
    )

    for material, diameter, thickness in combinations:

        inside_diameter = diameter - 2 * thickness

        if inside_diameter <= 0:
            continue

        stainless = material == "Stainless steel"

        density = (
            STAINLESS_DENSITY
            if stainless
            else STEEL_DENSITY
        )

        metal_area = (
            pi / 4
            * (diameter ** 2 - inside_diameter ** 2)
        )

        weight_per_metre = metal_area * 1e-6 * density

        variants.append({
            "item_name": (
                f"{material} pipe OD {diameter} mm "
                f"x {thickness} mm wall"
            ),
            "subcategory": "PIPE",
            "unit_of_measure": "M",
            "material_type": material,
            "material_grade": (
                "316L" if stainless else "S355"
            ),
            "surface_finish": (
                "Plain stainless" if stainless else "Mill finish"
            ),
            "length_mm": 1000,
            "width_mm": diameter,
            "height_mm": diameter,
            "thickness_mm": thickness,
            "unit_weight_kg": weight_per_metre,
            "unit_volume_m3": (
                pi * (diameter / 2000) ** 2
            ),
            "requires_certificate": True,
            "requires_inspection": True,
            "tracking_type": "BATCH",
            "handling_instructions": (
                "Protect pipe ends and prevent uncontrolled rolling."
            ),
        })

    return variants


VARIANT_GENERATORS = {
    "CABLE_MANAGEMENT": cable_management_variants,
    "STEEL_SUPPORTS": steel_support_variants,
    "STRUCTURAL_STEEL": structural_steel_variants,
    "ELECTRICAL": electrical_variants,
    "FASTENERS": fastener_variants,
    "MECHANICAL": mechanical_variants,
}


def generate_catalogue(
    config: SimulationConfig,
    random_context: RandomContext,
) -> list[dict]:
    """Generate a deterministic engineering material catalogue."""

    rng = random_context.spawn("catalogue")

    counts = allocate_categories(config.items)

    catalogue = []

    numeric_fields = (
        "length_mm",
        "width_mm",
        "height_mm",
        "thickness_mm",
        "unit_weight_kg",
        "unit_volume_m3",
    )

    for category, count in counts.items():

        category_rng = rng.spawn(category)

        variants = VARIANT_GENERATORS[category]()

        if count > len(variants):
            raise ValueError(
                f"Not enough unique variants for {category}: "
                f"requested {count}, available {len(variants)}"
            )

        selected = category_rng.python.sample(
            variants,
            count,
        )

        prefix = CATEGORY_PREFIXES[category]

        for index, variant in enumerate(selected, start=1):

            sku = f"SYN-{prefix}-{index:05d}"

            record = {
                "sku": sku,
                "category": category,
                "manufacturer_part_number": (
                    f"SYN-MPN-{prefix}-{index:05d}"
                ),
                "barcode": (
                    f"SYN-BC-{prefix}-{index:05d}"
                ),
                "description": (
                    f"{variant['item_name']}. "
                    "Synthetic infrastructure engineering material."
                ),
                "technical_specification": (
                    f"SYN-SPEC-{prefix}-{index:05d}"
                ),
                "drawing_reference": (
                    f"SYN-DRG-{prefix}-{index:05d}"
                ),
                "drawing_revision": category_rng.choice(
                    ["A", "B", "C"]
                ),
                "shelf_life_days": None,
                "is_hazardous": False,
                "is_active": True,
                **variant,
            }

            for field in numeric_fields:

                places = (
                    6 if field == "unit_volume_m3"
                    else 3
                )

                record[field] = decimal_value(
                    record.get(field),
                    places,
                )

            catalogue.append(record)

    if len(catalogue) != config.items:
        raise RuntimeError(
            "Generated catalogue count does not match configuration"
        )

    if len({r["sku"] for r in catalogue}) != len(catalogue):
        raise RuntimeError("Duplicate SKUs generated")

    return catalogue