import pandas as pd
import matplotlib.pyplot as plt

df = pd.read_csv("data/raw/sales_data.csv")

print("===== Total Sales =====")
df['total_sales'] = df['quantity'] * df['unit_price']
print(df['total_sales'].sum())

print("===== Total Revenue For Each Product =====")
print(df.groupby('product')['total_sales'].sum())

print("===== Total Revenue For Each Region =====")
print(df.groupby('region')['total_sales'].sum())

print("===== Total Revenue per Payment Method =====")
print(df.groupby('payment_method')['total_sales'].sum())

print("===== Sort Revenue From Highest to Lowest =====")
print(df.groupby('product')['total_sales'].sum().sort_values(ascending=False))

print("===== Sort Region Revenue From Highest to Lowest =====")
print(df.groupby('region')['total_sales'].sum().sort_values(ascending=False))


# Visualize the Data => use Matplotlib to create a bar chart for Total Revenue by Product

product_revenue = df.groupby('product')['total_sales'].sum()
plt.figure(figsize=(10, 6))
plt.bar(product_revenue.index, product_revenue.to_numpy(), edgecolor='black')
plt.xlabel('Product')
plt.ylabel('Total Revenue')
plt.title('Total Revenue by Product')
plt.xticks(rotation=45)
plt.savefig("reports/charts/revenue_by_product.png")
plt.show()
plt.close()

# Visualize the Data => use Matplotlib to create a bar chart for Total Revenue by Region

region_revenue = df.groupby('region')['total_sales'].sum()
plt.figure(figsize=(10, 6))
plt.bar(region_revenue.index, region_revenue.to_numpy(), edgecolor='black')
plt.xlabel('Region')
plt.ylabel('Total Revenue')
plt.title('Total Revenue by Region')
plt.xticks(rotation=45)
plt.savefig("reports/charts/revenue_by_region.png")
plt.show()
plt.close()

# Visualize the Data => use Matplotlib to create a bar chart for Total Revenue by Payment Method

payment_revenue = df.groupby('payment_method')['total_sales'].sum()
print(payment_revenue)
plt.figure(figsize=(10, 6))
plt.bar(payment_revenue.index, payment_revenue.to_numpy(), edgecolor='black')
plt.xlabel('Payment Method')
plt.ylabel('Total Revenue')
plt.title('Total Revenue by Payment Method')
plt.xticks(rotation=45)
plt.savefig("reports/charts/revenue_by_payment_method.png")
plt.show()
plt.close()

