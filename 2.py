import cv2
import face_recognition
import numpy as np
import math

# Функция для расчета коэффициента открытости глаза (EAR)
def calculate_ear(eye_points):
    # Вертикальные расстояния между веками
    # Точки 1-5 и 2-4 (по стандарту face_recognition/dlib)
    p2_minus_p6 = math.dist(eye_points[1], eye_points[5])
    p3_minus_p5 = math.dist(eye_points[2], eye_points[4])
    
    # Горизонтальное расстояние (ширина глаза)
    p1_minus_p4 = math.dist(eye_points[0], eye_points[3])
    
    # Формула EAR
    ear = (p2_minus_p6 + p3_minus_p5) / (2.0 * p1_minus_p4)
    return ear

# Порог моргания (если EAR ниже этого значения - глаза закрыты)
EYE_AR_THRESH = 0.20
# Сколько кадров подряд глаза должны быть закрыты, чтобы засчитать моргание
EYE_AR_CONSEC_FRAMES = 3

counter = 0
total_blinks = 0

# Запуск видеопотока с веб-камеры
video_capture = cv2.VideoCapture(0)

print("Нажмите 'q' для выхода")

while True:
    ret, frame = video_capture.read()
    if not ret:
        break

    # Уменьшаем изображение для скорости и переводим в RGB
    small_frame = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
    rgb_small_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)

    # Находим ключевые точки лица
    face_landmarks_list = face_recognition.face_landmarks(rgb_small_frame)

    for face_landmarks in face_landmarks_list:
        left_eye = face_landmarks['left_eye']
        right_eye = face_landmarks['right_eye']

        # Считаем EAR для обоих глаз
        left_ear = calculate_ear(left_eye)
        right_ear = calculate_ear(right_eye)

        # Среднее значение для двух глаз
        ear = (left_ear + right_ear) / 2.0

        # Визуализация точек глаз на экране (для отладки)
        for point in left_eye + right_eye:
            cv2.circle(frame, (point[0]*2, point[1]*2), 2, (0, 255, 0), -1)

        # Проверка: закрыты ли глаза?
        if ear < EYE_AR_THRESH:
            counter += 1
            status = "ЗАКРЫТЫ"
            color = (0, 0, 255) # Красный
        else:
            # Если глаза были закрыты достаточно долго, а теперь открылись - это моргание
            if counter >= EYE_AR_CONSEC_FRAMES:
                total_blinks += 1
            counter = 0
            status = "ОТКРЫТЫ"
            color = (0, 255, 0) # Зеленый

        # Вывод данных на экран
        cv2.putText(frame, f"Глаза: {status}", (10, 30), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        cv2.putText(frame, f"Морганий: {total_blinks}", (10, 60), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(frame, f"EAR: {ear:.2f}", (10, 90), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)

    # Показываем окно
    cv2.imshow('Eye Blink Detector', frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

video_capture.release()
cv2.destroyAllWindows()
