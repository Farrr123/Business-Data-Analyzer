
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import StrMethodFormatter

from analyzer.config import CHARTS_DIR


def ensure_directory_exists(path):
    directory = Path(path).parent
    directory.mkdir(parents=True, exist_ok=True)


def create_bar_chart(
    data,
    title,
    xlabel,
    ylabel,
    filename,
    color
):
    fig, ax = plt.subplots(figsize=(10, 6))

    bars = ax.bar(
        data.index,
        data.values,
        color=color,
        edgecolor="black",
        linewidth=0.8,
        width=0.65
    )

    # Chart title and axis labels
    ax.set_title(title, fontsize=15, fontweight="bold", pad=16)
    ax.set_xlabel(xlabel, fontsize=11, labelpad=10)
    ax.set_ylabel(ylabel, fontsize=11, labelpad=10)

    # Format numerical values
    ax.yaxis.set_major_formatter(
        StrMethodFormatter("{x:,.0f}")
    )

    # Display values above each bar
    ax.bar_label(
        bars,
        labels=[f"{value:,.0f}" for value in data.values],
        padding=4,
        fontsize=9,
        fontweight="bold"
    )

    # Improve grid and axes appearance
    ax.set_axisbelow(True)
    ax.grid(
        axis="y",
        linestyle="--",
        linewidth=0.7,
        alpha=0.35
    )

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    ax.tick_params(axis="x", rotation=35, labelsize=9)
    ax.tick_params(axis="y", labelsize=9)

    # Add space above bars for value labels
    ax.margins(y=0.15)

    fig.tight_layout()

    ensure_directory_exists(filename)

    fig.savefig(
        filename,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close(fig)


def plot_revenue_by_product(results):
    if "by_product" in results and not results["by_product"].empty:
        create_bar_chart(
            data=results["by_product"]["total_revenue"],
            title="Total Revenue by Product",
            xlabel="Product",
            ylabel="Total Revenue",
            filename=CHARTS_DIR / "revenue_by_product.png",
            color="seagreen"
        )
    else:
        print("No product data available for plotting.")


def plot_quantity_by_product(results):
    if "by_product" in results and not results["by_product"].empty:
        create_bar_chart(
            data=results["by_product"]["total_quantity_sold"],
            title="Total Quantity Sold by Product",
            xlabel="Product",
            ylabel="Total Quantity Sold",
            filename=CHARTS_DIR / "quantity_by_product.png",
            color="steelblue"
        )
    else:
        print("No product data available for plotting.")


def plot_revenue_by_region(results):
    if "by_region" in results and not results["by_region"].empty:
        create_bar_chart(
            data=results["by_region"]["total_revenue"],
            title="Total Revenue by Region",
            xlabel="Region",
            ylabel="Total Revenue",
            filename=CHARTS_DIR / "revenue_by_region.png",
            color="seagreen"
        )
    else:
        print("No region data available for plotting.")


def plot_quantity_by_region(results):
    if "by_region" in results and not results["by_region"].empty:
        create_bar_chart(
            data=results["by_region"]["total_quantity_sold"],
            title="Total Quantity Sold by Region",
            xlabel="Region",
            ylabel="Total Quantity Sold",
            filename=CHARTS_DIR / "quantity_by_region.png",
            color="steelblue"
        )
    else:
        print("No region data available for plotting.")


def plot_revenue_by_payment_method(results):
    if "by_payment_method" in results and not results["by_payment_method"].empty:
        create_bar_chart(
            data=results["by_payment_method"]["total_revenue"],
            title="Total Revenue by Payment Method",
            xlabel="Payment Method",
            ylabel="Total Revenue",
            filename=CHARTS_DIR / "revenue_by_payment_method.png",
            color="seagreen"
        )
    else:
        print("No payment method data available for plotting.")


def plot_orders_by_payment_method(results):
    if "by_payment_method" in results and not results["by_payment_method"].empty:
        create_bar_chart(
            data=results["by_payment_method"]["total_orders"],
            title="Total Orders by Payment Method",
            xlabel="Payment Method",
            ylabel="Total Orders",
            filename=CHARTS_DIR / "orders_by_payment_method.png",
            color="steelblue"
        )
    else:
        print("No payment method data available for plotting.")
