import pandas as pd

df = pd.read_csv("data/raw/sales_data.csv")

print("===== FIRST 5 ROWS =====")
print(df.head())

print("===== Missing Values =====")
print(df.isnull().sum())

print("===== Duplicate Rows =====")
print(df.duplicated().sum())

print("===== Duplicate Order IDs =====")
print(df["order_id"].duplicated().sum())

print("===== Invalid Quantity =====")
print(df[df['quantity'] <= 0].shape[0])

print("===== Invalid Unit Price =====")
print(df[df['unit_price'] <= 0].shape[0])

print("===== Total Sales =====")
df['total_sales'] = df['quantity'] * df['unit_price']
print(df['total_sales'].sum())

print("===== Created New Columns =====")
print(df[['order_id', 'quantity', 'unit_price', 'total_sales']].head())

print("===== Total Revenue For Each Product =====")
print(df.groupby('product')['total_sales'].sum())

print("===== Total Quantity Sold For Each Product =====")
print(df.groupby('product')['quantity'].sum())

print("===== Sort Revenue From Highest to Lowest =====")
print(df.groupby('product')['total_sales'].sum().sort_values(ascending=False))

print("===== Total Sales Sold For Each Region =====")
print(df.groupby('region')['total_sales'].sum())

print("===== Total Quantity Sold For Each Region =====")
print(df.groupby('region')['quantity'].sum())

print("===== Sort Region Revenue From Highest to Lowest =====")
print(df.groupby('region')['total_sales'].sum().sort_values(ascending=False))

print("===== Number of Orders per Payment Method =====")
print(df.groupby('payment_method').size())

print("===== Total Revenue per Payment Method =====")
print(df.groupby('payment_method')['total_sales'].sum())

print("===== Sort Payment Methods By Revenue From Highest to Lowest =====")
print(df.groupby('payment_method')['total_sales'].sum().sort_values(ascending=False))
