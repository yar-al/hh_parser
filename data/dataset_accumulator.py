import pandas as pd
import os

# Define the path to the raw_data folder
path = './raw_data'

# List all CSV files in the directory
csv_files = [file for file in os.listdir(path) if file.endswith('.csv')]

# Check if there are any CSV files to process
if not csv_files:
    print("No CSV files found in the ./raw_data folder")
    exit()

# Initialize an empty list to store DataFrames
dataframes = []

# Read each CSV file and append to the list
for file in csv_files:
    file_path = os.path.join(path, file)
    try:
        df = pd.read_csv(file_path)
        dataframes.append(df)
        print(f"Successfully read {file} with {len(df)} rows")
    except Exception as e:
        print(f"Error reading {file}: {str(e)}")

# Concatenate all DataFrames into a single DataFrame
merged_df = pd.concat(dataframes, ignore_index=True)

print(f"Total rows after merging: {len(merged_df)}")

# Remove duplicate rows (keeping the first occurrence)
merged_df = merged_df.drop_duplicates()

print(f"Total rows after removing duplicates: {len(merged_df)}")

# Save the merged DataFrame to a new CSV file
output_path = './merged_data.csv'
merged_df.to_csv(output_path, index=False)

print(f"Merged data saved to {output_path}")