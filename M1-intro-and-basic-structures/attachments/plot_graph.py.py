import matplotlib.pyplot as plt

# Твои данные из консоли
n_values = [1000, 3000, 10000, 30000, 100000]
t_n_values = [7.62e-08, 8.35e-08, 8.47e-08, 7.30e-08, 7.82e-08]

plt.figure(figsize=(8, 5))
plt.plot(n_values, t_n_values, marker='o', linestyle='-', color='blue', linewidth=2)

plt.title('Амортизированная стоимость append в DynamicArray')
plt.xlabel('Количество элементов (n)')
plt.ylabel('Время на одну операцию t/n (секунды)')
plt.grid(True)

# Задаем нижнюю границу оси Y нулем, чтобы линия визуально была прямой
plt.ylim(0, max(t_n_values) * 1.5)

# Сохраняем график как картинку
plt.savefig('append_plot.png', dpi=300, bbox_inches='tight')
print("График успешно сохранен как append_plot.png")