import pandas as pd
import numpy as np
import math
from collections import Counter
import ast
import json

# Загрузка данных
df = pd.read_csv('merged_data.csv')

# Функция для конвертации валюты в рубли
def convert_to_rub(row):
    salary = row['salary']
    currency = row['salary_currency']
    
    if pd.isna(salary):
        return np.nan
        
    conversion_rates = {
        'USD': 90.0,
        'EUR': 100.0,
        'KZT': 0.2,
        'KGS': 1.0,
        'UZS': 0.007,
        'BYR': 24.4
    }
    
    if currency != 'RUR' and currency in conversion_rates:
        return salary * conversion_rates[currency]
    return salary

def add_top_skills_dummies(df, n_skills=20, skills_column='key_skills', remove_original=True):
    """
    Identify the most frequent skills in the key_skills column, add dummy encoded columns for them,
    drop rows with no key_skills, and optionally remove the original skills column.
    
    Parameters:
    df (pd.DataFrame): Input dataframe
    n_skills (int): Number of top skills to include (default: 20)
    skills_column (str): Name of the column containing skills (default: 'key_skills')
    remove_original (bool): Whether to remove the original skills column (default: True)
    
    Returns:
    pd.DataFrame: Dataframe with added dummy columns for top skills and rows with no skills removed
    """
    
    # Make a copy to avoid modifying the original dataframe
    result_df = df.copy()
    
    # Ensure the skills column exists
    if skills_column not in result_df.columns:
        raise ValueError(f"Column '{skills_column}' not found in the dataframe")
    
    # Convert all values to lists, handling different types
    def safe_convert_to_list(x):
        if pd.isnull(x):
            return []
        elif isinstance(x, list):
            return x
        elif isinstance(x, str):
            try:
                return ast.literal_eval(x)
            except (ValueError, SyntaxError):
                # If it's a string but not in array format, treat as a single skill
                return [x]
        elif isinstance(x, (int, float)):
            # Convert numbers to strings and treat as single skill
            return [str(x)]
        else:
            # For any other type, return empty list
            return []
    
    result_df[skills_column] = result_df[skills_column].apply(safe_convert_to_list)
    
    # Drop rows with no key_skills (empty lists or non-list values)
    before_count = len(result_df)
    
    # Check if the value is a list and has length > 0
    result_df = result_df[result_df[skills_column].apply(
        lambda x: isinstance(x, list) and len(x) > 0
    )]
    
    after_count = len(result_df)
    print(f"Dropped {before_count - after_count} rows with no key_skills")
    
    # Flatten the list of all skills
    all_skills = []
    for sublist in result_df[skills_column]:
        if isinstance(sublist, list):
            all_skills.extend(sublist)
        else:
            # Handle non-list values (shouldn't occur after conversion, but just in case)
            all_skills.append(str(sublist))
    
    # Count skill frequencies
    skill_counts = Counter(all_skills)
    
    # Get top N skills
    top_skills = [skill for skill, count in skill_counts.most_common(n_skills)]
    
    # Create dummy columns for top skills
    for skill in top_skills:
        # Clean skill name for column name (remove special characters, replace spaces)
        clean_skill_name = f"skill_{skill.replace(' ', '_').replace('/', '_').replace('(', '').replace(')', '').lower()}"
        
        # Use a safer lambda function that handles any unexpected types
        result_df[clean_skill_name] = result_df[skills_column].apply(
            lambda x: 1 if isinstance(x, list) and skill in x else 0
        )
    
    # Remove the original skills column if requested
    if remove_original:
        result_df = result_df.drop(columns=[skills_column])
    
    return result_df

df['in_capital'] = df['area'].apply(
    lambda x: 1 if x in ['Москва', 'Санкт-Петербург'] else 0
)

# Вычисляем зарплату (среднее если есть оба значения, иначе доступное значение)
df['salary'] = df.apply(lambda x: 
    (x['salary_from'] + x['salary_to']) / 2 
    if not pd.isna(x['salary_from']) and not pd.isna(x['salary_to']) 
    else x['salary_to'] if not pd.isna(x['salary_to']) 
    else x['salary_from'], 
    axis=1
)

# Конвертируем в рубли если нужно и округляем
df['salary'] = df.apply(convert_to_rub, axis=1).astype(int)
#print(df['salary_currency'].unique())

df['distant'] = df['schedule'].apply(
    lambda x: 1 if x == 'Удаленная работа' else 0
)

experience_mapping = {
"Нет опыта": 0,
"От 1 года до 3 лет": 1,
"От 3 до 6 лет": 2,
"Более 6 лет": 3
}

df['experience_numeric'] = df['experience'].map(experience_mapping).fillna(0).astype(int)

# Выбираем нужные колонки
result_df = df[['url', 'experience_numeric', 'in_capital', 'distant', 'key_skills']]

result_df = add_top_skills_dummies(result_df, 10)

result_df['salary'] = df['salary']

# Сохраняем результат
result_df.to_csv('processed_data.csv', index=False)