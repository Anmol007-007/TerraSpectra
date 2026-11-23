"""TerraSpectra CLI commands."""

from __future__ import annotations

from pathlib import Path

import click
import numpy as np

from terraspectra.inference.zones import export_zones_to_geojson, extract_risk_zones


def generate_demo_risk_map(shape: tuple[int, int] = (67, 67)) -> np.ndarray:
    """Generate a realistic 1,000-acre farm risk map with a 5-acre critical hotspot.

    At 30m GSD:
    - 67x67 pixels = 4,489 pixels ≈ 998.3 acres (1,000-acre demonstration farm)
    - 5 acres ≈ 22.48 pixels. A 5x5 ellipse centered at (34, 34) gives 21-23 pixels.
    """
    rng = np.random.default_rng(42)
    risk_map = rng.uniform(0.05, 0.25, size=shape).astype(np.float32)

    # Inject 5-acre primary hotspot (~22-23 pixels with risk > 0.85)
    r_center, c_center = 34, 34
    for r in range(shape[0]):
        for c in range(shape[1]):
            # Elliptical distance yielding ~22-23 pixels
            d = ((r - r_center) ** 2) / 7.5 + ((c - c_center) ** 2) / 7.2
            if d <= 1.0:
                risk_map[r, c] = float(rng.uniform(0.88, 0.96))
            elif d <= 1.8:
                risk_map[r, c] = max(risk_map[r, c], float(rng.uniform(0.35, 0.52)))

    # Inject smaller 1.5-acre secondary cluster (~7 pixels)
    for r in range(12, 15):
        for c in range(50, 53):
            if (r - 13) ** 2 + (c - 51) ** 2 <= 1.5:
                risk_map[r, c] = float(rng.uniform(0.70, 0.82))

    return risk_map


@click.group()
def cli() -> None:
    """TerraSpectra: Hyperspectral Crop Disease Forecasting CLI."""
    pass


@cli.command("extract-zones")
@click.option(
    "--input",
    "-i",
    "input_raster",
    type=click.Path(path_type=Path),
    default=None,
    help="Path to input risk raster (.npy). If omitted, uses 1,000-acre demonstration farm.",
)
@click.option(
    "--output",
    "-o",
    "output_geojson",
    type=click.Path(path_type=Path),
    default=Path("data/zones/risk_zones.geojson"),
    help="Output GeoJSON filepath.",
)
@click.option(
    "--threshold",
    "-t",
    type=float,
    default=0.60,
    help="Blight risk cutoff threshold [0.0 - 1.0].",
)
@click.option(
    "--min-pixels",
    "-m",
    type=int,
    default=5,
    help="Minimum contiguous pixels to form a zone (~1.1 acres at 30m GSD).",
)
@click.option(
    "--demo",
    is_flag=True,
    default=False,
    help="Force generation of synthetic 1,000-acre farm with a 5-acre critical hotspot.",
)
def extract_zones_cmd(
    input_raster: Path | None,
    output_geojson: Path,
    threshold: float,
    min_pixels: int,
    demo: bool,
) -> None:
    """Extract contiguous pre-symptomatic blight risk zones as GeoJSON polygons."""
    click.echo("TerraSpectra Risk Zone Extractor")

    if input_raster is not None and input_raster.exists() and not demo:
        click.echo(f"Loading raster from {input_raster}...")
        if input_raster.suffix == ".npy":
            risk_map = np.load(input_raster)
        else:
            risk_map = np.loadtxt(input_raster)
    else:
        click.echo("Generating demonstration 1,000-acre farm raster with 5-acre hotspot...")
        risk_map = generate_demo_risk_map((67, 67))

    click.echo(
        f"Processing raster {risk_map.shape} with threshold >= {threshold} "
        f"and min_pixels >= {min_pixels}..."
    )

    zones = extract_risk_zones(
        risk_map,
        threshold=threshold,
        min_pixels=min_pixels,
        grid_shape=risk_map.shape,
    )

    if not zones:
        click.echo("No risk zones detected above the threshold.")
        return

    # Export to GeoJSON
    export_zones_to_geojson(zones, output_path=output_geojson)

    click.echo("\n--- Detected Blight Risk Zones (21-Day Forecast) ---")
    header = (
        f"{'Zone ID':<10} {'Area (Acres)':<14} {'Pixels':<8} "
        f"{'Peak Risk':<11} {'Severity':<10} {'Lead Time'}"
    )
    click.echo(header)
    click.echo("-" * 70)
    for z in zones:
        row = (
            f"{z.id:<10} {z.area_acres:<14.2f} {z.pixel_count:<8} "
            f"{z.max_risk:<11.2f} {z.severity.upper():<10} {z.lead_time_days} days"
        )
        click.echo(row)
    click.echo("-" * 70)
    click.echo(f"Exported {len(zones)} zones to {output_geojson}\n")


# Alias for app
app = cli

if __name__ == "__main__":
    cli()
