import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.preprocessing import StandardScaler
import matplotlib.pyplot as plt
import random


# Загрузка обработанных данных
df = pd.read_csv('data/processed_data.csv')

# Нормализуем целевую переменную (salary)
salary_scaler = StandardScaler()
df['salary_normalized'] = salary_scaler.fit_transform(df[['salary']])

# Подготавливаем данные для обучения
skill_columns = [col for col in df.columns if col.startswith('skill_')]
X = df[['experience_numeric', 'in_capital', 'distant'] + skill_columns]
y = df['salary_normalized']

# Разделяем данные на обучающую и тестовую выборки
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# Создаем и обучаем модель линейной регрессии
model = LinearRegression()
model.fit(X_train, y_train)

# Делаем прогнозы на тестовых данных
y_pred = model.predict(X_test)

# Оцениваем модель
mse = mean_squared_error(y_test, y_pred)
r2 = r2_score(y_test, y_pred)

print(f"Коэффициенты модели: {model.coef_}")
print(f"Пересечение: {model.intercept_}")
print(f"Среднеквадратичная ошибка: {mse}")
print(f"Коэффициент детерминации R^2: {r2}")

# Визуализация результатов
plt.figure(figsize=(10, 6))
plt.scatter(y_test, y_pred, alpha=0.5)
plt.plot([y.min(), y.max()], [y.min(), y.max()], 'k--', lw=2)
plt.xlabel('Фактические значения (нормализованные)')
plt.ylabel('Предсказанные значения (нормализованные)')
plt.title('Фактические vs Предсказанные значения зарплаты (нормализованные)')
plt.show()

# Важность признаков
features = ['experience_numeric', 'in_capital', 'distant'] + skill_columns
importance = pd.DataFrame({
    'Признак': features,
    'Важность': abs(model.coef_)
}).sort_values('Важность', ascending=False)

print("\nВажность признаков:")
print(importance)

# Функция для предсказания зарплаты на основе новых данных
def predict_salary(experience, in_capital, distant, key_skills):
    # Создаем DataFrame с входными данными
    input_data = pd.DataFrame({
        'experience_numeric': [experience],
        'in_capital': [in_capital],
        'distant': [distant]
    })
    for i in range(len(skill_columns)):
        input_data[skill_columns[i]] = key_skills[i]
    
    # Делаем предсказание (нормализованное значение)
    normalized_prediction = model.predict(input_data)[0]
    
    # Преобразуем обратно в исходный масштаб
    original_prediction = salary_scaler.inverse_transform([[normalized_prediction]])[0][0]
    
    return original_prediction

# Пример использования функции предсказания
example_prediction = predict_salary(
    experience=2,      # От 3 до 6 лет опыта
    in_capital=1,      # В Москве/СПб
    distant=1,         # Удаленная работа
    key_skills= [random.randint(0, 1) for _ in range(10)]     # 10 ключевых навыков
)

print(f"\nПример предсказания зарплаты: {example_prediction:.2f} рублей")