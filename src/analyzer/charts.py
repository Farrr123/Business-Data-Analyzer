from pathlib import Path

import matplotlib.pyplot as plt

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
    plt.figure(figsize=(10, 6))
    plt.bar(data.index, data.values, color=color, edgecolor="black")
    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.xticks(rotation=45)
    plt.tight_layout()
    ensure_directory_exists(filename)
    plt.savefig(filename)
    plt.close()

    
def plot_revenue_by_product(results):
    if "by_product" in results and not results["by_product"].empty:
        create_bar_chart(
            data=results["by_product"]["total_revenue"],
            title="Total Revenue by Product",
            xlabel="Product",
            ylabel="Total Revenue",
            filename="reports/charts/revenue_by_product.png",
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
            filename="reports/charts/quantity_by_product.png",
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
            filename="reports/charts/revenue_by_region.png",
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
            filename="reports/charts/quantity_by_region.png",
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
            filename="reports/charts/revenue_by_payment_method.png",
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
            filename="reports/charts/orders_by_payment_method.png",
            color="steelblue"
        )
    else:
        print("No payment method data available for plotting.")

