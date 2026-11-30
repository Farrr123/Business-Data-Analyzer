"""Thread-safe chart generation utilities using Matplotlib's OO Agg backend."""

import logging
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import StrMethodFormatter

from analyzer.config import CHARTS_DIR

logger = logging.getLogger(__name__)


def ensure_directory_exists(path: str | Path) -> None:
    """Create parent directories for a chart output path if needed."""
    directory = Path(path).parent
    directory.mkdir(parents=True, exist_ok=True)


def create_bar_chart(
    data,
    title: str,
    xlabel: str,
    ylabel: str,
    filename: str | Path,
    color: str,
) -> Path:
    """Render and save a bar chart using a thread-safe Figure and Agg canvas."""
    output_path = Path(filename)
    fig = Figure(figsize=(10, 6))
    FigureCanvasAgg(fig)

    try:
        ax = fig.add_subplot(111)

        bars = ax.bar(
            data.index,
            data.values,
            color=color,
            edgecolor="black",
            linewidth=0.8,
            width=0.65,
        )

        # Chart title and axis labels
        ax.set_title(title, fontsize=15, fontweight="bold", pad=16)
        ax.set_xlabel(xlabel, fontsize=11, labelpad=10)
        ax.set_ylabel(ylabel, fontsize=11, labelpad=10)

        # Format numerical values
        ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))

        # Display values above each bar
        ax.bar_label(
            bars,
            labels=[f"{value:,.0f}" for value in data.values],
            padding=4,
            fontsize=9,
            fontweight="bold",
        )

        # Improve grid and axes appearance
        ax.set_axisbelow(True)
        ax.grid(
            axis="y",
            linestyle="--",
            linewidth=0.7,
            alpha=0.35,
        )

        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        ax.tick_params(axis="x", rotation=35, labelsize=9)
        ax.tick_params(axis="y", labelsize=9)

        # Add space above bars for value labels
        ax.margins(y=0.15)

        fig.tight_layout()

        ensure_directory_exists(output_path)

        fig.savefig(
            output_path,
            dpi=300,
            bbox_inches="tight",
        )
    finally:
        fig.clear()

    return output_path


def _resolve_output_dir(output_dir: Path | str | None) -> Path:
    """Return the explicit output directory or fall back to CHARTS_DIR."""
    return Path(output_dir) if output_dir is not None else CHARTS_DIR


def plot_revenue_by_product(
    results: dict,
    output_dir: Path | str | None = None,
) -> Path | None:
    if "by_product" in results and not results["by_product"].empty:
        target = _resolve_output_dir(output_dir) / "revenue_by_product.png"
        return create_bar_chart(
            data=results["by_product"]["total_revenue"],
            title="Total Revenue by Product",
            xlabel="Product",
            ylabel="Total Revenue",
            filename=target,
            color="seagreen",
        )
    logger.info("No product data available for plotting revenue by product.")
    return None


def plot_quantity_by_product(
    results: dict,
    output_dir: Path | str | None = None,
) -> Path | None:
    if "by_product" in results and not results["by_product"].empty:
        target = _resolve_output_dir(output_dir) / "quantity_by_product.png"
        return create_bar_chart(
            data=results["by_product"]["total_quantity_sold"],
            title="Total Quantity Sold by Product",
            xlabel="Product",
            ylabel="Total Quantity Sold",
            filename=target,
            color="steelblue",
        )
    logger.info("No product data available for plotting quantity by product.")
    return None


def plot_revenue_by_region(
    results: dict,
    output_dir: Path | str | None = None,
) -> Path | None:
    if "by_region" in results and not results["by_region"].empty:
        target = _resolve_output_dir(output_dir) / "revenue_by_region.png"
        return create_bar_chart(
            data=results["by_region"]["total_revenue"],
            title="Total Revenue by Region",
            xlabel="Region",
            ylabel="Total Revenue",
            filename=target,
            color="seagreen",
        )
    logger.info("No region data available for plotting revenue by region.")
    return None


def plot_quantity_by_region(
    results: dict,
    output_dir: Path | str | None = None,
) -> Path | None:
    if "by_region" in results and not results["by_region"].empty:
        target = _resolve_output_dir(output_dir) / "quantity_by_region.png"
        return create_bar_chart(
            data=results["by_region"]["total_quantity_sold"],
            title="Total Quantity Sold by Region",
            xlabel="Region",
            ylabel="Total Quantity Sold",
            filename=target,
            color="steelblue",
        )
    logger.info("No region data available for plotting quantity by region.")
    return None


def plot_revenue_by_payment_method(
    results: dict,
    output_dir: Path | str | None = None,
) -> Path | None:
    if (
        "by_payment_method" in results
        and not results["by_payment_method"].empty
    ):
        target = (
            _resolve_output_dir(output_dir) / "revenue_by_payment_method.png"
        )
        return create_bar_chart(
            data=results["by_payment_method"]["total_revenue"],
            title="Total Revenue by Payment Method",
            xlabel="Payment Method",
            ylabel="Total Revenue",
            filename=target,
            color="seagreen",
        )
    logger.info(
        "No payment method data available for plotting revenue by payment method."
    )
    return None


def plot_orders_by_payment_method(
    results: dict,
    output_dir: Path | str | None = None,
) -> Path | None:
    if (
        "by_payment_method" in results
        and not results["by_payment_method"].empty
    ):
        target = (
            _resolve_output_dir(output_dir) / "orders_by_payment_method.png"
        )
        return create_bar_chart(
            data=results["by_payment_method"]["total_orders"],
            title="Total Orders by Payment Method",
            xlabel="Payment Method",
            ylabel="Total Orders",
            filename=target,
            color="steelblue",
        )
    logger.info(
        "No payment method data available for plotting orders by payment method."
    )
    return None
